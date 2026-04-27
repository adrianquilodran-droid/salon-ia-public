#!/usr/bin/env python3
"""Fix 3.1 — Hardcodes historial → CONFIGURACION + WF02 patches."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _lote3_helpers import (  # noqa: E402
    add_config_rows,
    load_cfg,
    n8n_find_workflow_id,
    n8n_get_workflow,
    n8n_login_session,
    n8n_update_workflow,
)

WF02_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF02_router_roles.json")

ROWS = [
    ("HISTORIAL_TTL_MINUTOS", "30",
     "Minutos antes de que el historial conversacional se considere expirado y se reinicie."),
    ("HISTORIAL_MAX_MENSAJES", "40",
     "Tope de mensajes guardados en /tmp/state/hist_*.json (FIFO)."),
    ("HISTORIAL_MENSAJES_AL_LLM", "30",
     "Cantidad de mensajes enviados al LLM en cada turno (los N más recientes)."),
]


# --- helpers de patch sobre el JS dentro del JSON ---

OLD_TTL = "const TTL_MS = 30 * 60 * 1000;"
NEW_TTL = (
    "const cfgTTL = parseInt((j.contexto && j.contexto.config && "
    "j.contexto.config.HISTORIAL_TTL_MINUTOS) || '30', 10);\n"
    "const TTL_MS = cfgTTL * 60 * 1000;"
)

OLD_MAX = "if (prev.mensajes.length > 40) prev.mensajes = prev.mensajes.slice(-40);"
NEW_MAX = (
    "const maxMsgs = parseInt((j.contexto && j.contexto.config && "
    "j.contexto.config.HISTORIAL_MAX_MENSAJES) || '40', 10);\n"
    "if (prev.mensajes.length > maxMsgs) prev.mensajes = prev.mensajes.slice(-maxMsgs);"
)

# El JSON al ser parseado deserializa '\\n' → '\n' (newline real). Trabajamos con
# el JS como string Python con \n reales; al re-serializar con json.dump volverán a '\\n'.

OLD_SLICE = "(historial || []).slice(-30)"
NEW_SLICE = (
    "(historial || []).slice(-(parseInt((cfg.HISTORIAL_MENSAJES_AL_LLM || '30'), 10) || 30))"
)
OLD_SLICE_BARE = "historial.slice(-30)"
NEW_SLICE_BARE = (
    "historial.slice(-(parseInt((cfg.HISTORIAL_MENSAJES_AL_LLM || '30'), 10) || 30))"
)


def patch_node_js(node, old, new, label):
    js = node["parameters"].get("jsCode", "")
    if old not in js:
        print(f"  [skip] '{label}' patrón ya aplicado o ausente en nodo {node.get('name')}")
        return False
    node["parameters"]["jsCode"] = js.replace(old, new, 1)
    print(f"  [ok]   '{label}' aplicado en nodo {node.get('name')}")
    return True


def main():
    cfg = load_cfg()

    # Paso 1: filas a CONFIGURACION
    print("[1/3] Append filas a CONFIGURACION (idempotente)...")
    n_added = add_config_rows(cfg, ROWS)
    print(f"  filas nuevas: {n_added}")

    # Paso 2: patch local
    print("[2/3] Patch local WF02_router_roles.json...")
    with open(WF02_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)

    cambios = 0
    for n in wf["nodes"]:
        nm = n.get("name", "")
        if nm == "Leer historial":
            cambios += int(patch_node_js(n, OLD_TTL, NEW_TTL, "TTL"))
        elif nm == "Guardar historial":
            cambios += int(patch_node_js(n, OLD_MAX, NEW_MAX, "MAX"))
        elif nm.startswith("Agente ") and ("OpenAI" in nm or "stub" in nm):
            # Probar primero con paréntesis, luego bare
            if not patch_node_js(n, OLD_SLICE, NEW_SLICE, f"slice paren {nm}"):
                cambios += int(patch_node_js(n, OLD_SLICE_BARE, NEW_SLICE_BARE, f"slice bare {nm}"))
            else:
                cambios += 1

    print(f"  total cambios: {cambios}")
    with open(WF02_LOCAL, "w", encoding="utf-8") as f:
        json.dump(wf, f, ensure_ascii=False, indent=2)

    # Paso 3: empujar a n8n live
    print("[3/3] Push WF02 a n8n live...")
    op = n8n_login_session()
    wf_id = "0GfR4vCEu0tG7FHx"
    live = n8n_get_workflow(op, wf_id)
    # Reemplazar nodos con los locales (matching por name)
    local_by_name = {n["name"]: n for n in wf["nodes"]}
    for i, n in enumerate(live["nodes"]):
        if n.get("name") in local_by_name:
            live["nodes"][i] = local_by_name[n["name"]]
    n8n_update_workflow(op, wf_id, live)
    print("  WF02 actualizado en n8n.")


if __name__ == "__main__":
    main()
