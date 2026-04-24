#!/usr/bin/env python3
"""
crear_templates_waba.py — Registra las 4 plantillas WABA del piloto.

Uso:
    python crear_templates_waba.py [--config scripts/salon_config.json]

Crea (o reporta si ya existen):
  - recordatorio_cita_24h (UTILITY, es, 5 vars) — consumido por WF04
  - recordatorio_cita_2h  (UTILITY, es, 5 vars) — consumido por WF04
  - vuelve_pronto         (MARKETING, es, 3 vars) — consumido por WF11
  - reprogramacion_cita   (UTILITY, es, 5 vars) — para avisos fuera de
    ventana 24h cuando una estilista cancela su tarde y hay citas afectadas.

Nota: Meta tarda 24-48h en aprobar. Este script solo ENVÍA la solicitud.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib import request, parse, error

GRAPH = "https://graph.facebook.com/v21.0"

TEMPLATES = [
    {
        "name": "recordatorio_cita_24h",
        "category": "UTILITY",
        "language": "es",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "Hola {{1}} 👋 Te recordamos tu hora para {{2}} "
                    "mañana {{3}} a las {{4}} en {{5}}. "
                    "Si no podés venir, avisanos con tiempo respondiendo este mensaje. ¡Te esperamos!"
                ),
                "example": {
                    "body_text": [[
                        "María", "corte y color", "viernes 24 de abril", "15:30", "Estilo y Color"
                    ]]
                },
            }
        ],
    },
    {
        "name": "recordatorio_cita_2h",
        "category": "UTILITY",
        "language": "es",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "Hola {{1}}, te esperamos en {{5}} en 2 horas ⏰ "
                    "Tu hora de {{2}} es hoy {{3}} a las {{4}}. "
                    "¡Nos vemos!"
                ),
                "example": {
                    "body_text": [[
                        "María", "corte y color", "hoy", "15:30", "Estilo y Color"
                    ]]
                },
            }
        ],
    },
    {
        "name": "vuelve_pronto",
        "category": "MARKETING",
        "language": "es",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "Hola {{1}} 💇‍♀️ Ya pasaron {{3}} desde tu última visita a {{2}}. "
                    "Te queremos de vuelta 💖 Respondé este mensaje para agendar tu próxima hora."
                ),
                "example": {
                    "body_text": [[
                        "María", "Estilo y Color", "4 semanas"
                    ]]
                },
            }
        ],
    },
    {
        "name": "reprogramacion_cita",
        "category": "UTILITY",
        "language": "es",
        "components": [
            {
                "type": "BODY",
                "text": (
                    "Hola {{1}}, te escribo de {{2}}. Tu cita de {{3}} del {{4}} con {{5}} "
                    "tiene que reagendarse por un imprevisto. Por favor, respondé este mensaje "
                    "con un horario que te acomode y buscamos un nuevo día. ¡Gracias por la paciencia!"
                ),
                "example": {
                    "body_text": [[
                        "María", "Estilo y Color", "Corte mujer", "viernes 25 de abril a las 15:00", "Valentina"
                    ]]
                },
            }
        ],
    },
]


def post(url: str, token: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except Exception:
            return {"error": {"message": body, "status": e.code}}


def get(url: str, token: str) -> dict:
    req = request.Request(
        url,
        headers={"Authorization": f"Bearer {token}"},
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except Exception:
            return {"error": {"message": body, "status": e.code}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="scripts/salon_config.json")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.exists():
        print(f"[ERROR] No existe {cfg_path}")
        return 1

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    waba_id = cfg["waba"]["business_account_id"]
    token = cfg["waba"]["access_token"]

    print(f"[INFO] WABA {waba_id}")
    print(f"[INFO] Listando templates existentes...")
    existing = get(f"{GRAPH}/{waba_id}/message_templates?limit=200", token)
    existing_names = set()
    if "data" in existing:
        for t in existing["data"]:
            existing_names.add((t["name"], t.get("language", "")))
        print(f"[INFO] {len(existing['data'])} templates ya registrados.")
    else:
        print(f"[WARN] No pude listar templates: {existing}")

    print()
    for tpl in TEMPLATES:
        key = (tpl["name"], tpl["language"])
        if key in existing_names:
            print(f"[SKIP] {tpl['name']} ({tpl['language']}) ya existe.")
            continue
        print(f"[POST] Creando {tpl['name']} ({tpl['category']}/{tpl['language']})...")
        resp = post(f"{GRAPH}/{waba_id}/message_templates", token, tpl)
        if "id" in resp:
            print(f"       OK id={resp['id']} status={resp.get('status', '?')}")
        else:
            print(f"       FAIL {resp}")

    print()
    print("[INFO] Listo. Meta revisará las plantillas en 24-48h.")
    print("       Ver estado: https://business.facebook.com/wa/manage/message-templates/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
