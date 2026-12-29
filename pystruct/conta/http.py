"""Pedidos em JSON que funciona no navegador (Pyodide) e no Python comum."""
from __future__ import annotations

import asyncio
import json
import sys
import urllib.error
import urllib.request
from typing import Any

TEMPO_LIMITE = 20  # segundos


class SemConexao(Exception):
    """O servidor não foi alcançado."""


def _ler(texto: str) -> Any:
    try:
        return json.loads(texto)
    except ValueError:
        return None


async def _navegador(metodo: str, url: str, dados: str | None, cabecalhos: dict[str, str]) -> tuple[int, Any]:
    from pyodide.http import pyfetch

    opcoes = {} if dados is None else {"body": dados}
    try:
        resposta = await asyncio.wait_for(
            pyfetch(url, method=metodo, headers=cabecalhos, **opcoes), TEMPO_LIMITE)
        return resposta.status, _ler(await resposta.text())
    except Exception as erro:  # o fetch lança tipos diferentes conforme a versão do Pyodide
        raise SemConexao(str(erro)) from erro


def _python(metodo: str, url: str, dados: str | None, cabecalhos: dict[str, str]) -> tuple[int, Any]:
    pedido = urllib.request.Request(url, None if dados is None else dados.encode(), cabecalhos, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            return resposta.status, _ler(resposta.read().decode())
    except urllib.error.HTTPError as erro:
        return erro.code, _ler(erro.read().decode(errors="replace"))
    except OSError as erro:
        raise SemConexao(str(erro)) from erro


async def pedir(metodo: str, url: str, corpo: Any, cabecalhos: dict[str, str]) -> tuple[int, Any]:
    """(status, resposta em JSON ou None). Lança `SemConexao` se não houver resposta."""
    dados = None
    if corpo is not None:
        dados, cabecalhos = json.dumps(corpo), {**cabecalhos, "Content-Type": "application/json"}
    if sys.platform == "emscripten":
        return await _navegador(metodo, url, dados, cabecalhos)
    return await asyncio.to_thread(_python, metodo, url, dados, cabecalhos)


async def post(url: str, corpo: dict, cabecalhos: dict[str, str]) -> tuple[int, dict]:
    status, resposta = await pedir("POST", url, corpo, cabecalhos)
    return status, resposta if isinstance(resposta, dict) else {}
