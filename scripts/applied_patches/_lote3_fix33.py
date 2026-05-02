#!/usr/bin/env python3
"""Fix 3.3 — Crear WF16 limpieza /tmp/state en n8n live."""
from __future__ import annotations
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _lote3_helpers import (  # noqa: E402
    n8n_create_workflow,
    n8n_find_workflow_id,
    n8n_get_workflow,
    n8n_login_session,
    n8n_set_active,
    n8n_update_workflow,
)

WF16_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF16_limpieza_state.json")


def main():
    with open(WF16_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)

    op = n8n_login_session()

    existing_id, existing_name = n8n_find_workflow_id(op, "WF16")
    if existing_id:
        print(f"WF16 ya existe (id={existing_id} name={existing_name}) — actualizando...")
        live = n8n_get_workflow(op, existing_id)
        live["nodes"] = wf["nodes"]
        live["connections"] = wf["connections"]
        n8n_update_workflow(op, existing_id, live)
        wf_id = existing_id
    else:
        created = n8n_create_workflow(op, wf)
        wf_id = created["id"]
        print(f"WF16 creado (id={wf_id})")

    s, d = n8n_set_active(op, wf_id, True)
    print(f"WF16 activate status={s} resp={str(d)[:200]}")


if __name__ == "__main__":
    main()
