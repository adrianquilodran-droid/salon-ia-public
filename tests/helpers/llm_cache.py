"""Cache de respuestas LLM por hash de input.

Diseñado para Sprint 2+ — en Sprint 1 los tests usan qa_force y no
disparan OpenAI, así que este módulo queda como infraestructura lista.

Uso esperado (Sprint 2):

    h = key({"messages": ..., "model": ..., "tools": ...})
    hit = cached_call(h)
    if hit is None:
        resp = openai.chat.completions.create(...)
        save(h, resp.model_dump())
        hit = resp.model_dump()
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

CACHE_DIR = Path(__file__).resolve().parent.parent / ".llm_cache"


def key(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _path(h: str) -> Path:
    CACHE_DIR.mkdir(exist_ok=True)
    return CACHE_DIR / f"{h}.json"


def cached_call(h: str) -> Optional[dict]:
    p = _path(h)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def save(h: str, response: Any) -> None:
    _path(h).write_text(
        json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8"
    )
