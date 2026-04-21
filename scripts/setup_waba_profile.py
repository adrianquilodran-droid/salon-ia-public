#!/usr/bin/env python3
"""
setup_waba_profile.py — Configura el perfil de WhatsApp Business del salón.

Sube el logo como foto de perfil, setea descripción, dirección, categoría,
y sitio web. Todo lo que ve la clienta cuando guarda el número del salón.

Uso:
    python scripts/setup_waba_profile.py [--config scripts/salon_config.json] [--logo <ruta>]

Endpoint: POST /{phone_number_id}/whatsapp_business_profile
Referencia: https://developers.facebook.com/docs/whatsapp/cloud-api/reference/business-profiles
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib import parse


GRAPH = "https://graph.facebook.com/v21.0"


def upload_resumable(app_id: str, app_access_token: str, user_token: str, path: Path) -> str:
    """Resumable Upload API para profile_picture_handle.
    Devuelve handle tipo 'h:abc...' que se usa en whatsapp_business_profile.

    Flujo (docs: https://developers.facebook.com/docs/graph-api/guides/upload):
      1. POST /{app_id}/uploads?file_name=X&file_length=N&file_type=Y con app token -> session_id
      2. POST /{session_id} con user token + file offset header + body -> {h: handle}
    """
    mime, _ = mimetypes.guess_type(path.name)
    mime = mime or "image/jpeg"
    size = path.stat().st_size

    # Step 1: create upload session (app access token)
    q = parse.urlencode({
        "file_name": path.name,
        "file_length": str(size),
        "file_type": mime,
        "access_token": app_access_token,
    })
    url = f"{GRAPH}/{app_id}/uploads?{q}"
    req = urllib.request.Request(url, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode())
    session_id = result.get("id")
    if not session_id:
        raise RuntimeError(f"create session fail: {result}")

    # Step 2: upload bytes (user token)
    with path.open("rb") as f:
        data_bytes = f.read()
    url = f"{GRAPH}/{session_id}"
    req = urllib.request.Request(
        url,
        data=data_bytes,
        method="POST",
        headers={
            "Authorization": f"OAuth {user_token}",
            "file_offset": "0",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode())
    handle = result.get("h")
    if not handle:
        raise RuntimeError(f"upload file fail: {result}")
    return handle


def set_profile(phone_number_id: str, token: str, profile: dict) -> dict:
    url = f"{GRAPH}/{phone_number_id}/whatsapp_business_profile"
    profile_full = {"messaging_product": "whatsapp", **profile}
    req = urllib.request.Request(
        url,
        data=json.dumps(profile_full).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        return {"_error": e.code, "_body": body}


def get_profile(phone_number_id: str, token: str) -> dict:
    url = f"{GRAPH}/{phone_number_id}/whatsapp_business_profile?fields=about,address,description,email,profile_picture_url,websites,vertical"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="scripts/salon_config.json")
    ap.add_argument("--logo", default="logo estilo y color.jpg",
                    help="Ruta al logo (default: logo estilo y color.jpg en raíz)")
    ap.add_argument("--skip-photo", action="store_true", help="No subir foto, solo update texto")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    waba = cfg["waba"]
    pnid = waba["phone_number_id"]
    token = waba["access_token"]

    print(f"[info] WABA phone_number_id: {pnid}")
    print("[info] perfil actual:")
    current = get_profile(pnid, token)
    print(json.dumps(current, indent=2, ensure_ascii=False))

    profile = {
        "about": "Salón Estilo y Color · Peluquería Unisex · Concepción. Reservá tu hora escribiendo por acá 💇‍♀️",
        "description": (
            "Peluquería Unisex en Concepción. "
            "Cortes, tinturas, mechas, manicure, pedicure y más. "
            "Atendemos con Camila, nuestra asistente virtual — escribí para agendar hora."
        ),
        "address": "Av. O'Higgins 1234, local 5, Concepción",
        "vertical": "BEAUTY",  # opciones: BEAUTY, OTHER, etc.
        "websites": ["https://www.instagram.com/peluqueriaestiloycolor/"],
    }

    if not args.skip_photo:
        logo_path = Path(args.logo)
        if not logo_path.is_absolute():
            logo_path = Path(cfg_path.parent.parent / args.logo)
        if not logo_path.exists():
            print(f"[error] logo no encontrado: {logo_path}")
            return 1
        print(f"[info] subiendo logo {logo_path.name} ({logo_path.stat().st_size} bytes) via Resumable Upload...")
        app_token = f"{waba['app_id']}|{waba['app_secret']}"
        handle = upload_resumable(waba['app_id'], app_token, token, logo_path)
        print(f"[info] handle: {handle[:60]}...")
        profile["profile_picture_handle"] = handle

    print("\n[info] actualizando perfil con:")
    for k, v in profile.items():
        print(f"  {k}: {str(v)[:80]}")

    # Try vertical=BEAUTY si OTHER no es el actual
    result = set_profile(pnid, token, profile)
    print("\n[result] update:", json.dumps(result, indent=2, ensure_ascii=False)[:400])

    # Profile después
    print("\n[info] perfil después:")
    after = get_profile(pnid, token)
    print(json.dumps(after, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
