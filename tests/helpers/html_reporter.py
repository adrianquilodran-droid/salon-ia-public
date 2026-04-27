"""Reporte HTML post-corrida — STUB Sprint 2.

Sprint 4 integrará columnas custom (tiempo, costo por test, cache hit,
side effects validados, judge verdicts). Por ahora este módulo solo
expone una función placeholder que post-procesa el JSON output de
``pytest --json-report`` y escribe un index.html mínimo.

Uso esperado (cuando se implemente)::

    pytest --json-report --json-report-file=reports/raw.json -m regression
    python -m helpers.html_reporter reports/raw.json reports/

Por ahora ``generate_report`` solo escribe un placeholder informando que
el reporte enriquecido es Sprint 4.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def generate_report(input_json: Path | str, output_dir: Path | str) -> Path:
    """Genera un reporte HTML mínimo a partir del JSON de pytest-json-report.

    Returns:
        Path al index.html escrito.
    """
    out_dir = Path(output_dir) / datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        data: dict[str, Any] = json.loads(Path(input_json).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        data = {"_error": str(e)}

    summary = data.get("summary") or {}
    tests = data.get("tests") or []

    html = [
        "<!doctype html><meta charset='utf-8'>",
        "<title>QA SalónOS — reporte (stub)</title>",
        "<h1>QA SalónOS — reporte (stub Sprint 2)</h1>",
        f"<p><b>Generado:</b> {datetime.utcnow().isoformat()}Z</p>",
        f"<p><b>Resumen:</b> total={summary.get('total', '?')} "
        f"passed={summary.get('passed', 0)} failed={summary.get('failed', 0)} "
        f"skipped={summary.get('skipped', 0)}</p>",
        "<p><i>Las columnas enriquecidas (costo, cache hit, side effects "
        "validados, judge verdicts) son Sprint 4.</i></p>",
        "<table border='1' cellpadding='6' cellspacing='0'>",
        "<tr><th>nodeid</th><th>outcome</th><th>duration (s)</th></tr>",
    ]
    for t in tests:
        html.append(
            f"<tr><td>{t.get('nodeid', '?')}</td>"
            f"<td>{t.get('outcome', '?')}</td>"
            f"<td>{t.get('duration', 0):.2f}</td></tr>"
        )
    html.append("</table>")

    out_file = out_dir / "index.html"
    out_file.write_text("\n".join(html), encoding="utf-8")
    return out_file


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        raise SystemExit(
            "uso: python -m helpers.html_reporter <input.json> <output_dir>"
        )
    print(generate_report(sys.argv[1], sys.argv[2]))
