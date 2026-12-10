"""Memórias de cálculo em texto: análise da viga contínua e telas de dimensionamento."""
from __future__ import annotations

import numpy as np

from ..calculo.viga_continua import Balanco, ResultadoViga
from ..historico import Etapa, texto_historico


def _balanco(balanco: Balanco | None) -> str:
    if balanco is None:
        return "não"
    return f"q = {balanco.q} kN/m, L = {balanco.L} m, M no apoio = {balanco.momento_apoio:.4f} kN·m"


def memoria_viga_continua(res: ResultadoViga, historico: list[Etapa] | None = None) -> str:
    with np.printoptions(precision=4, suppress=False):
        linhas = [
            "MEMÓRIA DE CÁLCULO - VIGA CONTÍNUA",
            "",
            f"Vãos (m): {res.L}",
            f"Cargas (kN/m): {res.q}",
            f"Balanço esquerdo: {_balanco(res.balanco_esq)}",
            f"Balanço direito: {_balanco(res.balanco_dir)}",
            "",
            f"Momentos de engastamento (esq, dir) por vão: {res.momentos_engastamento}",
            f"Vetor beta: {res.beta}",
            f"Matriz de rigidez K:\n{res.rigidez}",
            f"Deslocabilidades D: {res.deslocabilidades}",
            "",
            f"Momentos nos apoios (kN·m): {res.momentos_apoio}",
            f"Reações (kN): {res.reacoes}",
            f"Momentos positivos máximos (kN·m): {res.momentos_positivos}",
            f"Posição dos máximos a partir do início de cada vão (m): {res.posicoes_maximo}",
        ]
    if historico:
        linhas += ["", "HISTÓRICO DE CÁLCULO (PASSO A PASSO)", *texto_historico(historico)]
    return "\n".join(linhas) + "\n"


LARGURA = 72


def _linha_pontilhada(rotulo: str, valor: str, recuo: str = "  ") -> str:
    pontos = max(LARGURA - len(recuo) - len(rotulo) - len(valor) - 2, 3)
    return f"{recuo}{rotulo} {'.' * pontos} {valor}"


def memoria_dimensionamento(
    titulo: str,
    entradas: list[tuple[str, str]],
    resultados: list[tuple[str, str, bool]],
    referencias: list[str],
    historico: list[Etapa] | None = None,
) -> str:
    """Memória de uma tela: dados de entrada, resultados e referências.

    `entradas` e `resultados` vêm em ordem; um item com valor vazio é o título de
    um grupo. Nos resultados, o terceiro campo marca alertas (linha com "(!)").
    """
    texto = ["PYSTRUCT - MEMÓRIA DE CÁLCULO", titulo.upper(), "=" * LARGURA, "", "DADOS DE ENTRADA"]
    for rotulo, valor in entradas:
        texto.append(f"{rotulo}:" if not valor else _linha_pontilhada(rotulo, valor))
    texto += ["", "RESULTADOS"]
    for rotulo, valor, alerta in resultados:
        if not valor:
            texto.append(f"{rotulo}:")
        else:
            texto.append(_linha_pontilhada(rotulo, valor) + ("  (!)" if alerta else ""))
    if historico:
        texto += ["", "HISTÓRICO DE CÁLCULO (PASSO A PASSO)", *texto_historico(historico)]
    if any(alerta for *_, alerta in resultados) or any(p.alerta for e in historico or [] for p in e.passos):
        texto += ["", "(!) item fora do permitido ou que pede atenção"]
    if referencias:
        texto += ["", "REFERÊNCIAS"] + [f"- {r}" for r in referencias]
    return "\n".join(texto) + "\n"
