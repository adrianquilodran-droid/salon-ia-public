"""Smoke tests Capa 1 — agente CLIENTA (selección crítica)."""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.smoke


def _phone() -> str:
    # Laura QA según seed_clientas.csv
    return os.environ.get("QA_CLIENTA_PHONE", "56900000101")


def test_clienta_ver_mi_proxima_cita(seed_qa, waba):
    qa_force = {"accion": "ver_mi_proxima_cita", "args": {}}
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_clienta_ver_mi_historial(seed_qa, waba):
    qa_force = {"accion": "ver_mi_historial", "args": {}}
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_clienta_cancelar_ultima_cita_sin_cita(seed_qa, waba):
    qa_force = {"accion": "cancelar_ultima_cita", "args": {}}
    r = waba.send_message(_phone(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text
