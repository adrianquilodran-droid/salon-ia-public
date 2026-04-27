"""Simulador de mensajes WABA para QA.

DECISIÓN ARQUITECTURAL: postear directo al webhook WF02
(`/webhook/wf02-router`) en vez del WF01 (`/webhook/whatsapp`).

Razón: WF01 → "Extraer mensaje" Code node normaliza el body a un payload
canónico {de, texto, nombre_perfil, ...} y DESCARTA cualquier campo extra
del body original. Eso significa que `qa_force` se perdería entre WF01
y WF02. Postear directo a WF02 con la forma canónica esquiva el problema
y mantiene el bypass funcional sin tocar WF01.

WF01 igual sigue válido para tests de integración futuros (Sprint 3+)
que quieran validar el parseo del payload WABA real.
"""
from __future__ import annotations

import os
import time
from typing import Optional

import requests


def _url() -> str:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    path = os.environ.get("WF02_WEBHOOK_PATH", "/webhook/wf02-router")
    if not base:
        raise RuntimeError("N8N_BASE_URL no configurado en .env.qa")
    return base + path


def _timeout() -> int:
    return int(os.environ.get("QA_TIMEOUT_SECONDS", "30"))


def send_message(
    phone: str,
    text: str = "(qa)",
    qa_force: Optional[dict] = None,
    nombre_perfil: str = "",
    tipo: str = "text",
    extra: Optional[dict] = None,
) -> requests.Response:
    """POST al webhook WF02 con la forma canónica que produce WF01.

    `qa_force={"accion": "registrar_gasto", "args": {...}}` activa el
    bypass dentro del agente correspondiente: saltea OpenAI y enruta
    directo al Switch acción.
    """
    payload = {
        "de": phone,
        "nombre_perfil": nombre_perfil,
        "tipo": tipo,
        "texto": text,
        "imagen_id": "",
        "audio_id": "",
        "phone_number_id": "qa_test",
        "wa_message_id": f"qa_{int(time.time() * 1000)}",
        "timestamp": str(int(time.time())),
    }
    if qa_force is not None:
        payload["qa_force"] = qa_force
    if extra:
        payload.update(extra)

    return requests.post(_url(), json=payload, timeout=_timeout())
