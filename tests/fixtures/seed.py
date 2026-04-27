"""Lee los CSVs de fixtures y los sube a Sheets QA.

Antes de seed corre reset_env para garantizar idempotencia: filas qa_*
preexistentes se borran y se vuelven a crear desde el CSV.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from helpers import reset_env, sheets_inspector  # noqa: E402

_CSV_TO_SHEET = {
    "seed_estilistas.csv": "ESTILISTAS",
    "seed_clientas.csv": "CLIENTAS",
    "seed_servicios.csv": "SERVICIOS",
}


def _load_csv(path: Path) -> list[list[str]]:
    with path.open(encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return []
    headers = rows[0]
    return [headers] + rows[1:]


def run() -> dict[str, int]:
    """Idempotente: limpia QA, luego inserta los CSVs."""
    reset_env.clear_qa_rows()
    counts = {}
    for csv_name, sheet_name in _CSV_TO_SHEET.items():
        path = ROOT / csv_name
        rows = _load_csv(path)
        if len(rows) < 2:
            counts[sheet_name] = 0
            continue
        # Pasamos sólo data, sin header (la hoja ya tiene fila 1).
        sheets_inspector.append_rows(sheet_name, rows[1:])
        counts[sheet_name] = len(rows) - 1
    return counts


if __name__ == "__main__":
    import os

    from dotenv import load_dotenv

    load_dotenv(ROOT.parent / ".env.qa")
    if not os.environ.get("GOOGLE_SPREADSHEET_ID_QA"):
        raise SystemExit(".env.qa no configurado")
    print(run())
