#!/usr/bin/env python3
"""
migrate_agenda_cols.py — Migra los datos históricos de la hoja AGENDA tras Fix 1.2.

Antes de Fix 1.2:
  - col O (notas) se sobreescribía con `bundleSuffix` (5 chars) en reservas combo,
    y con `motivo` (texto libre) en filas de bloqueo.

Después de Fix 1.2:
  - col O queda como notas libres (vacía o texto libre).
  - col T = bundle_id.
  - col U = motivo_bloqueo.

Este script:
  1. Lee toda la hoja AGENDA (rango A2:U).
  2. Para cada fila:
     - Si estado == 'bloqueo' y col O no vacía → copia O a U, vacía O.
     - Si col O parece bundle_id (5 chars [a-z0-9], sin espacios) → copia O a T, vacía O.
     - Otras filas: deja O como está.
  3. Asegura headers en T y U (`bundle_id`, `motivo_bloqueo`).
  4. Es idempotente: si T ya tiene valor o si O ya está vacía, no escribe.
  5. Soporta `--dry-run` (default): solo imprime qué haría.
     Pasar `--apply` para escribir realmente.

Uso (desde Windows + paramiko para extraer GOOGLE_PRIVATE_KEY del container):

    python scripts/migrate_agenda_cols.py --dry-run
    python scripts/migrate_agenda_cols.py --apply

También acepta credenciales via env vars o --config (igual que onboarding_check.py).

Schema esperado tras Fix 1.2 (cols A–U):
  A id, B fecha, C hora_inicio, D hora_fin, E clienta_id, F servicio_id,
  G estilista_id, H estado, I precio_final, J forma_pago, K comprobante_url,
  L recordatorio_24h_enviado, M created_at, N canal_reserva, O notas,
  P recordatorio_2h_enviado, Q no_show, R gcal_event_id, S (libre),
  T bundle_id, U motivo_bloqueo.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any
from urllib import parse, request, error

# Reusar utilidades del onboarding_check
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from onboarding_check import (  # noqa: E402
    cargar_config,
    http_json,
    token_google_sheets,
)

BUNDLE_RE = re.compile(r"^[a-z0-9]{5}$")  # tal como lo genera reservar_cita
HEADERS_FINALES = {
    "S": "",  # libre
    "T": "bundle_id",
    "U": "motivo_bloqueo",
}


def col_letter(n: int) -> str:
    s = ""
    while n >= 0:
        s = chr(65 + n % 26) + s
        n = n // 26 - 1
    return s


def fetch_rango(token: str, sid: str, rango: str) -> list[list[str]]:
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/{parse.quote(rango)}"
    status, data = http_json(url, headers={"Authorization": f"Bearer {token}"})
    if status != 200 or not isinstance(data, dict):
        raise RuntimeError(f"GET {rango} HTTP {status}: {data}")
    return data.get("values", []) or []


def update_celda(token: str, sid: str, rango: str, valor: str) -> None:
    body = json.dumps({"values": [[valor]]}).encode()
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/"
        f"{parse.quote(rango)}?valueInputOption=USER_ENTERED"
    )
    req = request.Request(
        url,
        data=body,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with request.urlopen(req, timeout=20) as resp:
        resp.read()


def asegurar_headers(token: str, sid: str, dry_run: bool) -> None:
    """Verifica fila 1 col S/T/U y los rellena si están vacíos."""
    row1 = fetch_rango(token, sid, "AGENDA!A1:U1")
    if not row1:
        print("  [WARN] AGENDA está totalmente vacía, saltando headers")
        return
    headers = row1[0] + [""] * (21 - len(row1[0]))
    cambios = []
    for col, valor in HEADERS_FINALES.items():
        idx = ord(col) - 65
        actual = headers[idx] if idx < len(headers) else ""
        if not actual and valor:
            cambios.append((col, valor))
    if not cambios:
        print("  Headers S/T/U ya están seteados (idempotente).")
        return
    for col, valor in cambios:
        rango = f"AGENDA!{col}1"
        if dry_run:
            print(f"  [DRY] header {rango} ← {valor!r}")
        else:
            update_celda(token, sid, rango, valor)
            print(f"  [OK]  header {rango} ← {valor!r}")


def migrar_filas(token: str, sid: str, dry_run: bool) -> dict[str, int]:
    rows = fetch_rango(token, sid, "AGENDA!A2:U")
    stats = {
        "total": len(rows),
        "bloqueos_migrados": 0,
        "bundles_migrados": 0,
        "ya_migradas": 0,
        "saltadas_o_libre": 0,
    }
    for i, raw in enumerate(rows):
        # padding hasta col U (21 cols)
        row = list(raw) + [""] * (21 - len(raw))
        rownum = i + 2
        estado = (row[7] or "").strip().lower()
        notas_o = (row[14] or "").strip()
        bundle_t = (row[19] or "").strip()
        motivo_u = (row[20] or "").strip()

        # caso bloqueo: motivo en O → U
        if estado == "bloqueo" and notas_o:
            if motivo_u:
                # ya migrado antes
                stats["ya_migradas"] += 1
                continue
            target_u = f"AGENDA!U{rownum}"
            target_o = f"AGENDA!O{rownum}"
            if dry_run:
                print(f"  [DRY] row {rownum} bloqueo: O={notas_o!r} → U")
            else:
                update_celda(token, sid, target_u, notas_o)
                update_celda(token, sid, target_o, "")
                print(f"  [OK]  row {rownum} bloqueo: O={notas_o!r} → U")
            stats["bloqueos_migrados"] += 1
            continue

        # caso bundle: 5 chars alfanuméricos
        if notas_o and BUNDLE_RE.match(notas_o):
            if bundle_t:
                stats["ya_migradas"] += 1
                continue
            target_t = f"AGENDA!T{rownum}"
            target_o = f"AGENDA!O{rownum}"
            if dry_run:
                print(f"  [DRY] row {rownum} bundle: O={notas_o!r} → T")
            else:
                update_celda(token, sid, target_t, notas_o)
                update_celda(token, sid, target_o, "")
                print(f"  [OK]  row {rownum} bundle: O={notas_o!r} → T")
            stats["bundles_migrados"] += 1
            continue

        # nada que hacer: O ya libre (o texto que no es bundle ni bloqueo)
        stats["saltadas_o_libre"] += 1

    return stats


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="Ruta a salon_config.json")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--dry-run", action="store_true", help="Solo imprime, no escribe (default).")
    grp.add_argument("--apply", action="store_true", help="Aplica los cambios al Spreadsheet.")
    args = ap.parse_args()

    dry_run = not args.apply  # por seguridad: default = dry-run

    cfg = cargar_config(args.config)
    g = cfg.get("google", {})
    email = g.get("service_account_email", "")
    pk = g.get("private_key", "")
    sid = g.get("spreadsheet_id", "")
    if not (email and pk and sid):
        print("[FAIL] Faltan credenciales google.* (email/private_key/spreadsheet_id).")
        return 1

    token = token_google_sheets(email, pk)
    if not token:
        print("[FAIL] No se obtuvo access_token de Google.")
        return 1

    print(f"SalónOS — migrate_agenda_cols ({'DRY-RUN' if dry_run else 'APPLY'})")
    print(f"Spreadsheet: {sid}")

    print("\n[1] Verificando headers S/T/U")
    asegurar_headers(token, sid, dry_run)

    print("\n[2] Migrando filas")
    stats = migrar_filas(token, sid, dry_run)

    print("\nResumen:")
    for k, v in stats.items():
        print(f"  {k}: {v}")

    if dry_run:
        print("\n(dry-run — pasá --apply para escribir realmente)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
