"""Fixtures globales pytest para QA SalónOS.

Los tests de Capa 1 NO necesitan LLM real: usan el bypass qa_force que
saltea OpenAI en los 4 agentes del WF02 cuando QA_MODE=true en n8n.

Convenciones:
- Todos los IDs de fixtures empiezan con `qa_` para que reset_env los borre
  sin tocar datos reales.
- Cada test recibe `reset_qa_env` (autouse-able) y opcionalmente `seed_qa`
  para sembrar datos.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent


# === Capacidades del entorno QA (cache module-level) ===

_SINGLE_STYLIST_CACHE: bool | None = None
_QA_EST_CALENDAR_CACHE: bool | None = None


def is_single_stylist_mode() -> bool:
    """True si el seed de ESTILISTAS sólo tiene 1 estilista activa.

    Cuenta filas en ``fixtures/seed_estilistas.csv`` con ``activo`` == 'true'
    (case-insensitive). Cachea por proceso. Tests que requieren ≥2
    estilistas activas con calendar real deben ``skipif`` con esta función.
    """
    global _SINGLE_STYLIST_CACHE
    if _SINGLE_STYLIST_CACHE is not None:
        return _SINGLE_STYLIST_CACHE
    import csv as _csv

    csv_path = ROOT / "fixtures" / "seed_estilistas.csv"
    activas = 0
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as fh:
            for row in _csv.DictReader(fh):
                if (row.get("activo", "") or "").strip().lower() == "true":
                    activas += 1
    _SINGLE_STYLIST_CACHE = activas <= 1
    return _SINGLE_STYLIST_CACHE


def qa_estilista_has_calendar() -> bool:
    """True si la estilista QA secundaria (qa_est_001) tiene calendar_id.

    Permite skipif para los 4 tests de bloqueo/cierre que requieren
    Calendar real en una estilista no-piloto. Ver
    ``docs/issues/setup-calendar-qa.md`` para el setup.
    """
    global _QA_EST_CALENDAR_CACHE
    if _QA_EST_CALENDAR_CACHE is not None:
        return _QA_EST_CALENDAR_CACHE
    import csv as _csv

    csv_path = ROOT / "fixtures" / "seed_estilistas.csv"
    has_cal = False
    if csv_path.exists():
        with open(csv_path, newline="", encoding="utf-8") as fh:
            for row in _csv.DictReader(fh):
                if row.get("id", "") == "qa_est_001":
                    has_cal = bool((row.get("calendar_id", "") or "").strip())
                    break
    _QA_EST_CALENDAR_CACHE = has_cal
    return _QA_EST_CALENDAR_CACHE


def _load_env() -> None:
    """Carga .env.qa si existe; cae a .env.qa.example sólo para nombres
    de variables (no se usan los valores placeholder)."""
    env_qa = ROOT / ".env.qa"
    if env_qa.exists():
        load_dotenv(env_qa, override=False)


_load_env()


@pytest.fixture(scope="session")
def qa_config() -> dict:
    """Centraliza los valores leídos de env. Falla rápido si falta algo
    crítico para el test runner."""
    cfg = {
        "n8n_base_url": os.environ.get("N8N_BASE_URL", ""),
        "wf02_path": os.environ.get("WF02_WEBHOOK_PATH", "/webhook/wf02-router"),
        "spreadsheet_id": os.environ.get("GOOGLE_SPREADSHEET_ID_QA", ""),
        "sa_email": os.environ.get("GOOGLE_SERVICE_ACCOUNT_EMAIL", ""),
        "vps_host": os.environ.get("VPS_HOST", ""),
        "vps_user": os.environ.get("VPS_USER", "root"),
        "vps_pass": os.environ.get("VPS_PASS", ""),
        "duena_phone": os.environ.get("QA_DUENA_PHONE", ""),
        "estilista_phone": os.environ.get("QA_ESTILISTA_PHONE", ""),
        "clienta_phone": os.environ.get("QA_CLIENTA_PHONE", ""),
        "nueva_phone": os.environ.get("QA_NUEVA_PHONE", ""),
        "timeout": int(os.environ.get("QA_TIMEOUT_SECONDS", "30")),
        "qa_mode": os.environ.get("QA_MODE", "false").lower() == "true",
    }
    return cfg


@pytest.fixture(scope="session")
def reset_qa_env(qa_config):
    """Borra filas qa_* de hojas relevantes UNA VEZ por session.

    Por-test reseteo es prohibitivo (Sheets quota 60 reads/min). Tests
    individuales generan filas con descripciones/teléfonos únicos por
    `time.time()`/`uuid` para evitar colisiones.
    """
    if not qa_config["spreadsheet_id"]:
        pytest.skip("QA env no configurado (.env.qa ausente o incompleto)")
    from helpers import reset_env

    reset_env.clear_qa_rows()
    # Limpieza Calendar: borra eventos QA en ventana hoy+1..hoy+45 para
    # evitar colisiones de slot entre runs. Best-effort — si falla por
    # permisos o credenciales, log warning y sigue.
    try:
        n = reset_env.reset_qa_calendar()
        if n:
            print(f"[reset_qa_env] Calendar: {n} eventos QA borrados")
    except Exception as e:  # noqa: BLE001
        print(f"[reset_qa_env] reset_qa_calendar warning: {e}")
    yield
    # No limpiamos al salir — facilita inspección manual de fallos.


@pytest.fixture(scope="session")
def seed_qa(reset_qa_env):
    """Carga los CSVs base UNA VEZ por session (evita 429 en Sheets)."""
    from fixtures import seed

    seed.run()
    yield


# === Sprint 2 — cost tracking ===
#
# Hookea llamadas OpenAI para reportar costo estimado al final de la
# session. Estrategia: monkeypatch ``requests.post`` cuando target =
# api.openai.com, contar tokens del response (usage.prompt_tokens /
# completion_tokens) y agregar al stats.
#
# Solo se activa para tests marcados con `llm`. Pricing de referencia
# (USD por 1M tokens, abril 2026):
#
#     gpt-4.1:        input  $2.50  / output $10.00
#     gpt-4.1-mini:   input  $0.40  / output $1.60
#     gpt-4o-mini:    input  $0.15  / output $0.60   (judge)
#
# Los precios viven en env QA_PRICING_<MODEL> (regla #1: cero hardcode);
# los defaults son fallback razonable.

_LLM_STATS = {
    "calls": 0,
    "cached": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "cost_usd": 0.0,
    "by_model": {},
}


def _price_for_model(model: str) -> tuple[float, float]:
    defaults = {
        "gpt-4.1": (2.50, 10.00),
        "gpt-4.1-mini": (0.40, 1.60),
        "gpt-4o-mini": (0.15, 0.60),
        "gpt-4o": (5.00, 20.00),
    }
    key = "QA_PRICING_" + model.upper().replace("-", "_").replace(".", "_")
    ov = os.environ.get(key)
    if ov:
        try:
            a, b = ov.split(",")
            return float(a), float(b)
        except ValueError:
            pass
    return defaults.get(model, (0.0, 0.0))


def _record_llm_call(model: str, usage: dict, cached: bool) -> None:
    _LLM_STATS["calls"] += 1
    if cached:
        _LLM_STATS["cached"] += 1
        return
    in_t = int(usage.get("prompt_tokens", 0) or 0)
    out_t = int(usage.get("completion_tokens", 0) or 0)
    _LLM_STATS["input_tokens"] += in_t
    _LLM_STATS["output_tokens"] += out_t
    pin, pout = _price_for_model(model)
    cost = (in_t * pin + out_t * pout) / 1_000_000
    _LLM_STATS["cost_usd"] += cost
    by = _LLM_STATS["by_model"].setdefault(
        model, {"calls": 0, "input": 0, "output": 0, "cost": 0.0}
    )
    by["calls"] += 1
    by["input"] += in_t
    by["output"] += out_t
    by["cost"] += cost


@pytest.fixture(autouse=True)
def _llm_cost_hook(request, monkeypatch):
    """Monkeypatch transparente para contar llamadas OpenAI en tests `llm`.

    No-op fuera de tests con marker ``llm`` para no impactar Capa 1.
    """
    if "llm" not in request.keywords:
        yield
        return

    import requests as _req

    original_post = _req.post

    def wrapped_post(url, *args, **kwargs):
        resp = original_post(url, *args, **kwargs)
        try:
            if "api.openai.com" in str(url):
                data = resp.json()
                usage = data.get("usage") or {}
                model = (
                    data.get("model")
                    or (kwargs.get("json") or {}).get("model", "")
                    or ""
                )
                _record_llm_call(model, usage, cached=False)
        except Exception:  # noqa: BLE001
            pass
        return resp

    monkeypatch.setattr(_req, "post", wrapped_post)
    yield


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Imprime stats de costo LLM al final de la session."""
    if _LLM_STATS["calls"] == 0:
        return
    tr = terminalreporter
    tr.write_sep("=", "QA — Cost tracking LLM")
    tr.write_line(
        f"Total OpenAI calls: {_LLM_STATS['calls']}  |  "
        f"Cached: {_LLM_STATS['cached']}  |  "
        f"Cost estimado: ${_LLM_STATS['cost_usd']:.4f}"
    )
    tr.write_line(
        f"Tokens: input={_LLM_STATS['input_tokens']:,}  "
        f"output={_LLM_STATS['output_tokens']:,}"
    )
    for model, st in sorted(_LLM_STATS["by_model"].items()):
        tr.write_line(
            f"  {model}: {st['calls']} calls, "
            f"in={st['input']:,} out={st['output']:,} → ${st['cost']:.4f}"
        )


@pytest.fixture(scope="session")
def waba():
    """Helper para POST al webhook WF02."""
    from helpers import waba_simulator

    return waba_simulator


@pytest.fixture(scope="session")
def sheets():
    """Helper para inspeccionar Sheets."""
    from helpers import sheets_inspector

    return sheets_inspector


@pytest.fixture(scope="session")
def state():
    """Helper para inspeccionar /tmp/state vía SSH."""
    from helpers import state_inspector

    return state_inspector


# === Sprint 2 — fixtures Capa 2 ===

@pytest.fixture(scope="function")
def seed_qa_duena(seed_qa, qa_config):
    """Garantiza que el teléfono de la dueña esté reconocido por WF02.

    En el piloto la dueña real (Elizabeth) ya está en CONFIGURACION;
    para QA usamos QA_DUENA_PHONE que el WF02 lee como rol DUENA. No
    requiere seed extra — depende de que la env var esté configurada
    en el container n8n (DUENAS=...).
    """
    if not qa_config["duena_phone"]:
        pytest.skip("QA_DUENA_PHONE no configurado")
    yield qa_config["duena_phone"]


@pytest.fixture(scope="function")
def seed_qa_estilista(seed_qa, qa_config):
    """Devuelve el teléfono de estilista QA. Asume que está registrada
    en hoja ESTILISTAS (via seed CSV) y reconocida por WF02 como rol
    ESTILISTA."""
    if not qa_config["estilista_phone"]:
        pytest.skip("QA_ESTILISTA_PHONE no configurado")
    yield qa_config["estilista_phone"]


@pytest.fixture(scope="function")
def seed_qa_clienta(seed_qa, qa_config):
    """Clienta registrada en CLIENTAS (seed CSV)."""
    if not qa_config["clienta_phone"]:
        pytest.skip("QA_CLIENTA_PHONE no configurado")
    yield qa_config["clienta_phone"]


@pytest.fixture(scope="function")
def seed_qa_nueva(reset_qa_env, qa_config, state):
    """Teléfono NO registrado: garantiza que el state/historial esté
    vacío para empezar limpio el flujo de bienvenida."""
    if not qa_config["nueva_phone"]:
        pytest.skip("QA_NUEVA_PHONE no configurado")
    try:
        state.clear_state(qa_config["nueva_phone"])
    except Exception:  # noqa: BLE001
        pass
    yield qa_config["nueva_phone"]
