"""Capa 2 — bienvenida a teléfono no registrado.

Mensaje "hola" desde un teléfono nuevo. Validar:
- respuesta del bot incluye nombre del salón + invitación a registrarse.
- INSCRIPCIONES tiene exactamente 1 fila tras 3 envíos (idempotencia).
"""
from __future__ import annotations

import os
import time

import pytest

from helpers.conversation_runner import run_conversation

pytestmark = [pytest.mark.regression, pytest.mark.llm]


def test_no_registrada_bienvenida(seed_qa_nueva, sheets):
    phone = seed_qa_nueva
    salon = os.environ.get("QA_SALON_NOMBRE", "")  # opcional para validar contains

    # 1er saludo
    results = run_conversation(
        phone=phone,
        turns=[
            {
                "text": "hola",
                "expect": {
                    "response_contains": ["registr"],  # invitación a registrarse
                    "response_not_contains": ["error"],
                },
            }
        ],
    )
    assert results[0]["status_code"] == 200, results[0]["errors"]

    if results[0]["bot_response"] and salon:
        assert salon.lower() in results[0]["bot_response"].lower(), (
            f"respuesta sin nombre del salón ({salon!r}): {results[0]['bot_response']!r}"
        )

    # 2 saludos más para validar idempotencia
    run_conversation(
        phone=phone, turns=[{"text": "hola otra vez", "expect": {}}]
    )
    run_conversation(
        phone=phone, turns=[{"text": "buenas", "expect": {}}]
    )

    time.sleep(2)
    rows = sheets.find_rows("INSCRIPCIONES", lambda r: r.get("telefono") == phone)
    assert len(rows) == 1, (
        f"INSCRIPCIONES debe tener 1 fila por teléfono, hay {len(rows)} para {phone}"
    )
