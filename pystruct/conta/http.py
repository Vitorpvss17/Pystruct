"""POST em JSON que funciona no navegador (Pyodide) e no Python comum."""
from __future__ import annotations

import asyncio
import json
import sys
import urllib.error
import urllib.request

TEMPO_LIMITE = 20  # segundos


class SemConexao(Exception):
    """O servidor não foi alcançado."""


def _ler(texto: str) -> dict:
    try:
        corpo = json.loads(texto)
    except ValueError:
        return {}
    return corpo if isinstance(corpo, dict) else {}


async def _navegador(url: str, dados: str, cabecalhos: dict[str, str]) -> tuple[int, dict]:
    from pyodide.http import pyfetch

    try:
        resposta = await asyncio.wait_for(
            pyfetch(url, method="POST", body=dados, headers=cabecalhos), TEMPO_LIMITE)
        return resposta.status, _ler(await resposta.text())
    except Exception as erro:  # o fetch lança tipos diferentes conforme a versão do Pyodide
        raise SemConexao(str(erro)) from erro


def _python(url: str, dados: str, cabecalhos: dict[str, str]) -> tuple[int, dict]:
    pedido = urllib.request.Request(url, dados.encode(), cabecalhos, method="POST")
    try:
        with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
            return resposta.status, _ler(resposta.read().decode())
    except urllib.error.HTTPError as erro:
        return erro.code, _ler(erro.read().decode(errors="replace"))
    except OSError as erro:
        raise SemConexao(str(erro)) from erro


async def post(url: str, corpo: dict, cabecalhos: dict[str, str]) -> tuple[int, dict]:
    """(status, resposta). Lança `SemConexao` se não houver resposta."""
    cabecalhos = {**cabecalhos, "Content-Type": "application/json"}
    if sys.platform == "emscripten":
        return await _navegador(url, json.dumps(corpo), cabecalhos)
    return await asyncio.to_thread(_python, url, json.dumps(corpo), cabecalhos)
