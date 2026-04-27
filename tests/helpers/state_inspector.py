"""Inspector de archivos /tmp/state/ del container n8n via SSH."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Optional

import paramiko


def _ssh() -> paramiko.SSHClient:
    host = os.environ["VPS_HOST"]
    user = os.environ.get("VPS_USER", "root")
    pwd = os.environ.get("VPS_PASS")
    if not pwd:
        raise RuntimeError(
            "VPS_PASS no seteada. Ejemplo PowerShell: "
            "$env:VPS_PASS = 'Root4VpsEu2026!'"
        )
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username=user, password=pwd, timeout=15)
    return c


def _docker_exec(cmd: str) -> str:
    c = _ssh()
    full = (
        r"""docker exec $(docker ps -qf name=salon-ia_n8n) sh -c """
        + _shell_quote(cmd)
    )
    _, stdout, stderr = c.exec_command(full)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    c.close()
    if err and not out:
        # A veces "cat: file not found" — devolvemos vacío.
        return ""
    return out


def _shell_quote(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


def _norm_phone(phone: str) -> str:
    return re.sub(r"\D", "", phone)


def read_hist(phone: str) -> dict[str, Any]:
    """Lee el archivo /tmp/state/historial/hist_<telefono>.json."""
    p = _norm_phone(phone)
    raw = _docker_exec(f"cat /tmp/state/historial/hist_{p}.json 2>/dev/null")
    if not raw:
        # legacy path
        raw = _docker_exec(f"cat /tmp/state/hist_{p}.json 2>/dev/null")
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw}


def read_metricas_hoy() -> dict[str, Any]:
    raw = _docker_exec(
        "ls /tmp/state/metricas_*.json 2>/dev/null | sort | tail -1 | xargs -r cat"
    )
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw}


def read_qa_trace(wa_message_id: str) -> dict[str, Any]:
    """Lee /tmp/state/qa_trace/<wa_message_id>.json.

    Sprint 2: el WF02 (a futuro) escribirá un trace con la accion
    elegida por el LLM, los args, exec_id y la respuesta saliente
    del bot. El runner conversacional lo poll-ea para validar.

    Mientras la instrumentación no exista en el WF02, esta función
    devuelve {} y los tests reportan los checks como NO verificables.
    """
    safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", wa_message_id)
    raw = _docker_exec(f"cat /tmp/state/qa_trace/{safe}.json 2>/dev/null")
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw}


def get_last_outbound_text(phone: str) -> Optional[str]:
    """Devuelve el último mensaje saliente al teléfono dado.

    Lee /tmp/state/qa_outbound/<telefono>.log (escrito por un Code node
    QA-only que intercepta el envío WABA). Sprint 2: pendiente que el
    WF02 / WF15 instrumente este log. Mientras tanto retorna None y
    los tests deben tolerarlo o usar trace.bot_response del runner.
    """
    p = _norm_phone(phone)
    raw = _docker_exec(
        f"tail -n 1 /tmp/state/qa_outbound/{p}.log 2>/dev/null"
    )
    raw = raw.strip()
    return raw or None


def clear_state(phone: Optional[str] = None) -> None:
    if phone:
        p = _norm_phone(phone)
        _docker_exec(
            f"rm -f /tmp/state/historial/hist_{p}.json /tmp/state/hist_{p}.json"
        )
    else:
        _docker_exec("rm -f /tmp/state/historial/hist_*.json /tmp/state/hist_*.json")
