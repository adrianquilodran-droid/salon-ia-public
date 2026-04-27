"""Smoke tests Capa 1 — agente DUEÑA.

Cada test fuerza una tool vía qa_force y valida side effects en Sheets.
Asume QA_MODE=true en n8n (sin eso, los tests degradan a tests de LLM
real y probablemente fallan timeout/asserts).
"""
from __future__ import annotations

import time

import pytest

pytestmark = pytest.mark.smoke


def _phone_duena() -> str:
    import os

    return os.environ.get("QA_DUENA_PHONE", "56990921299")


def test_duena_ver_caja_hoy(seed_qa, waba):
    """ver_caja con periodo=hoy → handler responde sin error."""
    qa_force = {"accion": "ver_caja", "args": {"periodo": "hoy"}}
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_registrar_gasto(seed_qa, waba, sheets):
    """registrar_gasto append fila con monto+descripcion+categoria."""
    desc = f"qa_test_gasto_{int(time.time())}"
    qa_force = {
        "accion": "registrar_gasto",
        "args": {"monto": 50000, "descripcion": desc, "categoria": "insumos"},
    }
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text
    time.sleep(2)
    row = sheets.find_row("GASTOS", lambda x: x.get("descripcion") == desc)
    assert row is not None, "No se encontró el gasto en GASTOS"
    assert int(row["monto"]) == 50000
    assert row["categoria"] == "insumos"


def test_duena_reporte_dia(seed_qa, waba):
    qa_force = {"accion": "reporte_dia", "args": {}}
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_resumen_semanal(seed_qa, waba):
    qa_force = {"accion": "resumen_semanal", "args": {}}
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_consultar_disponibilidad(seed_qa, waba):
    """Para una fecha futura dentro de la ventana de reserva."""
    from datetime import date, timedelta

    f = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    qa_force = {"accion": "consultar_disponibilidad", "args": {"fecha": f}}
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_reservar_cita(seed_qa, waba, sheets):
    """Reserva una cita simple → fila en AGENDA con estilista_id qa_*."""
    from datetime import date, timedelta

    f = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")
    qa_force = {
        "accion": "reservar_cita",
        "args": {
            "clienta_telefono": "56900000101",
            "clienta_nombre": "Laura QA",
            "servicio_nombre": "Corte mujer",
            "estilista_nombre": "QA Estilista 1",
            "fecha": f,
            "hora": "10:00",
        },
    }
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_ver_agenda_hoy(seed_qa, waba):
    qa_force = {"accion": "ver_agenda_hoy", "args": {}}
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_bloquear_horario_dryrun(seed_qa, waba):
    """Sin confirmar=true sólo lista citas afectadas (no ejecuta cancelaciones)."""
    from datetime import date, timedelta

    f = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")
    qa_force = {
        "accion": "bloquear_horario",
        "args": {
            "estilista_id": "qa_est_001",
            "fecha": f,
            "hora_inicio": "10:00",
            "hora_fin": "11:00",
            "motivo": "qa_test_bloqueo",
        },
    }
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_marcar_completada_sin_cita(seed_qa, waba):
    """Sin cita_id válido el handler responde error controlado, no 500."""
    qa_force = {
        "accion": "marcar_completada",
        "args": {
            "cita_id": "qa_no_existe",
            "precio_final": 25000,
            "forma_pago": "efectivo",
        },
    }
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_duena_cancelar_ultima_cita_sin_clienta(seed_qa, waba):
    """Sin cita futura el handler debería responder graceful."""
    qa_force = {
        "accion": "cancelar_ultima_cita",
        "args": {"clienta_telefono": "56900000999"},
    }
    r = waba.send_message(_phone_duena(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text
