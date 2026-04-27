"""Capa 2 — CLIENTA reserva una cita en un solo turno.

El LLM (gpt-4o-mini) debe inferir tool=reservar_cita con fecha/hora
correctas a partir de "el viernes a las 15:00".
"""
from __future__ import annotations

import time
from datetime import date, timedelta

import pytest

from helpers.conversation_runner import run_conversation

pytestmark = [pytest.mark.regression, pytest.mark.llm]


def _next_friday() -> str:
    today = date.today()
    days_ahead = (4 - today.weekday()) % 7  # 4 = viernes
    if days_ahead < 2:
        days_ahead += 7  # respetar RESERVA_ANTICIPACION_MIN_DIAS=2
    return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")


def test_clienta_reserva_simple(seed_qa_clienta, sheets):
    phone = seed_qa_clienta
    fecha_esperada = _next_friday()

    results = run_conversation(
        phone=phone,
        turns=[
            {
                "text": "Quiero corte el viernes a las 15:00",
                "expect": {
                    "action_called": "reservar_cita",
                    "args_contains": {"hora": "15:00"},
                    "response_contains": ["reservad", "agendad", "confirm"],
                    "response_not_contains": ["error"],
                },
            }
        ],
    )

    res = results[0]
    assert res["status_code"] == 200, f"errores: {res['errors']}"

    # Side effect: AGENDA tiene una fila con la clienta + fecha esperada.
    time.sleep(2)
    row = sheets.find_row(
        "AGENDA",
        lambda r: r.get("clienta_telefono") == phone
        and r.get("fecha") == fecha_esperada
        and r.get("hora") in ("15:00", "15:00:00"),
    )
    assert row is not None, (
        f"No hay cita en AGENDA para {phone} el {fecha_esperada} 15:00"
    )
    assert (row.get("estado") or "").lower() in ("activa", "confirmada", "")
