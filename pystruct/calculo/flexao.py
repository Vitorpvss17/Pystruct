"""Dimensionamento à flexão simples de seção retangular."""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import materiais

LIMITE_X_D = 0.45  # limite de ductilidade x/d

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
    ductil: bool      # True se x/d < 0,45
    as_calc: float    # armadura calculada (cm²)
    as_min: float     # armadura mínima (cm²)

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


def dimensionar(
    md: float, fck: float, ca: float, d: float, bw: float, as_min: float,
) -> ResultadoFlexao:
    """Dimensiona a seção: md em kN·m, fck em MPa, ca em kgf/mm², d e bw em cm, as_min em cm²."""
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira altura e cobrimento")
    fcd = materiais.fcd(fck)
    fyd = materiais.fyd(ca)
    x = linha_neutra(md, fcd, d, bw)
    return ResultadoFlexao(
        fcd=fcd,
        fyd=fyd,
        x=x,
        x_d=x / d,
        ductil=x / d < LIMITE_X_D,
        as_calc=area_aco(md, fyd, d, x),
        as_min=as_min,
    )
