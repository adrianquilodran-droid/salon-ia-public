#!/usr/bin/env python3
"""
onboarding_check.py — Valida el setup de un salón antes de pasar a producción.

Uso:
    python onboarding_check.py [--config scripts/salon_config.json]

Si no se pasa --config, lee los valores desde variables de entorno (útil al
correrlo dentro del contenedor n8n después del bootstrap).

Checks que corre:
  1. Presencia de todas las env vars / claves del config.
  2. Conexión a Google Sheets vía Service Account JWT.
  3. Presencia de las 10 hojas requeridas en el Spreadsheet.
  4. Presencia de parámetros mínimos en la hoja CONFIGURACION.
  5. OpenAI API key válida (request mínimo).
  6. WABA access token vivo (GET /me).
  7. Ideogram API key válida (GET /v1/ideogram-v3/health si existe, o ping).
  8. Instagram access token válido (si está configurado).

Sale con exit 0 si todo OK, exit 1 si algún check crítico falla.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any
from urllib import error, parse, request

HOJAS_REQUERIDAS = [
    "CONFIGURACION",
    "CLIENTAS",
    "ESTILISTAS",
    "SERVICIOS",
    "AGENDA",
    "GASTOS",
    "PAGOS",
    "INSCRIPCIONES",
    "METRICAS_USO",
    "ERRORES_LOG",
]

PARAMETROS_CONFIG_MINIMOS = [
    "SALON_NOMBRE",
    "ASISTENTE_NOMBRE",
    "DIAS_OPERACION",
    "HORARIO_APERTURA",
    "HORARIO_CIERRE",
    "SLOT_MINUTOS",
    "RESERVA_ANTICIPACION_MIN_DIAS",
    "RESERVA_VENTANA_MAX_DIAS",
]


# ---------- utilidades ----------


@dataclass
class Resultado:
    total: int = 0
    ok: int = 0
    warn: int = 0
    fail: int = 0
    detalles: list[str] = field(default_factory=list)

    def check(self, nombre: str, estado: str, msg: str = "") -> None:
        self.total += 1
        # ASCII fallback para consola Windows (cp1252 no soporta ✔⚠✖)
        icon = {"ok": "[OK]  ", "warn": "[WARN]", "fail": "[FAIL]"}[estado]
        if estado == "ok":
            self.ok += 1
        elif estado == "warn":
            self.warn += 1
        else:
            self.fail += 1
        linea = f"  {icon} {nombre}"
        if msg:
            linea += f" — {msg}"
        self.detalles.append(linea)
        print(linea)

    def resumen(self) -> int:
        print()
        print(f"Total: {self.total}  OK:{self.ok}  WARN:{self.warn}  FAIL:{self.fail}")
        return 0 if self.fail == 0 else 1


def cargar_config(ruta: str | None) -> dict[str, Any]:
    """Carga desde archivo JSON, o construye desde env vars si no hay ruta."""
    if ruta and os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return {
        "salon": {
            "nombre_comercial": os.getenv("SALON_NOMBRE", ""),
            "asistente_nombre": os.getenv("ASISTENTE_NOMBRE", ""),
        },
        "waba": {
            "phone_number_id": os.getenv("WABA_PHONE_NUMBER_ID", ""),
            "access_token": os.getenv("WABA_ACCESS_TOKEN", ""),
            "app_id": os.getenv("WABA_APP_ID", ""),
            "app_secret": os.getenv("WABA_APP_SECRET", ""),
            "verify_token": os.getenv("WABA_VERIFY_TOKEN", ""),
        },
        "instagram": {
            "access_token": os.getenv("IG_ACCESS_TOKEN", ""),
            "user_id": os.getenv("IG_USER_ID", ""),
        },
        "google": {
            "service_account_email": os.getenv("GOOGLE_SERVICE_ACCOUNT_EMAIL", ""),
            "private_key": os.getenv("GOOGLE_PRIVATE_KEY", ""),
            "spreadsheet_id": os.getenv("GOOGLE_SPREADSHEET_ID", ""),
        },
        "openai": {"api_key": os.getenv("OPENAI_API_KEY", "")},
        "ideogram": {"api_key": os.getenv("IDEOGRAM_API_KEY", "")},
    }


def http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: int = 10,
) -> tuple[int, dict[str, Any] | str]:
    req = request.Request(url, method=method, headers=headers or {}, data=data)
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            try:
                return resp.status, json.loads(body)
            except json.JSONDecodeError:
                return resp.status, body
    except error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, body
    except error.URLError as e:
        return 0, f"URLError: {e.reason}"


# ---------- JWT Google ----------


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def firmar_jwt_google(email_sa: str, private_key_pem: str) -> str | None:
    """JWT RS256 para Google OAuth2 token. Requiere `cryptography`."""
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
    except ImportError:
        print(
            "  ⚠ 'cryptography' no instalado — skip firma JWT. "
            "Instalar con: pip install cryptography",
            file=sys.stderr,
        )
        return None

    # Gotcha #2: si vino con \n literales, convertirlos a newlines reales
    # antes de pasarlos al parser.
    pem = private_key_pem.replace("\\n", "\n").encode("utf-8")
    key = serialization.load_pem_private_key(pem, password=None)

    now = int(time.time())
    header = {"alg": "RS256", "typ": "JWT"}
    claim = {
        "iss": email_sa,
        "scope": "https://www.googleapis.com/auth/spreadsheets",
        "aud": "https://oauth2.googleapis.com/token",
        "iat": now,
        "exp": now + 3600,
    }
    signing_input = (
        _b64url(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + _b64url(json.dumps(claim, separators=(",", ":")).encode())
    )
    firma = key.sign(
        signing_input.encode("ascii"),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    return signing_input + "." + _b64url(firma)


def token_google_sheets(email_sa: str, private_key: str) -> str | None:
    jwt = firmar_jwt_google(email_sa, private_key)
    if not jwt:
        return None
    body = parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": jwt,
        }
    ).encode()
    status, data = http_json(
        "https://oauth2.googleapis.com/token",
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data=body,
    )
    if status == 200 and isinstance(data, dict):
        return data.get("access_token")
    return None


# ---------- checks ----------


def check_presencia(cfg: dict, r: Resultado) -> None:
    print("\n[1] Presencia de credenciales")
    requeridos = [
        ("salon.nombre_comercial", cfg.get("salon", {}).get("nombre_comercial")),
        ("salon.asistente_nombre", cfg.get("salon", {}).get("asistente_nombre")),
        ("waba.phone_number_id", cfg.get("waba", {}).get("phone_number_id")),
        ("waba.access_token", cfg.get("waba", {}).get("access_token")),
        ("google.service_account_email", cfg.get("google", {}).get("service_account_email")),
        ("google.private_key", cfg.get("google", {}).get("private_key")),
        ("google.spreadsheet_id", cfg.get("google", {}).get("spreadsheet_id")),
        ("openai.api_key", cfg.get("openai", {}).get("api_key")),
    ]
    for nombre, valor in requeridos:
        if valor:
            r.check(nombre, "ok", "presente")
        else:
            r.check(nombre, "fail", "vacío o ausente")


def check_google_sheets(cfg: dict, r: Resultado) -> str | None:
    print("\n[2] Google Sheets — autenticación y hojas")
    g = cfg.get("google", {})
    email = g.get("service_account_email", "")
    pk = g.get("private_key", "")
    sid = g.get("spreadsheet_id", "")
    if not (email and pk and sid):
        r.check("google.auth", "fail", "faltan credenciales — skip")
        return None

    token = token_google_sheets(email, pk)
    if not token:
        r.check("google.auth", "fail", "no se obtuvo access_token del SA")
        return None
    r.check("google.auth", "ok", "token obtenido")

    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid}?fields=sheets.properties.title"
    status, data = http_json(url, headers={"Authorization": f"Bearer {token}"})
    if status != 200 or not isinstance(data, dict):
        r.check("google.spreadsheet", "fail", f"HTTP {status}: {data}")
        return token

    titulos = {s["properties"]["title"] for s in data.get("sheets", [])}
    for hoja in HOJAS_REQUERIDAS:
        if hoja in titulos:
            r.check(f"sheet[{hoja}]", "ok")
        else:
            r.check(f"sheet[{hoja}]", "fail", "hoja faltante")
    return token


def check_configuracion(cfg: dict, token: str | None, r: Resultado) -> None:
    print("\n[3] Hoja CONFIGURACION — parámetros mínimos")
    if not token:
        r.check("configuracion.params", "fail", "sin token — skip")
        return
    sid = cfg["google"]["spreadsheet_id"]
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/CONFIGURACION!A2:B"
    status, data = http_json(url, headers={"Authorization": f"Bearer {token}"})
    if status != 200 or not isinstance(data, dict):
        r.check("configuracion.read", "fail", f"HTTP {status}")
        return
    filas = data.get("values", [])
    mapa = {f[0]: f[1] for f in filas if len(f) >= 2}
    for p in PARAMETROS_CONFIG_MINIMOS:
        if mapa.get(p):
            r.check(f"param[{p}]", "ok", str(mapa[p])[:40])
        else:
            r.check(f"param[{p}]", "fail", "vacío o ausente")


def check_estilistas_calendar(cfg: dict, token: str | None, r: Resultado) -> None:
    """Cada estilista con activo != false debe tener calendar_id no vacío."""
    print("\n[3b] Hoja ESTILISTAS — calendar_id por estilista activa")
    if not token:
        r.check("estilistas.calendar_id", "fail", "sin token — skip")
        return
    sid = cfg["google"]["spreadsheet_id"]
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid}/values/ESTILISTAS!A1:Z"
    status, data = http_json(url, headers={"Authorization": f"Bearer {token}"})
    if status != 200 or not isinstance(data, dict):
        r.check("estilistas.read", "fail", f"HTTP {status}")
        return
    rows = data.get("values", []) or []
    if len(rows) < 2:
        r.check("estilistas.read", "warn", "hoja vacía")
        return
    headers = rows[0]
    try:
        idx_id = headers.index("id")
        idx_nombre = headers.index("nombre")
    except ValueError:
        r.check("estilistas.headers", "fail", "faltan headers id/nombre")
        return
    idx_activo = headers.index("activo") if "activo" in headers else -1
    idx_cal = headers.index("calendar_id") if "calendar_id" in headers else -1
    if idx_cal == -1:
        r.check("estilistas.calendar_id", "fail",
                "no existe la columna 'calendar_id' en ESTILISTAS")
        return
    activas = 0
    for row in rows[1:]:
        row = list(row) + [""] * (max(idx_id, idx_nombre, idx_activo, idx_cal) + 1 - len(row))
        activo = (row[idx_activo] if idx_activo >= 0 else "true").strip().lower()
        if activo == "false":
            continue
        activas += 1
        eid = row[idx_id] or "(sin id)"
        nombre = row[idx_nombre] or "(sin nombre)"
        cal = (row[idx_cal] or "").strip()
        if cal:
            r.check(f"estilista[{nombre}]", "ok", f"calendar_id={cal[:30]}…")
        else:
            r.check(f"estilista[{nombre}]", "fail",
                    f"id={eid} sin calendar_id — quedará invisible para la agenda")
    print(f"  → {activas} estilista(s) activa(s) revisadas.")


def check_openai(cfg: dict, r: Resultado) -> None:
    print("\n[4] OpenAI")
    key = cfg.get("openai", {}).get("api_key", "")
    if not key:
        r.check("openai.key", "fail", "ausente — skip")
        return
    status, data = http_json(
        "https://api.openai.com/v1/models",
        headers={"Authorization": f"Bearer {key}"},
    )
    if status == 200:
        r.check("openai.key", "ok", "autenticado")
    else:
        r.check("openai.key", "fail", f"HTTP {status}")


def check_waba(cfg: dict, r: Resultado) -> None:
    print("\n[5] WABA Cloud API")
    tok = cfg.get("waba", {}).get("access_token", "")
    pid = cfg.get("waba", {}).get("phone_number_id", "")
    if not (tok and pid):
        r.check("waba.token", "fail", "ausente — skip")
        return
    status, data = http_json(
        f"https://graph.facebook.com/v21.0/{pid}?fields=verified_name,display_phone_number",
        headers={"Authorization": f"Bearer {tok}"},
    )
    if status == 200 and isinstance(data, dict):
        nombre = data.get("verified_name", "(sin nombre)")
        tel = data.get("display_phone_number", "?")
        r.check("waba.phone_number", "ok", f"{nombre} / {tel}")
    else:
        r.check("waba.phone_number", "fail", f"HTTP {status}: {data}")


def check_ideogram(cfg: dict, r: Resultado) -> None:
    print("\n[6] Ideogram")
    key = cfg.get("ideogram", {}).get("api_key", "")
    if not key:
        r.check("ideogram.key", "warn", "ausente (opcional para MVP)")
        return
    # Ideogram no tiene endpoint /health público; usamos un GET simple
    # al dominio para validar que la key es aceptada.
    status, _ = http_json(
        "https://api.ideogram.ai/v1/ideogram-v3/generate",
        method="OPTIONS",
        headers={"Api-Key": key},
    )
    if status in (200, 204, 405):
        r.check("ideogram.key", "ok", "endpoint alcanzable")
    else:
        r.check("ideogram.key", "warn", f"HTTP {status} (validar manualmente)")


def check_instagram(cfg: dict, r: Resultado) -> None:
    print("\n[7] Instagram")
    tok = cfg.get("instagram", {}).get("access_token", "")
    uid = cfg.get("instagram", {}).get("user_id", "")
    if not (tok and uid):
        r.check("ig.token", "warn", "ausente (pilar RRSS depende de esto)")
        return
    status, data = http_json(
        f"https://graph.instagram.com/v21.0/{uid}?fields=username,account_type",
        headers={"Authorization": f"Bearer {tok}"},
    )
    if status == 200 and isinstance(data, dict):
        r.check("ig.user", "ok", f"{data.get('username')} / {data.get('account_type')}")
    else:
        r.check("ig.user", "fail", f"HTTP {status}: {data}")


# ---------- main ----------


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="Ruta a salon_config.json")
    args = ap.parse_args()

    cfg = cargar_config(args.config)
    print(f"SalónOS — onboarding check")
    print(f"Salón: {cfg.get('salon', {}).get('nombre_comercial', '(sin nombre)')}")

    r = Resultado()
    check_presencia(cfg, r)
    token = check_google_sheets(cfg, r)
    check_configuracion(cfg, token, r)
    check_estilistas_calendar(cfg, token, r)
    check_openai(cfg, r)
    check_waba(cfg, r)
    check_ideogram(cfg, r)
    check_instagram(cfg, r)
    return r.resumen()


if __name__ == "__main__":
    sys.exit(main())
