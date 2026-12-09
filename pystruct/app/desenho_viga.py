"""Desenhos da viga no canvas do Flet: esquema estático e diagramas de momentos e cortantes.

As funções recebem o tamanho do canvas em pixels e devolvem as formas a desenhar,
para que o desenho acompanhe a largura da tela.
"""
from __future__ import annotations

from collections.abc import Callable

import flet as ft
import flet.canvas as cv

from ..calculo.viga_continua import ResultadoViga
from ..formatacao import formatar
from .desenho import COR_TEXTO, traco, texto

MARGEM = 28
LARGURA_VAO = 2.0       # largura relativa de cada vão no esquema (fora de escala)
LARGURA_BALANCO = 1.0
SETAS_POR_TRECHO = 3
TAMANHO_APOIO = 9
TAMANHO_SETA = 5
ALTURA_EIXO_X = 18      # faixa inferior do diagrama com as abscissas dos apoios

COR_VIGA = ft.Colors.ON_SURFACE
COR_VAO = ft.Colors.PRIMARY
COR_BALANCO = ft.Colors.TERTIARY
COR_MOMENTO = ft.Colors.ERROR
COR_CORTANTE = ft.Colors.SECONDARY


def _apoio(x: float, y: float) -> cv.Shape:
    return cv.Path(
        [cv.Path.MoveTo(x, y), cv.Path.LineTo(x - TAMANHO_APOIO, y + 1.6 * TAMANHO_APOIO),
         cv.Path.LineTo(x + TAMANHO_APOIO, y + 1.6 * TAMANHO_APOIO), cv.Path.Close()],
        paint=traco(COR_VIGA),
    )


def _carga(x0: float, x1: float, topo: float, base: float, cor: str) -> list[cv.Shape]:
    """Carga distribuída: contorno do retângulo de carga e setas apontando para a viga."""
    tinta = traco(cor, 1)
    formas: list[cv.Shape] = [
        cv.Line(x0, topo, x1, topo, tinta),
        cv.Line(x0, topo, x0, base, tinta),
        cv.Line(x1, topo, x1, base, tinta),
    ]
    passo = (x1 - x0) / (SETAS_POR_TRECHO + 1)
    for k in range(1, SETAS_POR_TRECHO + 1):
        x = x0 + k * passo
        formas += [
            cv.Line(x, topo, x, base, tinta),
            cv.Line(x - TAMANHO_SETA, base - TAMANHO_SETA, x, base, tinta),
            cv.Line(x + TAMANHO_SETA, base - TAMANHO_SETA, x, base, tinta),
        ]
    return formas


def esquema(n_vaos: int, balanco_esq: bool, balanco_dir: bool, largura: float, altura: float) -> list[cv.Shape]:
    """Esquema da viga: apoios, vãos, balanços e carga distribuída (fora de escala)."""
    if n_vaos == 0:
        return []
    total = n_vaos * LARGURA_VAO + LARGURA_BALANCO * (balanco_esq + balanco_dir)
    escala = (largura - 2 * MARGEM) / total
    y_viga = altura * 0.62
    y_carga = altura * 0.28

    inicio = MARGEM + (LARGURA_BALANCO * escala if balanco_esq else 0)
    apoios = [inicio + k * LARGURA_VAO * escala for k in range(n_vaos + 1)]
    trechos = [(a, b, COR_VAO) for a, b in zip(apoios, apoios[1:])]
    if balanco_esq:
        trechos.insert(0, (MARGEM, apoios[0], COR_BALANCO))
    if balanco_dir:
        trechos.append((apoios[-1], largura - MARGEM, COR_BALANCO))

    formas: list[cv.Shape] = [cv.Line(trechos[0][0], y_viga, trechos[-1][1], y_viga, traco(COR_VIGA, 2.5))]
    for x0, x1, cor in trechos:
        formas += _carga(x0, x1, y_carga, y_viga - 2, cor)
    formas += [_apoio(x, y_viga) for x in apoios]
    formas += [
        texto((a + b) / 2, y_carga - 4, f"vão {k + 1}", ft.Alignment.BOTTOM_CENTER)
        for k, (a, b) in enumerate(zip(apoios, apoios[1:]))
    ]
    return formas


def _escalas(largura: float, altura: float, xs, ms, positivo_para_baixo: bool = True) -> tuple[Callable, Callable]:
    """Conversão de (x em m, esforço) para pixels; momentos positivos para baixo, cortantes para cima."""
    x_min, x_max = float(xs[0]), float(xs[-1])
    m_min, m_max = min(float(ms.min()), 0.0), max(float(ms.max()), 0.0)
    if m_max == m_min:
        m_max = m_min + 1
    topo, base = MARGEM, altura - MARGEM - ALTURA_EIXO_X

    def px(x: float) -> float:
        return MARGEM + (x - x_min) / (x_max - x_min) * (largura - 2 * MARGEM)

    def py(m: float) -> float:
        t = (m - m_min) / (m_max - m_min)
        return topo + (t if positivo_para_baixo else 1 - t) * (base - topo)

    return px, py


def _curva(res: ResultadoViga, xs, ys, px, py, cor: str, largura: float, altura: float) -> list[cv.Shape]:
    """Área preenchida, contorno, eixo e as abscissas dos apoios, comuns aos dois diagramas."""
    zero = py(0)
    pontos = [(px(x), py(y)) for x, y in zip(xs, ys)]
    contorno = [cv.Path.MoveTo(pontos[0][0], zero)] + [cv.Path.LineTo(x, y) for x, y in pontos]
    formas: list[cv.Shape] = [
        cv.Path([*contorno, cv.Path.LineTo(pontos[-1][0], zero), cv.Path.Close()],
                paint=ft.Paint(color=ft.Colors.with_opacity(0.15, cor))),
        cv.Path([cv.Path.MoveTo(*pontos[0])] + [cv.Path.LineTo(x, y) for x, y in pontos[1:]],
                paint=traco(cor, 2)),
        cv.Line(px(xs[0]), zero, px(xs[-1]), zero, traco(COR_VIGA, 1.5)),
    ]
    base = altura - ALTURA_EIXO_X
    for x in sorted({float(xs[0]), *res.posicoes_apoios, float(xs[-1])}):
        formas += [
            cv.Line(px(x), MARGEM, px(x), base - 4, traco(COR_TEXTO, 0.5, [4, 4])),
            texto(px(x), altura, formatar(x, 2), ft.Alignment.BOTTOM_CENTER),
        ]
    return formas


def diagrama_momentos(res: ResultadoViga, largura: float, altura: float) -> list[cv.Shape]:
    """Diagrama de momentos fletores (positivos para baixo) com os valores nos apoios e nos máximos."""
    xs, ms = res.diagrama()
    px, py = _escalas(largura, altura, xs, ms)
    formas = _curva(res, xs, ms, px, py, COR_MOMENTO, largura, altura)

    for x, m in zip(res.posicoes_apoios, res.momentos_apoio):
        if m != 0:
            formas.append(texto(px(x), py(m) - 4, formatar(m, 2), ft.Alignment.BOTTOM_CENTER))
    for k, (m, xm) in enumerate(zip(res.momentos_positivos, res.posicoes_maximo)):
        if m > 0:
            x = res.posicoes_apoios[k] + xm
            formas.append(texto(px(x), py(m) + 4, formatar(m, 2), ft.Alignment.TOP_CENTER))
    return formas


def diagrama_cortantes(res: ResultadoViga, largura: float, altura: float) -> list[cv.Shape]:
    """Diagrama de forças cortantes (positivas para cima) com os valores dos dois lados de cada apoio."""
    xs, vs = res.diagrama_cortantes()
    px, py = _escalas(largura, altura, xs, vs, positivo_para_baixo=False)
    formas = _curva(res, xs, vs, px, py, COR_CORTANTE, largura, altura)
    for x, (v_esq, v_dir) in zip(res.posicoes_apoios, res.cortantes_apoios):
        # à esquerda do apoio o texto termina no apoio; à direita começa nele
        for v, alinhamento, dx in ((v_esq, ft.Alignment.CENTER_RIGHT, -3), (v_dir, ft.Alignment.CENTER_LEFT, 3)):
            if v is not None and abs(v) > 1e-9:
                dy = -8 if v > 0 else 8
                formas.append(texto(px(x) + dx, py(v) + dy, formatar(v, 2), alinhamento))
    return formas
