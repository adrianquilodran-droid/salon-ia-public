#!/usr/bin/env python3
"""Fix 3.4 — historial a subcarpeta /tmp/state/historial/ con migración suave."""
from __future__ import annotations
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from _lote3_helpers import (  # noqa: E402
    n8n_get_workflow,
    n8n_login_session,
    n8n_update_workflow,
)

WF02_LOCAL = os.path.join(os.path.dirname(__file__), "..", "workflows", "WF02_router_roles.json")
WF02_ID = "0GfR4vCEu0tG7FHx"


# === Reemplazos ===
# En Leer historial: detectar bloque que arma `archivo` y leer.
LEER_OLD = (
    "const dir = '/tmp/state';\n"
    "try { fs.mkdirSync(dir, { recursive: true }); } catch (e) {}\n"
    "const archivo = path.join(dir, 'hist_' + de + '.json');\n"
    "\n"
    "let mensajes = [];\n"
    "try {\n"
    "  const raw = fs.readFileSync(archivo, 'utf8');\n"
    "  const prev = JSON.parse(raw);\n"
    "  if (prev && prev.actualizado && (ahora - prev.actualizado) < TTL_MS) {\n"
    "    mensajes = prev.mensajes || [];\n"
    "  }\n"
    "} catch (e) {}"
)

LEER_NEW = (
    "const baseDir = '/tmp/state';\n"
    "const dir = '/tmp/state/historial';\n"
    "try { fs.mkdirSync(dir, { recursive: true }); } catch (e) {}\n"
    "try { fs.mkdirSync('/tmp/state/drafts', { recursive: true }); } catch (e) {}\n"
    "const archivo = path.join(dir, 'hist_' + de + '.json');\n"
    "const archivoLegacy = path.join(baseDir, 'hist_' + de + '.json');\n"
    "\n"
    "let mensajes = [];\n"
    "let raw = null;\n"
    "try { raw = fs.readFileSync(archivo, 'utf8'); } catch (e) {}\n"
    "if (!raw) { try { raw = fs.readFileSync(archivoLegacy, 'utf8'); } catch (e) {} }\n"
    "try {\n"
    "  if (raw) {\n"
    "    const prev = JSON.parse(raw);\n"
    "    if (prev && prev.actualizado && (ahora - prev.actualizado) < TTL_MS) {\n"
    "      mensajes = prev.mensajes || [];\n"
    "    }\n"
    "  }\n"
    "} catch (e) {}"
)

# También cambiar el unlink en reset (deberia borrar ambos)
LEER_OLD_UNLINK = (
    "  mensajes = [];\n"
    "  try { fs.unlinkSync(archivo); } catch (e) {}"
)
LEER_NEW_UNLINK = (
    "  mensajes = [];\n"
    "  try { fs.unlinkSync(archivo); } catch (e) {}\n"
    "  try { fs.unlinkSync(archivoLegacy); } catch (e) {}"
)

# Guardar historial: cambiar dir a /tmp/state/historial; tambien lee del legacy
# (para preservar la cadena en sesiones activas en transicion).
GUARD_OLD = (
    "const dir = '/tmp/state';\n"
    "try { fs.mkdirSync(dir, { recursive: true }); } catch (e) {}\n"
    "const archivo = path.join(dir, 'hist_' + de + '.json');\n"
    "\n"
    "let prev = { mensajes: [], actualizado: ahora };\n"
    "try {\n"
    "  const raw = fs.readFileSync(archivo, 'utf8');\n"
    "  const data = JSON.parse(raw);\n"
    "  if (data && Array.isArray(data.mensajes)) prev = data;\n"
    "} catch (e) {}"
)
GUARD_NEW = (
    "const dir = '/tmp/state/historial';\n"
    "try { fs.mkdirSync(dir, { recursive: true }); } catch (e) {}\n"
    "const archivo = path.join(dir, 'hist_' + de + '.json');\n"
    "const archivoLegacy = path.join('/tmp/state', 'hist_' + de + '.json');\n"
    "\n"
    "let prev = { mensajes: [], actualizado: ahora };\n"
    "let rawPrev = null;\n"
    "try { rawPrev = fs.readFileSync(archivo, 'utf8'); } catch (e) {}\n"
    "if (!rawPrev) { try { rawPrev = fs.readFileSync(archivoLegacy, 'utf8'); } catch (e) {} }\n"
    "try {\n"
    "  if (rawPrev) {\n"
    "    const data = JSON.parse(rawPrev);\n"
    "    if (data && Array.isArray(data.mensajes)) prev = data;\n"
    "  }\n"
    "} catch (e) {}"
)


def patch(node, old, new, label):
    js = node["parameters"]["jsCode"]
    if old not in js:
        print(f"  [skip] {label} en {node['name']}: patron no encontrado")
        return False
    node["parameters"]["jsCode"] = js.replace(old, new, 1)
    print(f"  [ok]   {label} en {node['name']}")
    return True


def main():
    with open(WF02_LOCAL, "r", encoding="utf-8") as f:
        wf = json.load(f)

    cambios = 0
    for n in wf["nodes"]:
        if n["name"] == "Leer historial":
            cambios += int(patch(n, LEER_OLD, LEER_NEW, "leer dir+legacy"))
            cambios += int(patch(n, LEER_OLD_UNLINK, LEER_NEW_UNLINK, "leer reset unlink"))
        elif n["name"] == "Guardar historial":
            cambios += int(patch(n, GUARD_OLD, GUARD_NEW, "guardar dir+legacy"))

    print(f"total cambios: {cambios}")

    with open(WF02_LOCAL, "w", encoding="utf-8") as f:
        json.dump(wf, f, ensure_ascii=False, indent=2)

    op = n8n_login_session()
    live = n8n_get_workflow(op, WF02_ID)
    local_by_name = {n["name"]: n for n in wf["nodes"]}
    for i, n in enumerate(live["nodes"]):
        if n["name"] in ("Leer historial", "Guardar historial"):
            live["nodes"][i] = local_by_name[n["name"]]
    n8n_update_workflow(op, WF02_ID, live)
    print("WF02 actualizado en n8n.")


if __name__ == "__main__":
    main()
