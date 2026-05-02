#!/usr/bin/env python3
"""Fix 3.2 — Instrumentar contadores WA in/out en /tmp/state/metricas_<fecha>.json.

Alcance reducido (vs el plan original):
- WA in: dentro de WF01 "Extraer mensaje" (incrementa wa_in cuando hay msg real).
- WA out: dentro de WF02 "Guardar historial" (incrementa wa_out — siempre corre
  antes del Enviar WA terminal). El Enviar WA tiene neverError=true asi que la
  metrica cuenta "outbound attempted" — aceptable para tablero diario.
- WF15: lee /tmp/state/metricas_<HOY>.json y reemplaza los '0' de las cols
  mensajes_wa_entrantes (col 3) y mensajes_wa_salientes (col 4) con los
  contadores reales. tokens_openai sigue en 0 con TODO en agentes.
"""
from __future__ import annotations
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _lote3_helpers import (  # noqa: E402
    n8n_find_workflow_id,
    n8n_get_workflow,
    n8n_login_session,
    n8n_update_workflow,
)

WF01_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF01_entrypoint_waba.json")
WF02_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF02_router_roles.json")
WF15_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF15_metricas_diarias.json")

WF02_ID = "0GfR4vCEu0tG7FHx"


# Snippet helper (idempotente — se inyecta una sola vez por nodo).
METRICAS_HELPER_JS = """
// === Métricas WA contador (Lote 3 fix 3.2) ===
function _bumpMetrica(tipo) {
  try {
    const _fs = require('fs');
    const _path = require('path');
    const _dir = '/tmp/state';
    try { _fs.mkdirSync(_dir, { recursive: true }); } catch (e) {}
    const _hoy = new Date(new Date().toLocaleString('en-US', { timeZone: 'America/Santiago' }))
      .toISOString().slice(0, 10);
    const _file = _path.join(_dir, 'metricas_' + _hoy + '.json');
    let _data = { wa_in: 0, wa_out: 0, tokens: 0 };
    try { _data = JSON.parse(_fs.readFileSync(_file, 'utf8')); } catch (e) {}
    _data[tipo] = (_data[tipo] || 0) + 1;
    _fs.writeFileSync(_file, JSON.stringify(_data));
  } catch (e) {}
}
// === fin helper ===
""".strip()


# --- WF01 Extraer mensaje: agregar bump al final, antes del return ---
WF01_OLD_RETURN = "return [{\n  json: {\n    de,\n    nombre_perfil,"
WF01_NEW_PRE = METRICAS_HELPER_JS + "\n_bumpMetrica('wa_in');\n\n" + WF01_OLD_RETURN

# --- WF02 Guardar historial: agregar bump antes del return ---
WF02_OLD_GUARD_RETURN = "try { fs.writeFileSync(archivo, JSON.stringify(prev)); } catch (e) {}\n\nreturn [{ json: j }];"
WF02_NEW_GUARD = (
    "try { fs.writeFileSync(archivo, JSON.stringify(prev)); } catch (e) {}\n\n"
    + METRICAS_HELPER_JS + "\n_bumpMetrica('wa_out');\n\n"
    + "return [{ json: j }];"
)


def patch_node_js(node, old, new, label):
    js = node["parameters"]["jsCode"]
    if "_bumpMetrica" in js:
        print(f"  [skip] {label} ya instrumentado")
        return False
    if old not in js:
        print(f"  [warn] {label}: patron no encontrado, no se aplica")
        return False
    node["parameters"]["jsCode"] = js.replace(old, new, 1)
    print(f"  [ok]   {label}")
    return True


def patch_wf01():
    print("[WF01] instrumentar wa_in en Extraer mensaje...")
    with open(WF01_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)
    cambios = 0
    for n in wf["nodes"]:
        if n["name"] == "Extraer mensaje":
            cambios += int(patch_node_js(n, WF01_OLD_RETURN, WF01_NEW_PRE, "WF01 Extraer"))
    with open(WF01_LOCAL, "w", encoding="utf-8") as f:
        json.dump(wf, f, ensure_ascii=False, indent=2)
    return cambios, wf


def patch_wf02_guard():
    print("[WF02] instrumentar wa_out en Guardar historial...")
    with open(WF02_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)
    cambios = 0
    for n in wf["nodes"]:
        if n["name"] == "Guardar historial":
            cambios += int(patch_node_js(n, WF02_OLD_GUARD_RETURN, WF02_NEW_GUARD, "WF02 Guardar"))
        elif n["name"].startswith("Agente ") and "OpenAI" in n["name"]:
            js = n["parameters"]["jsCode"]
            if "TODO instrumentar tokens_openai" not in js:
                # Agregar comentario al inicio (despues de la primera linea // ...)
                lines = js.split("\n", 1)
                if len(lines) == 2:
                    n["parameters"]["jsCode"] = (
                        lines[0] + "\n// TODO instrumentar tokens_openai (fix 3.2 Lote 3 alcance reducido).\n" + lines[1]
                    )
                    print(f"  [ok]   TODO tokens en {n['name']}")
                    cambios += 1
            else:
                print(f"  [skip] TODO tokens ya en {n['name']}")
    with open(WF02_LOCAL, "w", encoding="utf-8") as f:
        json.dump(wf, f, ensure_ascii=False, indent=2)
    return cambios, wf


def patch_wf15():
    print("[WF15] leer /tmp/state/metricas_<hoy>.json y rellenar cols 2-3...")
    with open(WF15_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)
    cambios = 0
    for n in wf["nodes"]:
        if n["name"] == "Calcular y escribir métricas":
            js = n["parameters"]["jsCode"]
            if "_bumpMetrica" in js or "metricas_" + "${hoyISO}" in js:
                print("  [skip] ya instrumentado")
                continue
            # Inyectar lectura del archivo justo antes del array `fila`.
            anchor = "// Schema METRICAS_USO:"
            if anchor not in js:
                print("  [warn] anchor no encontrado")
                continue
            inject = (
                "// === Lote 3 fix 3.2: leer contadores diarios ===\n"
                "const _fs = require('fs');\n"
                "const _metricasFile = '/tmp/state/metricas_' + hoyISO + '.json';\n"
                "let _waCnt = { wa_in: 0, wa_out: 0, tokens: 0 };\n"
                "try { _waCnt = JSON.parse(_fs.readFileSync(_metricasFile, 'utf8')); } catch (e) {}\n"
                "// Best-effort: si no se pudo leer, queda en 0.\n\n"
            )
            js = js.replace(anchor, inject + anchor)
            # Reemplazar el array fila — los '0' de las posiciones [1], [2], [3]
            # corresponden a ejecuciones_n8n, mensajes_wa_entrantes, mensajes_wa_salientes.
            old_fila = (
                "const fila = [\n"
                "  hoyISO, '0', '0', '0',\n"
                "  String(reservas_creadas), String(reservas_canceladas), String(citas_completadas),\n"
                "  String(ingresos_dia), String(gastos_dia),\n"
                "  '0', '0', '0', '0',\n"
                "];"
            )
            new_fila = (
                "const fila = [\n"
                "  hoyISO,\n"
                "  '0', // ejecuciones_n8n — TODO instrumentar\n"
                "  String(_waCnt.wa_in || 0),\n"
                "  String(_waCnt.wa_out || 0),\n"
                "  String(reservas_creadas), String(reservas_canceladas), String(citas_completadas),\n"
                "  String(ingresos_dia), String(gastos_dia),\n"
                "  String(_waCnt.tokens || 0), // tokens_openai — instrumentado parcial (TODO en agentes)\n"
                "  '0', '0', '0',\n"
                "];"
            )
            if old_fila not in js:
                print("  [warn] array fila no coincide — abort")
                continue
            js = js.replace(old_fila, new_fila)
            n["parameters"]["jsCode"] = js
            print("  [ok]   WF15 instrumentado")
            cambios += 1
    with open(WF15_LOCAL, "w", encoding="utf-8") as f:
        json.dump(wf, f, ensure_ascii=False, indent=2)
    return cambios, wf


def push_to_n8n(wf01_local, wf02_local, wf15_local):
    op = n8n_login_session()
    # WF01
    wf01_id, _ = n8n_find_workflow_id(op, "WF01")
    if wf01_id:
        live = n8n_get_workflow(op, wf01_id)
        local_by_name = {n["name"]: n for n in wf01_local["nodes"]}
        for i, n in enumerate(live["nodes"]):
            if n["name"] in local_by_name:
                live["nodes"][i] = local_by_name[n["name"]]
        n8n_update_workflow(op, wf01_id, live)
        print(f"WF01 actualizado (id={wf01_id})")
    else:
        print("WF01 no encontrado en n8n live — skip push")
    # WF02
    live = n8n_get_workflow(op, WF02_ID)
    local_by_name = {n["name"]: n for n in wf02_local["nodes"]}
    for i, n in enumerate(live["nodes"]):
        if n["name"] in local_by_name:
            live["nodes"][i] = local_by_name[n["name"]]
    n8n_update_workflow(op, WF02_ID, live)
    print("WF02 actualizado")
    # WF15
    wf15_id, _ = n8n_find_workflow_id(op, "WF15")
    if wf15_id:
        live = n8n_get_workflow(op, wf15_id)
        local_by_name = {n["name"]: n for n in wf15_local["nodes"]}
        for i, n in enumerate(live["nodes"]):
            if n["name"] in local_by_name:
                live["nodes"][i] = local_by_name[n["name"]]
        n8n_update_workflow(op, wf15_id, live)
        print(f"WF15 actualizado (id={wf15_id})")


def main():
    _, wf01 = patch_wf01()
    _, wf02 = patch_wf02_guard()
    _, wf15 = patch_wf15()
    push_to_n8n(wf01, wf02, wf15)


if __name__ == "__main__":
    main()
