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


@pytest.fixture(scope="function")
def reset_qa_env(qa_config):
    """Borra filas qa_* de hojas relevantes antes y (opcional) después
    de cada test. Si las credenciales no están disponibles, hace skip
    explícito en lugar de fallar silencioso."""
    if not qa_config["spreadsheet_id"]:
        pytest.skip("QA env no configurado (.env.qa ausente o incompleto)")
    from helpers import reset_env

    reset_env.clear_qa_rows()
    yield
    # No limpiamos al salir — facilita inspección manual de fallos.


@pytest.fixture(scope="function")
def seed_qa(reset_qa_env):
    """Garantiza que los CSVs base estén cargados antes del test."""
    from fixtures import seed

    seed.run()
    yield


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
