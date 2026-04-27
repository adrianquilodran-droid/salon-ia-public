#!/usr/bin/env python3
"""Helpers Lote 3 — Sheets append idempotente + n8n REST patcher.

Uso desde otros scripts: importar `add_config_rows`, `n8n_get`, `n8n_put`,
`n8n_post`, `n8n_login_session`.
"""
from __future__ import annotations

import json
import os
import sys
from urllib import parse, request

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from onboarding_check import cargar_config, http_json, token_google_sheets  # noqa: E402

CFG_PATH = os.path.join(os.path.dirname(__file__), "salon_config.json")
N8N_BASE = "https://n8n-salon-ia.80-241-209-32.nip.io"
N8N_USER = "adrianquilodran@gmail.com"
N8N_PASS = "gUJ.96U8sZahFw2"


def load_cfg():
    return cargar_config(CFG_PATH)


def sheets_token(cfg):
    g = cfg["google"]
    return token_google_sheets(g["service_account_email"], g["private_key"])


def sid(cfg):
    return cfg["google"]["spreadsheet_id"]


def sheet_get(cfg, range_a1):
    tok = sheets_token(cfg)
    url = f"https://sheets.googleapis.com/v4/spreadsheets/{sid(cfg)}/values/{parse.quote(range_a1)}"
    s, d = http_json(url, headers={"Authorization": f"Bearer {tok}"})
    if s != 200:
        raise RuntimeError(f"sheet_get {range_a1} status={s} data={d}")
    return d.get("values", [])


def sheet_append(cfg, range_a1, rows):
    tok = sheets_token(cfg)
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{sid(cfg)}/values/"
        f"{parse.quote(range_a1)}:append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS"
    )
    body = json.dumps({"values": rows}).encode()
    s, d = http_json(
        url,
        method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
        data=body,
    )
    if s not in (200, 201):
        raise RuntimeError(f"sheet_append status={s} data={d}")
    return d


def add_config_rows(cfg, rows):
    """rows: list[(clave, valor, descripcion)]. Idempotente."""
    existentes = sheet_get(cfg, "CONFIGURACION!A2:A")
    claves = {r[0] for r in existentes if r}
    nuevas = [list(r) for r in rows if r[0] not in claves]
    if not nuevas:
        return 0
    sheet_append(cfg, "CONFIGURACION!A1", nuevas)
    return len(nuevas)


# -------- n8n REST (cookie-based, sigue sesión web) --------

import http.cookiejar  # noqa: E402


def n8n_login_session():
    cj = http.cookiejar.CookieJar()
    opener = request.build_opener(request.HTTPCookieProcessor(cj))
    body = json.dumps({"emailOrLdapLoginId": N8N_USER, "password": N8N_PASS}).encode()
    req = request.Request(
        f"{N8N_BASE}/rest/login",
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        data=body,
    )
    with opener.open(req, timeout=30) as r:
        r.read()
    return opener


def n8n_call(opener, method, path, body=None):
    headers = {"Accept": "application/json"}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = request.Request(f"{N8N_BASE}{path}", method=method, headers=headers, data=data)
    try:
        with opener.open(req, timeout=60) as r:
            txt = r.read().decode("utf-8")
            return r.status, (json.loads(txt) if txt else {})
    except Exception as e:  # noqa: BLE001
        # HTTPError still has .read()
        if hasattr(e, "read"):
            try:
                txt = e.read().decode("utf-8", errors="replace")
                return getattr(e, "code", 500), (json.loads(txt) if txt else {"error": str(e)})
            except Exception:  # noqa: BLE001
                return getattr(e, "code", 500), {"error": str(e)}
        return 0, {"error": str(e)}


def n8n_find_workflow_id(opener, name_substr):
    s, d = n8n_call(opener, "GET", "/rest/workflows?limit=200")
    if s != 200:
        raise RuntimeError(f"list wf failed: {s} {d}")
    items = d.get("data", d) if isinstance(d, dict) else []
    for w in items:
        if name_substr.lower() in w.get("name", "").lower():
            return w["id"], w["name"]
    return None, None


def n8n_get_workflow(opener, wf_id):
    s, d = n8n_call(opener, "GET", f"/rest/workflows/{wf_id}")
    if s != 200:
        raise RuntimeError(f"get wf {wf_id} failed: {s} {d}")
    return d.get("data", d)


def n8n_update_workflow(opener, wf_id, wf_obj):
    """PATCH-like: usa PATCH si existe, fallback a PUT."""
    # n8n moderno usa PATCH /rest/workflows/{id}
    payload = {
        "name": wf_obj["name"],
        "nodes": wf_obj["nodes"],
        "connections": wf_obj["connections"],
        "settings": wf_obj.get("settings", {}),
    }
    s, d = n8n_call(opener, "PATCH", f"/rest/workflows/{wf_id}", payload)
    if s in (200, 201):
        return d
    # fallback PUT
    s2, d2 = n8n_call(opener, "PUT", f"/rest/workflows/{wf_id}", payload)
    if s2 in (200, 201):
        return d2
    raise RuntimeError(f"update wf {wf_id} failed: PATCH {s} / PUT {s2} | {d2}")


def n8n_set_active(opener, wf_id, active=True):
    s, d = n8n_call(opener, "PATCH", f"/rest/workflows/{wf_id}", {"active": bool(active)})
    return s, d


def n8n_create_workflow(opener, wf_obj):
    payload = {
        "name": wf_obj["name"],
        "nodes": wf_obj["nodes"],
        "connections": wf_obj["connections"],
        "settings": wf_obj.get("settings", {}),
        "active": False,
        "pinData": {},
    }
    s, d = n8n_call(opener, "POST", "/rest/workflows", payload)
    if s not in (200, 201):
        raise RuntimeError(f"create wf failed: {s} {d}")
    inner = d.get("data", d)
    return inner
