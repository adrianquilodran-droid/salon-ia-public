"""Reset idempotente del entorno QA en Sheets.

Borra filas con id (o telefono / clienta_id) que empiece con `qa_` o que
contenga `qa_test_` en la descripción. Nunca toca CONFIGURACION.
"""
from __future__ import annotations

from typing import Callable

from . import sheets_inspector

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
