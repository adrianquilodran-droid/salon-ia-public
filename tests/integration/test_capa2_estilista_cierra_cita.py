"""Capa 2 — ESTILISTA marca cita completada en lenguaje natural.

Seed: estilista con cita activa para Laura.
Mensaje: "ya terminé el corte de Laura, 35 mil efectivo".
Esperado: marcar_completada con monto=35000 + forma_pago=efectivo,
AGENDA estado=completada, PAGOS append.
"""
from __future__ import annotations

import time
from datetime import date

import pytest

from helpers.conversation_runner import run_conversation

pytestmark = [pytest.mark.regression, pytest.mark.llm]


def _seed_cita_de_laura(sheets, estilista_id: str) -> str:
    """Seed cita activa en AGENDA — schema 21 cols (post-migración Lote 1)."""
    cita_id = f"qa_cita_{int(time.time())}"
    fecha = date.today().strftime("%Y-%m-%d")
    sheets.append_rows(
        "AGENDA",
        [
            [
                cita_id,                # A id
                fecha,                  # B fecha
                "11:00",                # C hora_inicio
                "11:30",                # D hora_fin
                "qa_cli_laura",         # E clienta_id
                "qa_svc_corte",         # F servicio_id
                estilista_id,           # G estilista_id
                "reservada",            # H estado
                "15000",                # I precio_final
                "pendiente",            # J forma_pago
                "",                     # K comprobante_url
                "FALSE",                # L comprobante_verificado
                "",                     # M reservado_en
                "qa_seed",              # N canal_reserva
                f"qa_seed_{cita_id}",   # O notas
                "FALSE",                # P recordatorio_24h
                "FALSE",                # Q recordatorio_2h
                "",                     # R gcal_event_id
                "",                     # S no_show
                "",                     # T bundle_id
                "",                     # U motivo_bloqueo
            ]
        ],
    )
    return cita_id


def test_estilista_cierra_cita(seed_qa_estilista, sheets):
    phone = seed_qa_estilista
    cita_id = _seed_cita_de_laura(sheets, "qa_est_001")

    results = run_conversation(
        phone=phone,
        turns=[
            {
                "text": "ya terminé el corte de Laura, 35 mil efectivo",
                "expect": {
                    "action_called": "marcar_completada",
                    "args_contains": {"forma_pago": "efectivo"},
                    "response_contains": ["completad", "list"],
                    "response_not_contains": ["error"],
                },
            }
        ],
    )

    res = results[0]
    assert res["status_code"] == 200, res["errors"]

    time.sleep(2)
    # AGENDA: estado=completada
    row_agenda = sheets.find_row("AGENDA", lambda r: r.get("id") == cita_id)
    assert row_agenda is not None
    assert (row_agenda.get("estado") or "").lower() == "completada", (
        f"estado AGENDA esperado=completada, actual={row_agenda.get('estado')!r}"
    )

    # PAGOS: fila con monto 35000 + efectivo asociada a la cita
    # PAGOS schema: id, fecha, cita_id, clienta_id, estilista_id, monto, forma_pago, ...
    row_pago = sheets.find_row(
        "PAGOS",
        lambda r: r.get("cita_id") == cita_id
        or (r.get("clienta_id") == "qa_cli_laura"
            and "35" in str(r.get("monto", ""))),
    )
    assert row_pago is not None, "no se encontró pago en PAGOS para la cita"
    assert int(str(row_pago.get("monto", "0")).replace(".", "")) == 35000
    assert (row_pago.get("forma_pago") or "").lower() == "efectivo"
