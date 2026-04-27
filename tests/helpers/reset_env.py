"""Reset idempotente del entorno QA en Sheets + Calendar.

Borra filas con id (o telefono / clienta_id) que empiece con `qa_` o que
contenga `qa_test_` en la descripción. Nunca toca CONFIGURACION.

`reset_qa_calendar` borra eventos del Google Calendar de la estilista
piloto (Elizabeth) cuyo summary contenga teléfonos QA generados
(56XXXXXXXXX) en una ventana de hoy+1 a hoy+45 días.
"""
from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import requests

from . import _jwt, sheets_inspector

# Heurísticas por hoja: cómo identificar filas QA.
# Cada predicado recibe el row dict (header→valor) y devuelve True para borrar.

QA_PREFIX = "qa_"


def _starts_qa(s: str) -> bool:
    return isinstance(s, str) and s.lower().startswith(QA_PREFIX)


def _contains_qa(s: str) -> bool:
    return isinstance(s, str) and "qa_" in s.lower()


def _is_qa_test_clienta(r: dict) -> bool:
    """Heurística: clienta creada por handler durante tests QA.

    Identificador: id 'cli...' (no qa_) Y telefono empieza con '5690'/'5691'
    (los rangos que generan los tests via int(time.time()) % 1000000).
    """
    cid = r.get("id", "")
    tel = r.get("telefono", "")
    if not cid.startswith("cli") or cid.startswith("qa_"):
        return False
    return tel.startswith("5690") or tel.startswith("5691")


_PREDICATES: dict[str, Callable[[dict], bool]] = {
    "CLIENTAS": lambda r: _starts_qa(r.get("id", ""))
    or _starts_qa(r.get("telefono", ""))
    or _is_qa_test_clienta(r),
    "ESTILISTAS": lambda r: _starts_qa(r.get("id", "")),
    "SERVICIOS": lambda r: _starts_qa(r.get("id", ""))
    or _starts_qa(r.get("estilista_id", "")),
    "AGENDA": lambda r: _starts_qa(r.get("id", ""))
    or _starts_qa(r.get("clienta_id", ""))
    or _starts_qa(r.get("estilista_id", "")),
    "GASTOS": lambda r: _starts_qa(r.get("id", ""))
    or _contains_qa(r.get("descripcion", "")),
    "PAGOS": lambda r: _starts_qa(r.get("id", ""))
    or _starts_qa(r.get("clienta_id", ""))
    or _starts_qa(r.get("cita_id", "")),
    "INSCRIPCIONES": lambda r: _starts_qa(r.get("telefono", "")),
}


# ---------------------------------------------------------------------
# Calendar reset
# ---------------------------------------------------------------------

# Calendar de Elizabeth (estilista piloto, e001). Configurable via env por
# regla #1 (cero hardcode). Default = el calendar conocido del piloto.
_DEFAULT_QA_CALENDAR_ID = (
    "89acc1ca2566b16e9534f988d0870cf9d8e3cd4aec9774fa5ddb25e81c1ea228"
    "@group.calendar.google.com"
)


def _qa_calendar_id() -> str:
    return os.environ.get("QA_CALENDAR_ID", _DEFAULT_QA_CALENDAR_ID)


# Patrón teléfono QA: los tests generan tels con `5690{int(time.time())%1000000}`
# o similar — todos empiezan por 5690 o 5691 con 11 dígitos totales.
_QA_PHONE_RE = re.compile(r"569[01]\d{7}")


def _is_qa_event(event: dict) -> bool:
    """Heurística conservadora: borra solo si el evento tiene marcadores QA.

    Marcadores aceptables (cualquiera):
    - summary contiene un teléfono que matchea patrón QA (5690.../5691...)
    - description contiene 'qa_' o 'QA Promo' o 'QA Combo' etc.
    - description contiene 'reservado_por_bot: true' Y un cita_id matcheando
      'c' + 10 chars alfanuméricos (los del bot).
    """
    summary = event.get("summary", "") or ""
    description = event.get("description", "") or ""
    if _QA_PHONE_RE.search(summary):
        return True
    if _QA_PHONE_RE.search(description):
        return True
    desc_low = description.lower()
    if "qa_" in desc_low or "qa promo" in desc_low or "qa combo" in desc_low:
        return True
    if "reservado_por_bot" in desc_low and re.search(r"\bc[a-z0-9]{10}\b", description):
        # Solo si además hay teléfono QA en cualquier parte
        if _QA_PHONE_RE.search(description) or _QA_PHONE_RE.search(summary):
            return True
    return False


def reset_qa_calendar(
    calendar_id: str | None = None,
    days_ahead_min: int = 1,
    days_ahead_max: int = 45,
) -> int:
    """Borra eventos QA del calendar.

    Ventana acotada para reducir riesgo de borrar citas reales: solo
    eventos con start.dateTime entre hoy+`days_ahead_min` y
    hoy+`days_ahead_max`. Dentro de esa ventana, aplica `_is_qa_event`.

    Si falta `VPS`/credenciales de Calendar API, retorna 0 sin romper.
    Devuelve cantidad de eventos borrados.
    """
    cid = calendar_id or _qa_calendar_id()
    try:
        tok = _jwt.get_access_token(
            scope="https://www.googleapis.com/auth/calendar"
        )
    except Exception as e:  # noqa: BLE001
        print(f"[reset_qa_calendar] JWT error, skip: {e}")
        return 0
    today = datetime.now(tz=timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    time_min = (today + timedelta(days=days_ahead_min)).isoformat()
    time_max = (today + timedelta(days=days_ahead_max)).isoformat()
    base = f"https://www.googleapis.com/calendar/v3/calendars/{cid}/events"
    headers = {"Authorization": f"Bearer {tok}"}
    deleted = 0
    page_token: str | None = None
    try:
        while True:
            params = {
                "timeMin": time_min,
                "timeMax": time_max,
                "singleEvents": "true",
                "maxResults": 250,
                "showDeleted": "false",
            }
            if page_token:
                params["pageToken"] = page_token
            r = requests.get(base, headers=headers, params=params, timeout=30)
            if r.status_code in (403, 404):
                # Sin permisos o calendar inexistente — no bloquear.
                print(
                    f"[reset_qa_calendar] {r.status_code} en list events; "
                    f"calendar={cid[:30]}... skip."
                )
                return deleted
            r.raise_for_status()
            data = r.json()
            for ev in data.get("items", []):
                if not _is_qa_event(ev):
                    continue
                ev_id = ev.get("id")
                if not ev_id:
                    continue
                dr = requests.delete(
                    f"{base}/{ev_id}", headers=headers, timeout=30
                )
                if dr.status_code in (200, 204, 410):
                    deleted += 1
                else:
                    print(
                        f"[reset_qa_calendar] delete {ev_id} → {dr.status_code}"
                    )
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    except Exception as e:  # noqa: BLE001
        print(f"[reset_qa_calendar] warning: {e}")
    return deleted


def clear_qa_rows() -> dict[str, int]:
    """Borra filas QA de cada hoja. Devuelve {hoja: filas_borradas}."""
    out = {}
    for sheet, pred in _PREDICATES.items():
        try:
            n = sheets_inspector.clear_rows_matching(sheet, pred)
        except Exception as e:  # noqa: BLE001
            n = -1
            print(f"[reset_env] error en {sheet}: {e}")
        out[sheet] = n
    return out


if __name__ == "__main__":
    import os
    from pathlib import Path

    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env.qa")
    if not os.environ.get("GOOGLE_SPREADSHEET_ID_QA"):
        raise SystemExit(".env.qa no configurado")
    print(clear_qa_rows())
