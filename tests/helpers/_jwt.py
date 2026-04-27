"""JWT helper compartido — Service Account de Google.

La GOOGLE_PRIVATE_KEY no se commitea ni se guarda en .env.qa: se obtiene
del container n8n productivo vía SSH/docker exec. El cache es por proceso
(no se persiste en disco) para minimizar exposición.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.parse
from typing import Optional

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

_PK_CACHE: Optional[str] = None
_TOK_CACHE: dict = {"value": None, "exp": 0}


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _fetch_private_key_from_vps() -> str:
    """Lee GOOGLE_PRIVATE_KEY del container n8n vía paramiko + docker exec.
    Patrón espejado de C:/tmp/share_calendar.py."""
    import paramiko

    host = os.environ["VPS_HOST"]
    user = os.environ.get("VPS_USER", "root")
    pwd = os.environ.get("VPS_PASS")
    if not pwd:
        raise RuntimeError(
            "VPS_PASS no seteada en el shell. Ejemplo PowerShell: "
            "$env:VPS_PASS = 'Root4VpsEu2026!'"
        )
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username=user, password=pwd, timeout=15)
    cmd = (
        r"""docker exec $(docker ps -qf name=salon-ia_n8n) """
        r"""sh -c 'printf %s "$GOOGLE_PRIVATE_KEY"'"""
    )
    _, stdout, _ = c.exec_command(cmd)
    raw = stdout.read().decode()
    c.close()
    return raw.replace("\\n", "\n").strip()


def get_private_key() -> str:
    global _PK_CACHE
    if _PK_CACHE is not None:
        return _PK_CACHE
    pk = os.environ.get("GOOGLE_PRIVATE_KEY", "").replace("\\n", "\n").strip()
    if not pk:
        pk = _fetch_private_key_from_vps()
    _PK_CACHE = pk
    return pk


def get_access_token(scope: str = "https://www.googleapis.com/auth/spreadsheets") -> str:
    cache_key = scope
    if _TOK_CACHE.get("scope") == cache_key and _TOK_CACHE["exp"] > time.time() + 60:
        return _TOK_CACHE["value"]

    pk_pem = get_private_key()
    key = serialization.load_pem_private_key(pk_pem.encode(), password=None)
    now = int(time.time())
    hdr = _b64u(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claim = _b64u(
        json.dumps(
            {
                "iss": os.environ["GOOGLE_SERVICE_ACCOUNT_EMAIL"],
                "scope": scope,
                "aud": "https://oauth2.googleapis.com/token",
                "iat": now,
                "exp": now + 3600,
            }
        ).encode()
    )
    sig = key.sign(f"{hdr}.{claim}".encode(), padding.PKCS1v15(), hashes.SHA256())
    jwt = f"{hdr}.{claim}.{_b64u(sig)}"
    data = urllib.parse.urlencode(
        {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": jwt,
        }
    )
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    r.raise_for_status()
    tok = r.json()["access_token"]
    _TOK_CACHE.update({"value": tok, "exp": now + 3500, "scope": cache_key})
    return tok
