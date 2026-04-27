"""Runner de conversaciones multi-turno contra WF02 (Sprint 2 — Capa 2).

A diferencia del Sprint 1 (que usaba ``qa_force`` para saltear OpenAI),
este runner postea texto natural y deja que el LLM real decida la
``accion``. Cada turno valida los criterios declarados y captura la
respuesta del bot para inspección posterior.

Uso típico:

    from helpers.conversation_runner import run_conversation

    results = run_conversation(
        phone="56990921299",
        turns=[
            {
                "text": "Anota gasto 85 mil tinte Schwarzkopf",
                "expect": {
                    "action_called": "registrar_gasto",
                    "args_contains": {"monto": 85000},
                    "response_contains": ["registrado"],
                },
            },
        ],
    )

Cada turno retorna un dict con shape::

    {
        "turn_index": int,
        "text_sent": str,
        "status_code": int,
        "exec_id": Optional[str],
        "bot_response": Optional[str],
        "checks": {"action_called": bool|None, "args_contains": bool|None, ...},
        "passed": bool,
        "errors": list[str],
    }

DECISIÓN: la captura de ``bot_response`` y ``action_called`` requiere que
el WF02 escriba un trace en ``/tmp/state/qa_trace/<wa_message_id>.json``
(ver ``state_inspector.read_qa_trace``). Si el trace no aparece tras
``trace_timeout_s`` segundos, el runner registra el error pero sigue con
los siguientes turnos — los asserts del test sabrán cómo reaccionar.

Esa instrumentación todavía NO existe en el WF02 (pendiente Sprint 2.5
junto con la decisión de container QA). Por ahora el runner funciona
"a oscuras" — devuelve status_code y deja los demás campos en ``None``.
"""
from __future__ import annotations

import os
import time
from typing import Any, Optional

import requests

from . import state_inspector, waba_simulator


def _trace_timeout() -> int:
    return int(os.environ.get("QA_TRACE_TIMEOUT_SECONDS", "8"))


def _default_delay() -> float:
    return float(os.environ.get("QA_TURN_DELAY_SECONDS", "1.0"))


def _read_trace(wa_message_id: str) -> Optional[dict[str, Any]]:
    """Lee /tmp/state/qa_trace/<wa_message_id>.json del container.

    El trace lo escribe (a futuro) el WF02 en un Code node post-handler
    con shape::

        {
            "exec_id": "...",
            "rol": "DUENA",
            "accion": "registrar_gasto",
            "args": {...},
            "bot_response": "Listo, gasto de 85 mil registrado.",
            "ts": 1745000000
        }
    """
    try:
        return state_inspector.read_qa_trace(wa_message_id)  # type: ignore[attr-defined]
    except AttributeError:
        # Aún no implementado en state_inspector — devolver None.
        return None
    except Exception:  # noqa: BLE001
        return None


def _wait_for_trace(wa_message_id: str, timeout_s: int) -> Optional[dict[str, Any]]:
    deadline = time.time() + timeout_s
    poll = 0.5
    while time.time() < deadline:
        tr = _read_trace(wa_message_id)
        if tr:
            return tr
        time.sleep(poll)
    return None


def _check_args_contains(actual: dict[str, Any], expected: dict[str, Any]) -> bool:
    for k, v in expected.items():
        if k not in actual:
            return False
        # Match laxo: si v es str, comparar lowercase substring; si no, ==.
        av = actual[k]
        if isinstance(v, str) and isinstance(av, str):
            if v.lower() not in av.lower():
                return False
        else:
            if av != v:
                return False
    return True


def _evaluate_turn(
    expect: dict[str, Any],
    trace: Optional[dict[str, Any]],
    bot_response: Optional[str],
) -> tuple[dict[str, Any], list[str]]:
    checks: dict[str, Any] = {}
    errors: list[str] = []

    if "action_called" in expect:
        want = expect["action_called"]
        got = (trace or {}).get("accion")
        ok = got == want
        checks["action_called"] = ok
        if not ok:
            errors.append(f"action_called: esperado={want!r}, actual={got!r}")

    if "args_contains" in expect:
        want = expect["args_contains"]
        got = (trace or {}).get("args") or {}
        ok = _check_args_contains(got, want)
        checks["args_contains"] = ok
        if not ok:
            errors.append(f"args_contains: esperado⊆{want!r}, actual={got!r}")

    if "response_contains" in expect:
        want_list = expect["response_contains"]
        if isinstance(want_list, str):
            want_list = [want_list]
        if bot_response is None:
            checks["response_contains"] = None
            errors.append("response_contains: no se capturó bot_response (trace ausente)")
        else:
            low = bot_response.lower()
            missing = [w for w in want_list if w.lower() not in low]
            ok = not missing
            checks["response_contains"] = ok
            if not ok:
                errors.append(f"response_contains: faltan {missing!r}")

    if "response_not_contains" in expect:
        nope = expect["response_not_contains"]
        if isinstance(nope, str):
            nope = [nope]
        if bot_response is None:
            checks["response_not_contains"] = None
            errors.append("response_not_contains: no se capturó bot_response")
        else:
            low = bot_response.lower()
            present = [w for w in nope if w.lower() in low]
            ok = not present
            checks["response_not_contains"] = ok
            if not ok:
                errors.append(f"response_not_contains: aparecieron {present!r}")

    return checks, errors


def run_conversation(
    phone: str,
    turns: list[dict[str, Any]],
    delay_s: Optional[float] = None,
    nombre_perfil: str = "",
    trace_timeout_s: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Ejecuta una conversación turno por turno.

    Args:
        phone: teléfono del que envía (e164 sin +).
        turns: lista de ``{text, expect}`` (ver docstring del módulo).
        delay_s: pausa entre turnos. Default: ``QA_TURN_DELAY_SECONDS`` (1s).
        nombre_perfil: nombre de perfil WhatsApp (opcional).
        trace_timeout_s: cuánto esperar el trace. Default 8s.

    Returns:
        lista de resultados por turno.
    """
    if delay_s is None:
        delay_s = _default_delay()
    if trace_timeout_s is None:
        trace_timeout_s = _trace_timeout()

    results: list[dict[str, Any]] = []
    for i, turn in enumerate(turns):
        text = turn["text"]
        expect = turn.get("expect", {})

        wa_id = f"qa_{int(time.time() * 1000)}_{i}"
        try:
            resp: requests.Response = waba_simulator.send_message(
                phone=phone,
                text=text,
                nombre_perfil=nombre_perfil,
                extra={"wa_message_id": wa_id},
            )
            status = resp.status_code
        except Exception as e:  # noqa: BLE001
            results.append(
                {
                    "turn_index": i,
                    "text_sent": text,
                    "status_code": None,
                    "exec_id": None,
                    "bot_response": None,
                    "trace": None,
                    "checks": {},
                    "passed": False,
                    "errors": [f"send_message excepción: {e!r}"],
                }
            )
            if i < len(turns) - 1:
                time.sleep(delay_s)
            continue

        trace = _wait_for_trace(wa_id, trace_timeout_s)
        bot_response = (trace or {}).get("bot_response")
        exec_id = (trace or {}).get("exec_id")

        checks, errors = _evaluate_turn(expect, trace, bot_response)
        if status != 200:
            errors.insert(0, f"status_code={status}")

        results.append(
            {
                "turn_index": i,
                "text_sent": text,
                "status_code": status,
                "exec_id": exec_id,
                "bot_response": bot_response,
                "trace": trace,
                "checks": checks,
                "passed": status == 200 and not errors,
                "errors": errors,
            }
        )

        if i < len(turns) - 1:
            time.sleep(delay_s)

    return results


def send_with_confirmation(
    phone: str,
    text: str,
    expect: dict[str, Any],
    confirmation_text: str = "sí, dale",
    nombre_perfil: str = "",
    delay_s: Optional[float] = None,
    trace_timeout_s: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Envía texto en 1 turno; si el bot responde sin haber llamado a la
    tool esperada (es decir, pide confirmación), envía un 2do turno con
    "sí, dale" para que ejecute la acción.

    Devuelve la lista completa de turnos (1 o 2).
    """
    target_action = expect.get("action_called")
    # Turno 1: permisivo — solo enviamos sin asserts duros.
    turn1 = run_conversation(
        phone=phone,
        turns=[{"text": text, "expect": {}}],
        nombre_perfil=nombre_perfil,
        delay_s=delay_s,
        trace_timeout_s=trace_timeout_s,
    )[0]
    trace1 = turn1.get("trace") or {}
    accion1 = trace1.get("accion")

    # ¿Ya ejecutó la tool target? Listo.
    if target_action and accion1 == target_action:
        # Re-evaluar turno 1 con el expect completo
        checks, errors = _evaluate_turn(
            expect, trace1, turn1.get("bot_response")
        )
        turn1["checks"] = checks
        turn1["errors"] = errors
        turn1["passed"] = turn1["status_code"] == 200 and not errors
        return [turn1]

    # Turno 2: confirmar
    turn2 = run_conversation(
        phone=phone,
        turns=[{"text": confirmation_text, "expect": expect}],
        nombre_perfil=nombre_perfil,
        delay_s=delay_s,
        trace_timeout_s=trace_timeout_s,
    )[0]
    return [turn1, turn2]
