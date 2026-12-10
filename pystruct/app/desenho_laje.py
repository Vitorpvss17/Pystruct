"""Planta da laje no canvas do Flet: contorno em escala, vínculos e reações.

Convenção do desenho: apoio simples em linha contínua, engaste em linha grossa
com hachuras para fora da laje e borda livre tracejada.
"""
from __future__ import annotations

import flet as ft
import flet.canvas as cv

from ..calculo.laje import Vinculo
from ..formatacao import formatar
from .desenho import traco, texto

MARGEM = 34             # espaço para as cotas e as reações fora da laje
ESPACO_HACHURA = 9
TAMANHO_HACHURA = 7
LARGURA_ESTREITA = 110  # px: abaixo disso as reações laterais ficam em alturas diferentes
DESNIVEL_REACOES = 8

COR_LAJE = ft.Colors.ON_SURFACE
COR_ENGASTE = ft.Colors.PRIMARY
COR_REACAO = ft.Colors.TERTIARY

BORDAS = ("esquerda", "direita", "inferior", "superior")


def _segmento(borda: str, x0: float, y0: float, x1: float, y1: float) -> tuple[float, float, float, float]:
    """Extremidades da borda no retângulo (x0, y0) – (x1, y1), com y crescendo para baixo."""
    return {
        "esquerda": (x0, y0, x0, y1),
        "direita": (x1, y0, x1, y1),
        "superior": (x0, y0, x1, y0),
        "inferior": (x0, y1, x1, y1),
    }[borda]


def _para_fora(borda: str) -> tuple[float, float]:
    return {"esquerda": (-1, 0), "direita": (1, 0), "superior": (0, -1), "inferior": (0, 1)}[borda]


def _borda(borda: str, vinculo: Vinculo, retangulo: tuple[float, float, float, float]) -> list[cv.Shape]:
    a, b, c, d = _segmento(borda, *retangulo)
    if vinculo == Vinculo.LIVRE:
        return [cv.Line(a, b, c, d, traco(COR_LAJE, 1.5, [6, 4]))]
    if vinculo == Vinculo.APOIADA:
        return [cv.Line(a, b, c, d, traco(COR_LAJE, 2))]
    fx, fy = _para_fora(borda)
    comprimento = abs(c - a) + abs(d - b)
    n = max(int(comprimento / ESPACO_HACHURA), 1)
    formas: list[cv.Shape] = [cv.Line(a, b, c, d, traco(COR_ENGASTE, 3.5))]
    for k in range(n + 1):
        t = k / n
        x, y = a + t * (c - a), b + t * (d - b)
        # hachura inclinada a 45°, para fora da laje
        dx = fx * TAMANHO_HACHURA + (fy != 0) * TAMANHO_HACHURA * 0.7
        dy = fy * TAMANHO_HACHURA + (fx != 0) * TAMANHO_HACHURA * 0.7
        formas.append(cv.Line(x, y, x + dx, y + dy, traco(COR_ENGASTE, 1)))
    return formas


def planta(
    horizontal: float, vertical: float, bordas: dict[str, Vinculo], largura: float, altura: float,
    reacoes: dict[str, float] | None = None, centro: str = "",
    regiao_parede: tuple[bool, float, dict[str, float]] | None = None,
) -> list[cv.Shape]:
    """Contorno da laje em escala com os vínculos; com o resultado, mostra as reações (kN/m).

    `regiao_parede` = (faixa horizontal?, largura em m, reações da faixa por borda):
    faixa central da laje armada em uma direção que recebe a carga da parede.
    As reações da faixa ficam dentro dela e as da região sem parede, fora.
    """
    com_cotas = horizontal > 0 and vertical > 0
    if not com_cotas:  # vão ainda não digitado: quadrado sem cotas
        horizontal = vertical = 1.0
    escala = min((largura - 2 * MARGEM) / horizontal, (altura - 2 * MARGEM) / vertical)
    w, h = horizontal * escala, vertical * escala
    x0, y0 = (largura - w) / 2, (altura - h) / 2
    retangulo = (x0, y0, x0 + w, y0 + h)

    formas: list[cv.Shape] = [
        cv.Rect(x0, y0, w, h, paint=ft.Paint(color=ft.Colors.with_opacity(0.08, COR_LAJE))),
    ]
    faixa_horizontal, faixa = None, 0.0
    if regiao_parede is not None and com_cotas:
        faixa_horizontal, largura_m, _ = regiao_parede
        cor = ft.Paint(color=ft.Colors.with_opacity(0.18, COR_REACAO))
        if faixa_horizontal:
            faixa = min(largura_m * escala, h)
            formas.append(cv.Rect(x0, y0 + (h - faixa) / 2, w, faixa, paint=cor))
        else:
            faixa = min(largura_m * escala, w)
            formas.append(cv.Rect(x0 + (w - faixa) / 2, y0, faixa, h, paint=cor))
    for borda in BORDAS:
        formas += _borda(borda, bordas[borda], retangulo)

    # cotas: vão horizontal acima e vão vertical à esquerda, por dentro da margem
    formas += [] if not com_cotas else [
        texto(x0 + w / 2, y0 - TAMANHO_HACHURA - 4, f"{formatar(horizontal, 2)} m", ft.Alignment.BOTTOM_CENTER),
        cv.Text(x0 - TAMANHO_HACHURA - 4, y0 + h / 2, f"{formatar(vertical, 2)} m",
                style=ft.TextStyle(size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                alignment=ft.Alignment.BOTTOM_CENTER, rotate=-1.5708),
    ]
    if faixa_horizontal is not None:
        # legenda fora da laje, ao lado da faixa
        if faixa_horizontal:
            formas.append(texto(x0 + w + TAMANHO_HACHURA + 4, y0 + h / 2, "parede", ft.Alignment.CENTER_LEFT, COR_REACAO))
        else:
            formas.append(texto(x0 + w / 2, y0 + h + TAMANHO_HACHURA + 4, "parede", ft.Alignment.TOP_CENTER, COR_REACAO))
    if centro:
        # com a faixa de parede no meio, o rótulo vai para a região sem parede
        yc = y0 + h - (h - faixa) / 4 if faixa_horizontal else y0 + h / 2
        formas.append(texto(x0 + w / 2, yc, centro, ft.Alignment.CENTER, COR_LAJE))
    if reacoes:
        recuo = 6
        # laje estreita: as reações esquerda e direita sobem e descem para não se encostarem
        desnivel = DESNIVEL_REACOES if w < LARGURA_ESTREITA else 0
        posicoes = {
            "esquerda": (x0 + recuo, y0 + h / 2 - desnivel, ft.Alignment.CENTER_LEFT),
            "direita": (x0 + w - recuo, y0 + h / 2 + desnivel, ft.Alignment.CENTER_RIGHT),
            "superior": (x0 + w / 2, y0 + recuo, ft.Alignment.TOP_CENTER),
            "inferior": (x0 + w / 2, y0 + h - recuo, ft.Alignment.BOTTOM_CENTER),
        }
        if faixa_horizontal is not None:
            # região sem parede: a meia altura do trecho entre a faixa e a borda
            fora = (h - faixa) / 4 if faixa_horizontal else (w - faixa) / 4
            for borda in ("esquerda", "direita") if faixa_horizontal else ("superior", "inferior"):
                x, y, alinhamento = posicoes[borda]
                if faixa_horizontal:
                    posicoes[borda] = (x, y - h / 2 + fora, alinhamento)
                else:
                    posicoes[borda] = (x0 + fora, y, alinhamento)
                valor = regiao_parede[2].get(borda)
                if valor:
                    formas.append(texto(x, y, formatar(valor, 2), alinhamento, COR_REACAO))
        for borda, (x, y, alinhamento) in posicoes.items():
            if reacoes.get(borda):
                formas.append(texto(x, y, formatar(reacoes[borda], 2), alinhamento, COR_REACAO))
    return formas


# pavimento

MARGEM_PAVIMENTO = 16


def planta_pavimento(
    lajes: list[tuple[str, tuple[float, float, float, float], dict[str, Vinculo]]],
    largura: float, altura: float,
    rotulos: list[tuple[float, float, str, float]] | None = None,
) -> list[cv.Shape]:
    """Planta do pavimento em escala: cada laje é (nome, (x0, y0, x1, y1) em m, vínculos).

    `rotulos` são textos (x, y em m, texto, deslocamento vertical em px) escritos
    na planta, como os negativos compatibilizados no meio de cada trecho comum.
    """
    validas = [(n, r, b) for n, r, b in lajes if r[2] > r[0] and r[3] > r[1]]
    if not validas:
        return []
    xmin = min(r[0] for _, r, _ in validas)
    ymin = min(r[1] for _, r, _ in validas)
    xmax = max(r[2] for _, r, _ in validas)
    ymax = max(r[3] for _, r, _ in validas)
    escala = min((largura - 2 * MARGEM_PAVIMENTO) / (xmax - xmin), (altura - 2 * MARGEM_PAVIMENTO) / (ymax - ymin))
    # centraliza e inverte o eixo y (y da planta para cima, do canvas para baixo)
    dx = (largura - (xmax - xmin) * escala) / 2
    dy = (altura - (ymax - ymin) * escala) / 2

    def ponto(x: float, y: float) -> tuple[float, float]:
        return dx + (x - xmin) * escala, altura - dy - (y - ymin) * escala

    formas: list[cv.Shape] = []
    for nome, (x0, y0, x1, y1), bordas in validas:
        (a, b), (c, d) = ponto(x0, y1), ponto(x1, y0)
        retangulo = (a, b, c, d)
        formas.append(cv.Rect(a, b, c - a, d - b, paint=ft.Paint(color=ft.Colors.with_opacity(0.08, COR_LAJE))))
        for borda in BORDAS:
            formas += _borda(borda, bordas[borda], retangulo)
        formas.append(texto((a + c) / 2, (b + d) / 2, nome, ft.Alignment.CENTER, COR_LAJE))
    for x, y, valor, deslocamento in rotulos or []:
        px, py = ponto(x, y)
        # fundo opaco para o número não se misturar com as hachuras dos engastes
        formas.append(cv.Text(px, py + deslocamento, valor, alignment=ft.Alignment.CENTER,
                              style=ft.TextStyle(size=11, color=COR_REACAO, bgcolor=ft.Colors.SURFACE)))
    return formas


# armação da laje

COR_BARRA = ft.Colors.PRIMARY
COR_NEGATIVA = ft.Colors.ERROR
POSICAO_ROTULO_POSITIVA = 0.65


def armacao(horizontal: float, vertical: float, posicoes: list, largura: float, altura: float) -> list[cv.Shape]:
    """Planta da armação de uma laje (ver `armacao_pavimento`)."""
    if horizontal <= 0 or vertical <= 0:
        return []
    return armacao_pavimento([(0.0, 0.0, horizontal, vertical)], posicoes, largura, altura)


def armacao_pavimento(retangulos: list[tuple[float, float, float, float]], posicoes: list, largura: float,
                      altura: float) -> list[cv.Shape]:
    """Planta da armação: contorno das lajes e uma barra de cada posição com o rótulo (dimensões em cm).

    Positivas em azul, negativas (com ganchos) em vermelho, como nas pranchas de Bastos (2005).
    """
    if not retangulos:
        return []
    xs = [c for r in retangulos for c in (r[0], r[2])] + [c for p in posicoes for c in (p.trecho[0], p.trecho[2])]
    ys = [c for r in retangulos for c in (r[1], r[3])] + [c for p in posicoes for c in (p.trecho[1], p.trecho[3])]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    if xmax <= xmin or ymax <= ymin:
        return []
    escala = min((largura - 2 * MARGEM) / (xmax - xmin), (altura - 2 * MARGEM) / (ymax - ymin))
    dx = (largura - (xmax - xmin) * escala) / 2
    dy = (altura - (ymax - ymin) * escala) / 2

    def ponto(x: float, y: float) -> tuple[float, float]:
        return dx + (x - xmin) * escala, altura - dy - (y - ymin) * escala

    formas: list[cv.Shape] = []
    for x0, y0, x1, y1 in retangulos:
        (a, b), (c, d) = ponto(x0, y1), ponto(x1, y0)
        formas += [
            cv.Rect(a, b, c - a, d - b, paint=ft.Paint(color=ft.Colors.with_opacity(0.08, COR_LAJE))),
            cv.Rect(a, b, c - a, d - b, paint=traco(COR_LAJE, 1.5)),
        ]
    for p in posicoes:
        (x1, y1), (x2, y2) = ponto(p.trecho[0], p.trecho[1]), ponto(p.trecho[2], p.trecho[3])
        cor = COR_NEGATIVA if p.negativa else COR_BARRA
        formas.append(cv.Line(x1, y1, x2, y2, traco(cor, 2)))
        deitada = abs(y2 - y1) < abs(x2 - x1)
        if p.negativa:
            for x, y in ((x1, y1), (x2, y2)):
                formas.append(cv.Line(x, y, x, y + 6, traco(cor, 2)) if deitada
                              else cv.Line(x, y, x + 6, y, traco(cor, 2)))
        # positivas se cruzam perto de 30% do vão: o rótulo vai a 65% da barra; negativas, no meio
        t = 0.5 if p.negativa else POSICAO_ROTULO_POSITIVA
        x, y = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
        estilo = ft.TextStyle(size=10, color=cor, bgcolor=ft.Colors.SURFACE)
        if deitada:
            formas.append(cv.Text(x, y - 3, p.rotulo, style=estilo, alignment=ft.Alignment.BOTTOM_CENTER))
        else:
            formas.append(cv.Text(x - 3, y, p.rotulo, style=estilo, alignment=ft.Alignment.BOTTOM_CENTER,
                                  rotate=-1.5708))
    return formas
