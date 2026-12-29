"""Login OAuth pelo Supabase com PKCE, sem servidor próprio.

1. `comecar` guarda um segredo (verificador) no aparelho e devolve a página de login;
2. o provedor devolve o usuário ao site com `?code=...`;
3. `retomar` troca o código e o verificador por uma sessão. O código sozinho não vale nada.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from typing import Any, Protocol
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from . import http
from .config import Config

CHAVE_SESSAO = "pystruct.sessao"
CHAVE_VERIFICADOR = "pystruct.verificador"
FOLGA = 60  # segundos antes do vencimento em que a sessão já é renovada


class ErroLogin(Exception):
    """Falha com mensagem para mostrar ao usuário."""


class Armazenamento(Protocol):
    async def get(self, key: str) -> Any: ...
    async def set(self, key: str, value: str) -> Any: ...
    async def remove(self, key: str) -> Any: ...


@dataclass(frozen=True)
class Sessao:
    token: str
    renovacao: str
    expira_em: float
    usuario_id: str
    email: str
    nome: str = ""

    @classmethod
    def da_resposta(cls, r: dict) -> Sessao:
        try:
            usuario = r["user"]
            dados = usuario.get("user_metadata") or {}
            return cls(r["access_token"], r["refresh_token"], time.time() + float(r["expires_in"]),
                       usuario["id"], usuario.get("email") or "",
                       dados.get("full_name") or dados.get("name") or "")
        except (KeyError, TypeError, ValueError, AttributeError) as erro:
            raise ErroLogin("O servidor de login respondeu de forma inesperada.") from erro


def desafio(verificador: str) -> str:
    """code_challenge S256 da RFC 7636."""
    resumo = hashlib.sha256(verificador.encode("ascii")).digest()
    return base64.urlsafe_b64encode(resumo).rstrip(b"=").decode("ascii")


def endereco_limpo(url: str) -> str:
    """O endereço do site sem os parâmetros do retorno do login."""
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path or "/", "", ""))


Post = Callable[[str, dict, dict], Awaitable[tuple[int, dict]]]


class Autenticacao:
    def __init__(self, config: Config, armazenamento: Armazenamento, post: Post = http.post):
        self.config, self.armazenamento, self._post = config, armazenamento, post
        self.sessao: Sessao | None = None

    async def comecar(self, url_do_site: str) -> str:
        """Prepara o login e devolve o endereço para onde levar o usuário."""
        verificador = secrets.token_urlsafe(48)
        await self.armazenamento.set(CHAVE_VERIFICADOR, verificador)
        return f"{self.config.url}/auth/v1/authorize?" + urlencode({
            "provider": self.config.provedor,
            "redirect_to": endereco_limpo(url_do_site),
            "code_challenge": desafio(verificador),
            "code_challenge_method": "s256",
        })

    async def retomar(self, url_atual: str) -> Sessao | None:
        """Ao abrir o app: conclui o login que voltou na URL ou recupera a sessão guardada."""
        parametros = parse_qs(urlsplit(url_atual).query)
        verificador = await self.armazenamento.get(CHAVE_VERIFICADOR)
        # sem verificador, o retorno já foi usado (página recarregada) ou não foi pedido por este aparelho
        if verificador and ("code" in parametros or "error" in parametros):
            await self.armazenamento.remove(CHAVE_VERIFICADOR)
            if "code" not in parametros:
                if parametros["error"][0] == "access_denied":
                    raise ErroLogin("O login foi cancelado.")
                raise ErroLogin("Não foi possível entrar. Tente de novo.")
            return await self._pedir_sessao(
                "pkce", {"auth_code": parametros["code"][0], "code_verifier": verificador})
        return await self._recuperar()

    async def sessao_valida(self) -> Sessao | None:
        """A sessão atual, renovada se estiver para vencer. None se não houver login."""
        if self.sessao and self.sessao.expira_em - FOLGA > time.time():
            return self.sessao
        # relê o aparelho: outra aba pode já ter renovado, e o código de renovação só vale uma vez
        self.sessao = None
        return await self._recuperar()

    async def sair(self) -> None:
        sessao, self.sessao = self.sessao, None
        await self.armazenamento.remove(CHAVE_SESSAO)
        if sessao:
            try:
                await self._chamar("logout?scope=local", {}, sessao.token)
            except http.SemConexao:
                pass  # neste aparelho a saída já valeu

    async def _recuperar(self) -> Sessao | None:
        guardada = await self.armazenamento.get(CHAVE_SESSAO)
        if not guardada:
            return None
        try:
            sessao = Sessao(**json.loads(guardada))
            vencida = sessao.expira_em - FOLGA <= time.time()
        except (TypeError, ValueError):
            await self.armazenamento.remove(CHAVE_SESSAO)
            return None
        if vencida:
            return await self._pedir_sessao("refresh_token", {"refresh_token": sessao.renovacao})
        self.sessao = sessao
        return sessao

    async def _pedir_sessao(self, tipo: str, corpo: dict) -> Sessao:
        try:
            status, resposta = await self._chamar(f"token?grant_type={tipo}", corpo)
        except http.SemConexao as erro:
            raise ErroLogin("Sem conexão com o servidor de login. Os cálculos continuam funcionando.") from erro
        if status != 200:
            if tipo == "refresh_token" and status in (400, 401, 403):
                await self.armazenamento.remove(CHAVE_SESSAO)
                raise ErroLogin("Sua sessão expirou. Entre de novo.")
            raise ErroLogin("Não foi possível entrar. Tente de novo.")
        self.sessao = Sessao.da_resposta(resposta)
        await self.armazenamento.set(CHAVE_SESSAO, json.dumps(asdict(self.sessao)))
        return self.sessao

    async def _chamar(self, rota: str, corpo: dict, token: str | None = None) -> tuple[int, dict]:
        cabecalhos = {"apikey": self.config.chave}
        if token:
            cabecalhos["Authorization"] = f"Bearer {token}"
        return await self._post(f"{self.config.url}/auth/v1/{rota}", corpo, cabecalhos)
