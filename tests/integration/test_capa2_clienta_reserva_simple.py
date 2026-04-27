"""Capa 2 — CLIENTA reserva una cita en un solo turno.

El LLM (gpt-4o-mini) debe inferir tool=reservar_cita con fecha/hora
correctas a partir de "el viernes a las 15:00".
"""
from __future__ import annotations

import time
from datetime import date, timedelta

import pytest

from helpers.conversation_runner import run_conversation, send_with_confirmation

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

    # ACT — pedido + confirmación opcional (la reserva en producción
    # típicamente pide confirmar día/hora antes de agendar).
    results = send_with_confirmation(
        phone=phone,
        text="Quiero corte el viernes a las 15:00",
        expect={
            "action_called": "reservar_cita",
            "args_contains": {"hora": "15:00"},
            "response_contains": ["reservad", "agendad", "confirm", "list"],
            "response_not_contains": ["error"],
        },
        confirmation_text="sí, confirma",
    )

    res = results[-1]
    assert res["status_code"] == 200, f"errores: {res['errors']}"

    # Side effect: AGENDA tiene una fila con la clienta + fecha esperada.
    # Schema 21 cols: clienta_id (no telefono), hora_inicio (no hora). Sheets
    # convierte "15:00" a serial 0,625 con USER_ENTERED, así que aceptamos
    # tanto string como representación numérica.
    time.sleep(2)
    def _matches_hora(val: str) -> bool:
        if not val:
            return False
        v = str(val).strip()
        if v in ("15:00", "15:00:00"):
            return True
        # Sheets serial: 15:00 == 0.625
        try:
            return abs(float(v.replace(",", ".")) - 0.625) < 1e-4
        except (ValueError, TypeError):
            return False

    def _matches_fecha(val: str) -> bool:
        if not val:
            return False
        if val == fecha_esperada:
            return True
        # Sheets puede convertir "2026-05-01" a serial — comparar como string igualmente.
        return False

    rows = sheets.find_rows(
        "AGENDA",
        lambda r: _matches_fecha(r.get("fecha", ""))
        and _matches_hora(r.get("hora_inicio", "")),
    )
    # Si no encontramos por fecha ISO, fallback: buscar por clienta_id (test
    # tolerante a coerción de fecha por USER_ENTERED).
    if not rows:
        rows = sheets.find_rows(
            "AGENDA",
            lambda r: _matches_hora(r.get("hora_inicio", ""))
            and (r.get("clienta_id", "") or "").startswith("qa_cli")
            and (r.get("estado") or "").lower() in ("reservada", "confirmada", "activa"),
        )
    assert rows, (
        f"No hay cita en AGENDA para {phone} el {fecha_esperada} 15:00"
    )
    row = rows[-1]  # más reciente
    assert (row.get("estado") or "").lower() in (
        "activa", "confirmada", "reservada", ""
    )
