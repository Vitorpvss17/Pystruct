"""Dimensionamento à flexão simples de seção retangular.

Diagrama retangular simplificado (0,8x e 0,85fcd), válido para fck ≤ 50 MPa.
Quando o momento passa do que a seção resiste com x = 0,45d, pode-se usar
armadura dupla: o concreto fica no limite x = 0,45d e o restante do momento
(M2) é resistido por um binário entre A's (comprimida) e As2 (tracionada),
NBR 6118, item 14.6.4.3.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import materiais

LIMITE_X_D = 0.45  # limite de ductilidade x/d
ES = 21000.0  # módulo de elasticidade do aço (kN/cm²)
EPSILON_CU = 0.0035  # encurtamento último do concreto até C50
TAXA_MAXIMA = 0.04  # As + A's ≤ 4% Ac (NBR 6118, 17.3.5.2.4)

# ρmín (%) da NBR 6118:2014, tabela 17.3, seção retangular: pressupõe CA-50,
# d/h = 0,8, γc = 1,4 e γs = 1,15 (BASTOS, Vigas de Concreto Armado, 2024, tabela A-2)
TAXAS_MINIMAS = {
    20: 0.150, 25: 0.150, 30: 0.150, 35: 0.164, 40: 0.179, 45: 0.194, 50: 0.208,
    55: 0.211, 60: 0.219, 65: 0.226, 70: 0.233, 75: 0.239, 80: 0.245, 85: 0.251, 90: 0.256,
}


@dataclass
class ResultadoFlexao:
    fcd: float        # kN/cm²
    fyd: float        # kN/cm²
    x: float          # posição da linha neutra (cm)
    x_d: float        # relação x/d
    ductil: bool      # True se x/d ≤ 0,45
    as_calc: float    # armadura tracionada calculada (cm²); na armadura dupla, As1 + As2
    as_min: float     # armadura mínima (cm²)
    as_comp: float = 0.0       # armadura comprimida A's (cm²), só na armadura dupla
    tensao_comp: float = 0.0   # tensão σ's na armadura comprimida (kN/cm²)
    momento_limite: float = 0.0  # momento resistido com x = 0,45d (kN·m), na armadura dupla

    @property
    def armadura_dupla(self) -> bool:
        return self.as_comp > 0

    @property
    def as_adotada(self) -> float:
        return max(self.as_calc, self.as_min)


def linha_neutra(md: float, fcd: float, d: float, bw: float) -> float:
    """Posição da linha neutra x (cm).

    md em kN·m, fcd em kN/cm², d e bw em cm.
    Resolve 0,272·fcd·bw·x² − 0,68·fcd·bw·d·x + Md = 0 e devolve a menor raiz.
    """
    a = 0.68 * 0.4 * fcd * bw
    b = -0.68 * fcd * d * bw
    c = md * 100
    if a == 0:
        raise ValueError("fck e a largura da seção devem ser maiores que zero")
    delta = b ** 2 - 4 * a * c
    if delta < 0:
        raise ValueError("Linha neutra sem raízes reais: a seção não resiste ao momento")
    return (-b - math.sqrt(delta)) / (2 * a)


def area_aco(md: float, fyd: float, d: float, x: float) -> float:
    """Área de aço necessária (cm²). md em kN·m, fyd em kN/cm², d e x em cm."""
    return md * 100 / (fyd * (d - 0.4 * x))


def taxa_armadura_minima(fck: float) -> float:
    """ρmín (fração, não %) da tabela 17.3, interpolada entre as classes; 0,15% abaixo de C20."""
    classes = sorted(TAXAS_MINIMAS)
    if fck > classes[-1]:
        raise ValueError(f"A NBR 6118 vale até fck = {classes[-1]} MPa")
    if fck <= classes[0]:
        return TAXAS_MINIMAS[classes[0]] / 100
    for baixo, alto in zip(classes, classes[1:]):
        if fck <= alto:
            t = (fck - baixo) / (alto - baixo)
            return (TAXAS_MINIMAS[baixo] + t * (TAXAS_MINIMAS[alto] - TAXAS_MINIMAS[baixo])) / 100
    raise AssertionError("inalcançável")


def area_aco_minima_secao(bw: float, h: float, fck: float) -> float:
    """Armadura mínima da NBR 6118 (cm²): ρmín·bw·h, com bw e h em cm e fck em MPa."""
    return taxa_armadura_minima(fck) * bw * h


def momento_limite(fcd: float, d: float, bw: float) -> float:
    """Momento resistido só pelo concreto com x = 0,45d (kN·m)."""
    x = LIMITE_X_D * d
    return 0.68 * fcd * bw * x * (d - 0.4 * x) / 100


def armadura_dupla(md: float, fcd: float, fyd: float, d: float, bw: float, d_linha: float) -> dict | None:
    """Campos de `ResultadoFlexao` para a armadura dupla, ou None se ela não for necessária."""
    m_lim = momento_limite(fcd, d, bw)
    if md <= m_lim:
        return None
    if not 0 < d_linha < LIMITE_X_D * d:
        raise ValueError("d' deve ficar entre zero e a linha neutra limite (0,45d); confira cobrimento e diâmetros")
    x = LIMITE_X_D * d
    m2 = (md - m_lim) * 100  # kN·cm
    as1 = m_lim * 100 / (fyd * (d - 0.4 * x))
    as2 = m2 / (fyd * (d - d_linha))
    tensao = min(ES * EPSILON_CU * (x - d_linha) / x, fyd)
    return dict(
        x=x, x_d=LIMITE_X_D, as_calc=as1 + as2, as_comp=m2 / (tensao * (d - d_linha)),
        tensao_comp=tensao, momento_limite=m_lim,
    )


def dimensionar(
    md: float, fck: float, ca: float, d: float, bw: float, as_min: float, d_linha: float | None = None,
) -> ResultadoFlexao:
    """Dimensiona a seção: md em kN·m, fck em MPa, ca em kgf/mm², d e bw em cm, as_min em cm².

    Com `d_linha` (cm, do bordo comprimido ao centro de A's), a seção que passaria
    de x = 0,45d recebe armadura dupla; sem ele, só é marcada como não dúctil.
    """
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira altura e cobrimento")
    fcd = materiais.fcd(fck)
    fyd = materiais.fyd(ca)
    if d_linha is not None:
        dupla = armadura_dupla(md, fcd, fyd, d, bw, d_linha)
        if dupla is not None:
            return ResultadoFlexao(fcd=fcd, fyd=fyd, ductil=True, as_min=as_min, **dupla)
    x = linha_neutra(md, fcd, d, bw)
    return ResultadoFlexao(
        fcd=fcd,
        fyd=fyd,
        x=x,
        x_d=x / d,
        ductil=x / d <= LIMITE_X_D + 1e-9,
        as_calc=area_aco(md, fyd, d, x),
        as_min=as_min,
    )
