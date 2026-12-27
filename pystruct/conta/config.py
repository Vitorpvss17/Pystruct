"""Endereço do Supabase, lido do ambiente. Sem ele o app funciona normalmente, só que sem login.

No site estático não há ambiente: `scripts/publicar_web.py` grava os valores na entrada do app.
A chave daqui é a pública (publishable/anon), que vai para o navegador de qualquer visitante;
quem protege os dados são as regras do banco (RLS).
"""
from __future__ import annotations

import base64
import json
import os
from dataclasses import dataclass

VAR_URL = "PYSTRUCT_SUPABASE_URL"
VAR_CHAVE = "PYSTRUCT_SUPABASE_KEY"
VAR_PROVEDOR = "PYSTRUCT_LOGIN_PROVEDOR"


@dataclass(frozen=True)
class Config:
    url: str
    chave: str
    provedor: str = "google"


def chave_secreta(chave: str) -> bool:
    """True para as chaves que ignoram a RLS e nunca podem ir para o navegador."""
    if chave.startswith("sb_secret_"):
        return True
    partes = chave.split(".")
    if len(partes) != 3:
        return False
    try:
        corpo = json.loads(base64.urlsafe_b64decode(partes[1] + "=" * (-len(partes[1]) % 4)))
    except ValueError:
        return False
    return isinstance(corpo, dict) and corpo.get("role") == "service_role"


def carregar() -> Config | None:
    url = os.environ.get(VAR_URL, "").strip().rstrip("/")
    chave = os.environ.get(VAR_CHAVE, "").strip()
    if not url or not chave:
        return None
    if chave_secreta(chave):
        raise ValueError(f"{VAR_CHAVE} é uma chave secreta; use a chave pública (publishable/anon)")
    return Config(url, chave, os.environ.get(VAR_PROVEDOR, "").strip() or "google")
