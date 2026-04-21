#!/usr/bin/env python3
"""
bootstrap_calendarios.py — Crea calendarios Google por estilista y los comparte.

Uso:
    python scripts/bootstrap_calendarios.py

Para cada estilista con email declarado en piloto_data (o en la hoja):
  1. Crea (o busca si ya existe) un calendario "Salón · <Nombre>".
  2. Lo comparte con el email de la estilista como "reader".
  3. Escribe el calendar_id (por ahora la columna se llama `calendar_id` en ESTILISTAS)
     — si la columna no existe, agrega header y escribe.

Idempotente: re-run busca por título exacto antes de crear duplicados.
"""
import argparse
import base64
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding


SCOPE = "https://www.googleapis.com/auth/calendar https://www.googleapis.com/auth/spreadsheets"


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def get_token(sa_email: str, private_key: str) -> str:
    now = int(time.time())
    header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claim = b64url(
        json.dumps({
            "iss": sa_email,
            "scope": SCOPE,
            "aud": "https://oauth2.googleapis.com/token",
            "iat": now,
            "exp": now + 3600,
        }).encode()
    )
    key = serialization.load_pem_private_key(private_key.encode(), password=None)
    sig = key.sign((header + "." + claim).encode(), padding.PKCS1v15(), hashes.SHA256())
    jwt = header + "." + claim + "." + b64url(sig)
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=urllib.parse.urlencode({
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": jwt,
        }).encode(),
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())["access_token"]


def api(method: str, url: str, tok: str, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {tok}")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode()
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"error": body}


def list_sa_calendars(tok: str):
    st, data = api("GET", "https://www.googleapis.com/calendar/v3/users/me/calendarList", tok)
    return data.get("items", []) if st == 200 else []


def create_calendar(tok: str, title: str, timezone: str = "America/Santiago"):
    st, data = api(
        "POST",
        "https://www.googleapis.com/calendar/v3/calendars",
        tok,
        {"summary": title, "timeZone": timezone},
    )
    if st not in (200, 201):
        raise RuntimeError(f"create_calendar fail: {st} {data}")
    return data["id"]


def share_calendar(tok: str, calendar_id: str, email: str, role: str = "reader"):
    """
    role:
      reader — see all event details (free/busy + details)
      freeBusyReader — only busy/free, no details
      writer — edit events
      owner — full control
    """
    st, data = api(
        "POST",
        f"https://www.googleapis.com/calendar/v3/calendars/{urllib.parse.quote(calendar_id)}/acl?sendNotifications=true",
        tok,
        {"role": role, "scope": {"type": "user", "value": email}},
    )
    if st not in (200, 201):
        # 409 puede ser que ya existe la ACL
        print(f"  [warn] share_calendar {email}: {st} {data}")
        return False
    return True


def sheets_read(tok: str, sid: str, rng: str):
    from urllib.parse import quote
    st, data = api(
        "GET",
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{quote(rng)}",
        tok,
    )
    return data.get("values", []) if st == 200 else []


def sheets_update(tok: str, sid: str, rng: str, values):
    from urllib.parse import quote
    st, data = api(
        "PUT",
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{quote(rng)}?valueInputOption=USER_ENTERED",
        tok,
        {"values": values},
    )
    if st != 200:
        raise RuntimeError(f"sheets_update fail {st}: {data}")


def sheets_batch_update(tok: str, sid: str, requests: list):
    st, data = api(
        "POST",
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}:batchUpdate",
        tok,
        {"requests": requests},
    )
    if st != 200:
        raise RuntimeError(f"batchUpdate fail {st}: {data}")


def ensure_columns(rows, new_cols):
    """Si a la tabla ESTILISTAS le faltan columnas `new_cols`, las agrega al header.
    Devuelve la lista actualizada de headers + map nombre->índice."""
    if not rows:
        return [], {}
    headers = list(rows[0])
    added = []
    for c in new_cols:
        if c not in headers:
            headers.append(c)
            added.append(c)
    idx = {h: i for i, h in enumerate(headers)}
    return headers, idx, added


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="scripts/salon_config.json")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    g = cfg["google"]
    sid = g["spreadsheet_id"]

    tok = get_token(g["service_account_email"], g["private_key"])
    print(f"[info] token OK")

    # Leer hoja ESTILISTAS
    print("[info] leyendo ESTILISTAS...")
    rows = sheets_read(tok, sid, "ESTILISTAS!A1:Z")
    if not rows:
        print("[error] ESTILISTAS vacía")
        return 1
    headers, idx, added = ensure_columns(rows, ["calendar_id", "email"])
    print(f"[info] headers actuales: {headers}")
    if added:
        print(f"[info] columnas a agregar: {added}")

    # Si agregamos headers, reescribir fila 1
    if added:
        sheets_update(tok, sid, f"ESTILISTAS!A1", [headers])
        # Re-fetch rows
        rows = sheets_read(tok, sid, "ESTILISTAS!A1:Z")
        headers = rows[0]
        idx = {h: i for i, h in enumerate(headers)}

    # Emails temporales para testing (Carla real = adrian1983trading)
    email_override = {
        "e001": "adrian1983trading@gmail.com",  # Carla testing
    }

    # Listar calendarios existentes del SA para idempotencia
    existing = list_sa_calendars(tok)
    by_summary = {c["summary"]: c["id"] for c in existing}
    print(f"[info] SA ya tiene {len(existing)} calendarios: {list(by_summary.keys())}")

    updates = []
    for i, row in enumerate(rows[1:], start=2):  # start=2 porque fila 1 es header
        # Pad row a len(headers)
        row = list(row) + [""] * (len(headers) - len(row))
        est_id = row[idx.get("id", 0)]
        nombre = row[idx.get("nombre", 1)]
        activo = row[idx.get("activo", len(headers) - 1)]
        email_col = row[idx.get("email", -1)] if idx.get("email", -1) < len(row) else ""
        cal_col = row[idx.get("calendar_id", -1)] if idx.get("calendar_id", -1) < len(row) else ""

        if not est_id or str(activo).lower() == "false":
            continue

        email = email_override.get(est_id) or email_col or ""
        if not email:
            print(f"[skip] {est_id} {nombre}: sin email (override ni columna)")
            continue

        summary = f"Salón · {nombre}"
        if summary in by_summary:
            cal_id = by_summary[summary]
            print(f"[exists] {summary} -> {cal_id}")
        else:
            cal_id = create_calendar(tok, summary)
            print(f"[create] {summary} -> {cal_id}")

        # Compartir con la estilista (reader)
        share_calendar(tok, cal_id, email, role="reader")
        print(f"  [share] {email} (reader)")

        # Anotar updates para escribir al Sheet
        updates.append({
            "row": i,
            "calendar_id": cal_id,
            "email": email,
        })

    # Escribir calendar_id y email (si cambian) al Sheet
    cal_idx = idx["calendar_id"]
    em_idx = idx["email"]
    print(f"\n[write] actualizando {len(updates)} filas de ESTILISTAS...")
    for u in updates:
        # Columna = letra correspondiente
        def col(n):
            s = ""
            while n >= 0:
                s = chr(ord("A") + n % 26) + s
                n = n // 26 - 1
            return s
        cal_letter = col(cal_idx)
        em_letter = col(em_idx)
        sheets_update(tok, sid, f"ESTILISTAS!{cal_letter}{u['row']}", [[u["calendar_id"]]])
        sheets_update(tok, sid, f"ESTILISTAS!{em_letter}{u['row']}", [[u["email"]]])
    print("[done]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
