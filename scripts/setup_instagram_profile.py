#!/usr/bin/env python3
"""
setup_instagram_profile.py — Prepara el perfil de Instagram Business del salón.

Status: SCAFFOLD. Requiere que antes hagas OAuth Business Login y guardes
`instagram.access_token` + `instagram.user_id` en scripts/salon_config.json.

Pasos para obtener el token (manual, una sola vez):
  1. Asegurate que la cuenta @peluqueriaestiloycolor sea Business (no Personal).
     Desde la app IG: Configuración → Cuenta → Cambiar a cuenta profesional → Negocio.
  2. Conectarla a una Facebook Page (requerido para API):
     https://business.facebook.com/ → Páginas → Conectar con Instagram.
  3. En developers.facebook.com → tu app "SalonIA Camila" → Productos →
     Agregar "Instagram Basic Display" o mejor "Instagram Graph API".
  4. Generar user access token con permisos:
       - instagram_basic
       - instagram_content_publish
       - pages_read_engagement
       - pages_show_list
  5. Intercambiar por long-lived token (60 días):
     GET /oauth/access_token?grant_type=fb_exchange_token&...
  6. Buscar el IG user_id:
     GET /<PAGE_ID>?fields=instagram_business_account
  7. Guardar access_token + user_id en scripts/salon_config.json.

Una vez configurado, este script:
  - Posteará el logo como imagen de bienvenida (media.publish).
  - Verificará bio actual.

Limitación Meta: el perfil picture de IG NO se puede actualizar vía Graph API.
Solo desde la app IG o business.facebook.com manualmente. El logo SÍ se puede
subir como post, y Carla puede luego "fijarlo" desde la app.

Uso:
    python scripts/setup_instagram_profile.py [--config scripts/salon_config.json]
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib import parse


GRAPH = "https://graph.facebook.com/v21.0"


def get(url: str, token: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")}


def post(url: str, token: str, payload: dict) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return {"_error": e.code, "_body": e.read().decode(errors="replace")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="scripts/salon_config.json")
    ap.add_argument("--image-url", default="",
                    help="URL pública de la imagen a postear (Meta no acepta upload directo, requiere URL)")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    ig = cfg.get("instagram", {})
    token = ig.get("access_token", "")
    user_id = ig.get("user_id", "")
    handle = ig.get("handle", "")

    print(f"[info] handle configurado: @{handle}")
    if not token or not user_id:
        print("[skip] instagram.access_token o instagram.user_id vacíos.")
        print("       Completá el OAuth Business Login primero (ver docstring).")
        return 0

    # 1. Verify account
    r = get(f"{GRAPH}/{user_id}?fields=username,biography,followers_count,media_count", token)
    print("[info] cuenta actual:")
    print(json.dumps(r, indent=2, ensure_ascii=False))

    if "_error" in r:
        print("[error] Access token no válido o falta permiso.")
        return 1

    # 2. Post de bienvenida con logo (opcional — solo si pasaron image-url)
    if args.image_url:
        print(f"[info] creando container de media con {args.image_url}...")
        container = post(
            f"{GRAPH}/{user_id}/media",
            token,
            {
                "image_url": args.image_url,
                "caption": (
                    "Bienvenidas a Estilo y Color ✂️💇‍♀️\n"
                    "Peluquería Unisex en Concepción.\n"
                    "Reservá tu hora al +56 9 9935 1493 — "
                    "te atiende Camila, nuestra asistente virtual 📲"
                ),
            },
        )
        if "_error" in container:
            print(f"[error] container: {container}")
            return 1
        creation_id = container.get("id")
        print(f"[info] container id: {creation_id}")
        pub = post(f"{GRAPH}/{user_id}/media_publish", token, {"creation_id": creation_id})
        print(f"[info] publish result: {pub}")

    print("\n[info] para actualizar la foto de perfil en IG:")
    print("       Graph API NO lo permite. Hacelo manualmente desde la app IG:")
    print(f"       1. Abrí Instagram como @{handle}.")
    print("       2. Perfil → Editar perfil → tocá la foto actual → 'Nueva foto de perfil'.")
    print(f"       3. Seleccioná 'logo estilo y color.jpg' de tu galería.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
