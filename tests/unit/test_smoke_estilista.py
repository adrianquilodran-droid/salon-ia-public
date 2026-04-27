"""Smoke tests Capa 1 — agente ESTILISTA (3 tools)."""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.smoke


def _phone() -> str:
    return os.environ.get("QA_ESTILISTA_PHONE", "56900000001")


def test_estilista_ver_agenda_hoy(seed_qa, waba):
    qa_force = {"accion": "ver_agenda_hoy", "args": {}}
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_estilista_bloquear_horario(seed_qa, waba):
    from datetime import date, timedelta

    f = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")
    qa_force = {
        "accion": "bloquear_horario",
        "args": {
            "fecha": f,
            "hora_inicio": "14:00",
            "hora_fin": "15:00",
            "motivo": "qa_test_break",
        },
    }
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_estilista_marcar_completada_sin_cita(seed_qa, waba):
    qa_force = {
        "accion": "marcar_completada",
        "args": {
            "cita_id": "qa_no_existe",
            "forma_pago": "efectivo",
        },
    }
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text
