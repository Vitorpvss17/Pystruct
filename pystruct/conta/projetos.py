"""Projetos salvos na conta, pela API REST do Supabase. O dono e o limite do plano são cobrados no banco."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from . import http
from .autenticacao import Autenticacao

# versão do formato de `entradas`; aumente quando um projeto antigo precisar de conversão ao abrir
FORMATO = 1
NOME_MAXIMO = 80
RESUMO = "id,nome,tela,atualizado_em"


class ErroProjeto(Exception):
    """Falha com mensagem para mostrar ao usuário."""


class SemLogin(ErroProjeto):
    def __init__(self):
        super().__init__("Entre na sua conta para usar os projetos salvos.")


class LimiteAtingido(ErroProjeto):
    def __init__(self):
        super().__init__("Você chegou ao limite de projetos do seu plano. Exclua um projeto para salvar outro.")


@dataclass(frozen=True)
class Projeto:
    id: str
    nome: str
    tela: str
    atualizado_em: str
    entradas: dict | None = None  # só vem ao abrir


@dataclass(frozen=True)
class Plano:
    nome: str
    limite: int | None  # None: sem limite


Pedir = Callable[[str, str, Any, dict], Awaitable[tuple[int, Any]]]


class Projetos:
    def __init__(self, autenticacao: Autenticacao, pedir: Pedir = http.pedir):
        self.autenticacao, self._pedir = autenticacao, pedir

    async def plano(self) -> Plano:
        r = await self._chamar("POST", "rpc/meu_plano", {})
        try:
            return Plano(r["plano"], r["limite"])
        except (KeyError, TypeError) as erro:
            raise ErroProjeto("O servidor respondeu de forma inesperada.") from erro

    async def listar(self) -> list[Projeto]:
        return self._projetos(await self._chamar("GET", f"projetos?select={RESUMO}&order=atualizado_em.desc"))

    async def abrir(self, id_: str) -> Projeto:
        linhas = await self._chamar("GET", f"projetos?id=eq.{id_}&select={RESUMO},formato,entradas")
        projeto = self._unico(linhas)
        if linhas[0].get("formato", 0) > FORMATO:
            raise ErroProjeto("Este projeto foi salvo por uma versão mais nova do Pystruct. Recarregue a página.")
        return projeto

    async def criar(self, nome: str, tela: str, entradas: dict) -> Projeto:
        corpo = {"nome": nome, "tela": tela, "formato": FORMATO, "entradas": entradas}
        return self._unico(await self._chamar("POST", f"projetos?select={RESUMO}", corpo))

    async def atualizar(self, id_: str, nome: str, entradas: dict) -> Projeto:
        corpo = {"nome": nome, "formato": FORMATO, "entradas": entradas}
        return self._unico(await self._chamar("PATCH", f"projetos?id=eq.{id_}&select={RESUMO}", corpo))

    async def renomear(self, id_: str, nome: str) -> Projeto:
        return self._unico(await self._chamar("PATCH", f"projetos?id=eq.{id_}&select={RESUMO}", {"nome": nome}))

    async def exportar(self) -> list[dict]:
        """Tudo o que a conta guarda nos projetos, para o usuário baixar."""
        campos = "nome,tela,formato,entradas,criado_em,atualizado_em"
        return await self._chamar("GET", f"projetos?select={campos}&order=criado_em")

    async def excluir_conta(self) -> None:
        """Apaga a conta e, em cascata, os projetos e a assinatura. Não dá para desfazer."""
        await self._chamar("POST", "rpc/excluir_minha_conta", {})

    async def excluir(self, id_: str) -> None:
        await self._chamar("DELETE", f"projetos?id=eq.{id_}")

    @staticmethod
    def _projetos(linhas: Any) -> list[Projeto]:
        try:
            return [Projeto(p["id"], p["nome"], p["tela"], p["atualizado_em"], p.get("entradas")) for p in linhas]
        except (KeyError, TypeError, AttributeError) as erro:
            raise ErroProjeto("O servidor respondeu de forma inesperada.") from erro

    def _unico(self, linhas: Any) -> Projeto:
        projetos = self._projetos(linhas)
        if not projetos:  # excluído em outro lugar, ou de outra conta
            raise ErroProjeto("Este projeto não existe mais na sua conta.")
        return projetos[0]

    async def _chamar(self, metodo: str, rota: str, corpo: Any = None) -> Any:
        sessao = await self.autenticacao.sessao_valida()
        if sessao is None:
            raise SemLogin
        config = self.autenticacao.config
        cabecalhos = {"apikey": config.chave, "Authorization": f"Bearer {sessao.token}",
                      "Prefer": "return=representation"}
        try:
            status, resposta = await self._pedir(metodo, f"{config.url}/rest/v1/{rota}", corpo, cabecalhos)
        except http.SemConexao as erro:
            raise ErroProjeto("Sem conexão com o servidor. Os cálculos continuam funcionando.") from erro
        if 200 <= status < 300:
            return resposta
        if status == 401:
            raise SemLogin
        if isinstance(resposta, dict) and resposta.get("message") == "limite_de_projetos":
            raise LimiteAtingido
        raise ErroProjeto("Não foi possível falar com o servidor de projetos. Tente de novo.")
