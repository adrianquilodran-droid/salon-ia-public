"""Capa 2 — CLIENTA cancela su única cita futura.

Seed: la clienta tiene 1 cita activa en AGENDA.
Mensaje: "cancela mi cita".
Resultado esperado: cancelar_ultima_cita sin args, AGENDA actualizada
a estado=cancelada, evento del Calendar borrado.
"""
from __future__ import annotations

import time
from datetime import date, timedelta

import pytest

from helpers.conversation_runner import run_conversation

pytestmark = [pytest.mark.regression, pytest.mark.llm]


def _seed_cita_activa(sheets, clienta_telefono: str) -> str:
    """Inserta una cita activa para la clienta; devuelve cita_id."""
    cita_id = f"qa_cita_{int(time.time())}"
    fecha = (date.today() + timedelta(days=4)).strftime("%Y-%m-%d")
    # Schema mínimo — depende de hoja AGENDA. Si difiere, ajustar headers.
    sheets.append_rows(
        "AGENDA",
        [
            [
                cita_id,
                "qa_cli_001",
                clienta_telefono,
                "qa_est_001",
                "Corte mujer",
                fecha,
                "11:00",
                "30",
                "activa",
                "",
            ]
        ],
    )
    return cita_id


def test_clienta_cancelar_unica(seed_qa_clienta, sheets):
    phone = seed_qa_clienta
    cita_id = _seed_cita_activa(sheets, phone)

    results = run_conversation(
        phone=phone,
        turns=[
            {
                "text": "cancela mi cita",
                "expect": {
                    "action_called": "cancelar_ultima_cita",
                    "response_contains": ["cancel"],
                    "response_not_contains": ["error", "varias citas"],
                },
            }
        ],
    )

    res = results[0]
    assert res["status_code"] == 200, res["errors"]

    time.sleep(2)
    row = sheets.find_row("AGENDA", lambda r: r.get("id") == cita_id)
    assert row is not None, f"cita {cita_id} desapareció de AGENDA"
    estado = (row.get("estado") or "").lower()
    assert estado == "cancelada", f"estado esperado=cancelada, actual={estado!r}"

    # Calendar event: si existe columna evento_calendar_id en el row y
    # el handler lo borra, debería quedar vacío. Si la columna no existe
    # en la hoja, este check se omite silencioso.
    cal_id = row.get("evento_calendar_id", None)
    if cal_id is not None:
        assert cal_id in ("", None), (
            f"evento_calendar_id no se borró: {cal_id!r} (handler debe llamar Calendar API)"
        )
