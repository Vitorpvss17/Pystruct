"""Armadura transversal (estribos verticais) de viga retangular à força cortante.

NBR 6118, item 17.4, Modelo de Cálculo I (bielas a 45°, estribos a 90°),
em flexão simples, conforme BASTOS, Vigas de Concreto Armado (2024),
itens 19.10, 20.10 e 21.9. A redução da força cortante junto aos apoios
não é feita (a favor da segurança, como no exemplo de Bastos).
Unidades: cm, kN, kN/cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import materiais
from .armadura import area_barra
from .flecha import resistencia_tracao_media

FYWD_MAX = 43.5  # fywd limitado a 435 MPa (NBR 6118, 17.4.2.2)
DIAMETRO_MIN_ESTRIBO = 5.0  # mm


@dataclass
class ResultadoCisalhamento:
    vsd: float            # kN
    vrd2: float           # força cortante resistente das bielas (kN)
    vc: float             # parcela do concreto Vc0 (kN)
    vsd_min: float        # cortante que corresponde à armadura mínima (kN)
    asw: float            # armadura calculada (cm²/m)
    asw_min: float        # armadura mínima (cm²/m)
    s_max: float          # espaçamento longitudinal máximo (cm)
    st_max: float         # espaçamento máximo entre os ramos (cm)
    st: float             # espaçamento entre os ramos do estribo escolhido (cm)
    espacamento: float    # espaçamento adotado (cm), já arredondado para baixo
    diametro_ok: bool     # 5 mm ≤ φt ≤ bw/10

    @property
    def bielas_ok(self) -> bool:
        return self.vsd <= self.vrd2

    @property
    def asw_adotada(self) -> float:
        return max(self.asw, self.asw_min)

    @property
    def armadura_minima(self) -> bool:
        return self.asw <= self.asw_min

    @property
    def ramos_ok(self) -> bool:
        return self.st <= self.st_max


def fywd(ca_estribo: float) -> float:
    return min(materiais.fyd(ca_estribo), FYWD_MAX)


def dimensionar(
    vk: float, fck: float, bw: float, d: float, ca_estribo: float, fit: float, ramos: int, c: float,
) -> ResultadoCisalhamento:
    """vk em kN (módulo), fck em MPa, bw, d, fit e c em cm, ca_estribo em kgf/mm² (60 para CA-60)."""
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira altura e cobrimento")
    if bw <= 0 or fck <= 0 or ca_estribo <= 0:
        raise ValueError("Base, fck e aço do estribo devem ser maiores que zero")
    if fit <= 0:
        raise ValueError("Informe o diâmetro do estribo")
    if ramos < 2 or ramos != int(ramos):
        raise ValueError("O estribo deve ter um número inteiro de ramos, no mínimo 2")

    vsd = materiais.GAMA_F * abs(vk)
    fcd = materiais.fcd(fck)
    vrd2 = 0.27 * (1 - fck / 250) * fcd * bw * d
    fctd = 0.7 * resistencia_tracao_media(fck) / materiais.GAMA_C
    vc = 0.6 * fctd * bw * d
    f_ywd = fywd(ca_estribo)

    # armaduras em cm²/cm; × 100 para cm²/m
    asw_s = max(vsd - vc, 0.0) / (0.9 * d * f_ywd)
    asw_s_min = 0.2 * resistencia_tracao_media(fck) / ca_estribo * bw
    vsd_min = vc + asw_s_min * 0.9 * d * f_ywd

    if vsd <= 0.67 * vrd2:
        s_max = min(0.6 * d, 30.0)
    else:
        s_max = min(0.3 * d, 20.0)
    st_max = min(d, 80.0) if vsd <= 0.20 * vrd2 else min(0.6 * d, 35.0)
    st = (bw - 2 * c - fit) / (ramos - 1)

    area_estribo = int(ramos) * area_barra(fit * 10)
    s_calc = area_estribo / max(asw_s, asw_s_min)
    espacamento = math.floor(min(s_calc, s_max) + 1e-9)

    return ResultadoCisalhamento(
        vsd=vsd,
        vrd2=vrd2,
        vc=vc,
        vsd_min=vsd_min,
        asw=asw_s * 100,
        asw_min=asw_s_min * 100,
        s_max=s_max,
        st_max=st_max,
        st=st,
        espacamento=espacamento,
        diametro_ok=DIAMETRO_MIN_ESTRIBO <= fit * 10 <= bw,  # φt ≤ bw/10, com φt em mm e bw em cm
    )
