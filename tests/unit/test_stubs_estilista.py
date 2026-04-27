"""Sprint 1.5 Capa 1 — agente ESTILISTA: 8 casos adicionales al smoke.

Phone: QA_ESTILISTA_PHONE o seed qa_est_001 (56900000001).

NOTA single-stylist mode: en el piloto sólo Elizabeth (e001) tiene
calendario real configurado. Las estilistas seed (qa_est_001, qa_est_002)
existen para validar el clasificador de rol pero NO tienen calendar_id
operativo. Tests que requieren write real al Calendar de la estilista
(bloquear, marcar_completada con cita propia) están xfail justificados.
"""
from __future__ import annotations

import os
import time
import uuid
from datetime import date, timedelta

import pytest


def _qa_est_has_cal():
    from conftest import qa_estilista_has_calendar
    return qa_estilista_has_calendar()


def _phone_est() -> str:
    p = os.environ.get("QA_ESTILISTA_PHONE", "")
    if p and p != "PENDING":
        return p
    return "56900000001"  # seed qa_est_001


def _phone_duena() -> str:
    return os.environ.get("QA_DUENA_PHONE", "56900000099")


def _next_weekday_iso(min_days: int = 3) -> str:
    d = date.today() + timedelta(days=min_days)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d.strftime("%Y-%m-%d")


# =====================================================================
# ver_agenda_hoy — 2 casos
# =====================================================================

def test_estilista_ver_agenda_hoy_sin_citas(seed_qa, waba):
    """Día futuro sin citas → graceful (status 200)."""
    qa_force = {
        "accion": "ver_agenda_hoy",
        "args": {"fecha": _next_weekday_iso(40)},
    }
    r = waba.send_message(_phone_est(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


def test_estilista_ver_agenda_fecha_argumento(seed_qa, waba):
    qa_force = {
        "accion": "ver_agenda_hoy",
        "args": {"fecha": _next_weekday_iso(7)},
    }
    r = waba.send_message(_phone_est(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


# =====================================================================
# bloquear_horario — 3 casos
# =====================================================================

def test_estilista_bloquear_two_step_lista(seed_qa, waba):
    """Sin confirmar=true: handler responde lista. Sin calendar_id en
    qa_est_001, handler rechaza con 'no tiene calendario configurado.'
    Aceptamos status 200 (handler responde graceful)."""
    f = _next_weekday_iso(min_days=14)
    qa_force = {
        "accion": "bloquear_horario",
        "args": {
            "fecha": f,
            "hora_inicio": "10:00",
            "hora_fin": "11:00",
            "motivo": "qa_test_step1",
        },
    }
    r = waba.send_message(_phone_est(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text


@pytest.mark.skipif(
    not _qa_est_has_cal(),
    reason="qa_est_001 sin calendar_id — ver docs/issues/setup-calendar-qa.md",
)
def test_estilista_bloquear_sin_solapamiento_crea(seed_qa, waba, sheets):
    f = _next_weekday_iso(min_days=15)
    motivo = f"qa_test_est_solo_{uuid.uuid4().hex[:6]}"
    qa_force = {
        "accion": "bloquear_horario",
        "args": {
            "fecha": f,
            "hora_inicio": "11:30",
            "hora_fin": "12:00",
            "motivo": motivo,
            "confirmar": True,
        },
    }
    r = waba.send_message(_phone_est(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200, r.text
    time.sleep(2)
    bloq = sheets.find_row(
        "AGENDA",
        lambda x: x.get("estado", "") == "bloqueo"
        and x.get("fecha", "") == f
        and x.get("hora_inicio", "") == "11:30",
    )
    assert bloq is not None


@pytest.mark.skipif(
    not _qa_est_has_cal(),
    reason="qa_est_001 sin calendar_id — ver docs/issues/setup-calendar-qa.md",
)
def test_estilista_bloquear_persiste_motivo(seed_qa, waba, sheets):
    f = _next_weekday_iso(min_days=16)
    motivo = f"qa_test_est_motivo_{uuid.uuid4().hex[:6]}"
    qa_force = {
        "accion": "bloquear_horario",
        "args": {
            "fecha": f,
            "hora_inicio": "12:30",
            "hora_fin": "13:00",
            "motivo": motivo,
            "confirmar": True,
        },
    }
    r = waba.send_message(_phone_est(), "(qa)", qa_force=qa_force)
    assert r.status_code == 200
    time.sleep(2)
    bloq = sheets.find_row(
        "AGENDA",
        lambda x: x.get("hora_inicio", "") == "12:30" and x.get("fecha", "") == f,
    )
    assert bloq is not None
    assert any(motivo in str(v) for v in bloq.values())


# =====================================================================
# marcar_completada — 3 casos
# =====================================================================

def test_estilista_marcar_completada_no_autorizada(seed_qa, waba, sheets):
    """ESTILISTA intenta cerrar cita asignada a OTRA estilista (e001) → handler
    rechaza con 'no está asignada a tú'.
    """
    tel = f"5690{(int(time.time()) + 30) % 1000000:06d}"
    f = _next_weekday_iso(min_days=18)
    waba.send_message(
        _phone_duena(), "(qa)",
        qa_force={
            "accion": "reservar_cita",
            "args": {
                "clienta_telefono": tel,
                "clienta_nombre": "QA NoAutoriz",
                "servicio_nombre": "Corte mujer",
                "estilista_id": "e001",
                "fecha": f,
                "hora": "10:00",
            },
        },
    )
    time.sleep(5)
    cli = sheets.find_row("CLIENTAS", lambda x: x.get("telefono", "") == tel)
    if cli is None:
        pytest.skip("No se pudo crear cita seed para test")
    cita = sheets.find_row(
        "AGENDA",
        lambda x: x.get("clienta_id", "") == cli["id"]
        and x.get("fecha", "") == f,
    )
    if cita is None:
        pytest.skip("No se pudo crear cita seed")
    r = waba.send_message(
        _phone_est(), "(qa)",
        qa_force={
            "accion": "marcar_completada",
            "args": {
                "cita_id": cita["id"],
                "forma_pago": "efectivo",
                "precio_final": 18000,
            },
        },
    )
    assert r.status_code == 200
    time.sleep(2)
    cita2 = sheets.find_row("AGENDA", lambda x: x.get("id", "") == cita["id"])
    assert cita2["estado"].lower() != "completada", (
        "estilista no autorizada NO debe completar la cita"
    )


@pytest.mark.skipif(
    not _qa_est_has_cal(),
    reason="qa_est_001 sin calendar_id — ver docs/issues/setup-calendar-qa.md",
)
def test_estilista_marcar_completada_propia_ok(seed_qa, waba, sheets):
    pytest.skip("qa_est_001 sin calendar — ver docs/issues/setup-calendar-qa.md")


@pytest.mark.skipif(
    not _qa_est_has_cal(),
    reason="qa_est_001 sin calendar_id — ver docs/issues/setup-calendar-qa.md",
)
def test_estilista_marcar_completada_ya_completada_rechaza(seed_qa, waba, sheets):
    pytest.skip("qa_est_001 sin calendar — ver docs/issues/setup-calendar-qa.md")
