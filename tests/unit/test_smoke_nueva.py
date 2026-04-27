"""Smoke tests Capa 1 — agente NO_REGISTRADA (2 tools)."""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.smoke


def _phone() -> str:
    return os.environ.get("QA_NUEVA_PHONE", "56900000099")


def test_nueva_consultar_disponibilidad(seed_qa, waba):
    from datetime import date, timedelta

    f = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    qa_force = {"accion": "consultar_disponibilidad", "args": {"fecha": f}}
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force, nombre_perfil="QA Nueva")
    assert r.status_code == 200, r.text
