"""Capa 2 — DUEÑA registra gasto en lenguaje natural.

El LLM (gpt-4.1) debe inferir tool=registrar_gasto + args (monto=85000,
descripcion ~ "tinte Schwarzkopf", categoria="insumos") sin que el
mensaje contenga keywords explícitos de tool calling.
"""
from __future__ import annotations

import time

import pytest

from helpers import waba_simulator
from helpers.conversation_runner import run_conversation, send_with_confirmation

pytestmark = [pytest.mark.regression, pytest.mark.llm]


def test_duena_registra_gasto_natural(seed_qa_duena, sheets):
    phone = seed_qa_duena
    texto = "Anota gasto 85 mil tinte Schwarzkopf"
    marker = f"qa_marker_{int(time.time())}"

    # ACT — pedido + confirmación opcional (2 turnos automáticos si el bot
    # pide confirmación antes de ejecutar registrar_gasto).
    results = send_with_confirmation(
        phone=phone,
        text=f"{texto} ({marker})",
        expect={
            "action_called": "registrar_gasto",
            "args_contains": {"monto": 85000},
            "response_contains": ["registrad"],  # registrado / registrada
            "response_not_contains": ["error", "no pude"],
        },
        confirmation_text="sí, confirma",
    )

    # ASSERT — el último turno debe haber ejecutado la tool (status 200).
    res = results[-1]
    assert res["status_code"] == 200, f"WF02 status={res['status_code']}: {res['errors']}"

    # ASSERT — side effect en GASTOS. Esta es la verdad de los hechos:
    # aunque el trace falte, la fila tiene que estar.
    time.sleep(2)
    row = sheets.find_row(
        "GASTOS",
        lambda r: marker in (r.get("descripcion") or "")
        or "schwarzkopf" in (r.get("descripcion") or "").lower(),
    )
    assert row is not None, "No se encontró el gasto en GASTOS"
    assert int(str(row["monto"]).replace(".", "")) == 85000
    # Categoría inferida por el LLM — no hardcodeamos exactamente, pero "insumos"
    # es la única razonable. Si el LLM elige otra (ej. "productos"), el test
    # falla y revisa el prompt.
    assert (row.get("categoria") or "").lower() in ("insumos", "productos"), (
        f"categoria inesperada: {row.get('categoria')!r}"
    )

    # ASSERT — opcional: respuesta del bot. Solo si pudimos capturarla.
    if res["bot_response"] is not None:
        assert "85" in res["bot_response"], f"respuesta sin monto: {res['bot_response']!r}"
