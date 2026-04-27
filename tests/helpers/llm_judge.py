"""Juez LLM para Sprint 2 — Capa 2.

Evalúa si una respuesta del bot cumple criterios en lenguaje natural.
Solo se invoca en los ~15 casos críticos del plan donde la heurística
``response_contains`` no alcanza (e.g. "el bot responde con tono
chileno y ofrece alternativa").

Usa OpenAI directo (no n8n) y cachea resultados via :mod:`llm_cache`
para no pagar dos veces el mismo veredicto durante una corrida o
re-corridas con misma input.

Costo aproximado por llamada: ~$0.0002 (gpt-4o-mini, 200-300 tokens).

Uso::

    from helpers.llm_judge import judge

    veredicto = judge(
        criteria="responde en español chileno, ofrece reagendar",
        actual_response=resp_text,
    )
    assert veredicto["pass"], veredicto["razon"]
"""
from __future__ import annotations

import json
import os
from typing import Any

from . import llm_cache

_PROMPT_TEMPLATE = (
    "Sos un evaluador estricto de respuestas de un asistente de WhatsApp "
    "para una peluquería en Chile.\n"
    "Criterios a verificar: {criteria}\n\n"
    'Respuesta del bot a evaluar:\n"""\n{actual}\n"""\n\n'
    'Respondé SOLO un JSON con shape {{"pass": bool, "razon": str}}. '
    "La razón debe ser una sola frase corta en español."
)


def _build_payload(criteria: str, actual_response: str, model: str) -> dict[str, Any]:
    return {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": _PROMPT_TEMPLATE.format(
                    criteria=criteria, actual=actual_response
                ),
            }
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }


def _parse_response(raw: dict[str, Any]) -> dict[str, Any]:
    """Extrae el JSON del mensaje del modelo."""
    try:
        content = raw["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"pass": False, "razon": "respuesta LLM sin contenido"}
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        return {"pass": False, "razon": f"LLM no devolvió JSON: {content[:120]!r}"}
    return {
        "pass": bool(parsed.get("pass", False)),
        "razon": str(parsed.get("razon", "")),
    }


def judge(
    criteria: str,
    actual_response: str,
    model: str = "gpt-4o-mini",
    use_cache: bool = True,
) -> dict[str, Any]:
    """Evalúa la respuesta contra criterios en lenguaje natural.

    Returns:
        ``{"pass": bool, "razon": str, "cached": bool, "model": str}``.

    Raises:
        RuntimeError: si OPENAI_API_KEY no está seteado.
    """
    payload = _build_payload(criteria, actual_response, model)
    cache_key = llm_cache.key(payload)

    if use_cache:
        hit = llm_cache.cached_call(cache_key)
        if hit is not None:
            verdict = _parse_response(hit)
            verdict["cached"] = True
            verdict["model"] = model
            return verdict

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY no configurado — el juez LLM requiere acceso a OpenAI."
        )

    # Import lazy: openai sólo se necesita si se invoca un judge sin cache.
    import requests

    r = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=int(os.environ.get("QA_JUDGE_TIMEOUT_SECONDS", "20")),
    )
    r.raise_for_status()
    raw = r.json()

    if use_cache:
        llm_cache.save(cache_key, raw)

    verdict = _parse_response(raw)
    verdict["cached"] = False
    verdict["model"] = model
    return verdict
