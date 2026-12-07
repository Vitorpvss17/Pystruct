"""Armadura transversal (estribos verticais) de viga retangular à força cortante.

NBR 6118, item 17.4, em flexão simples, com estribos a 90°, conforme BASTOS,
Vigas de Concreto Armado (2024), itens 19.10, 20.10 e 21.9, e BASTOS,
Dimensionamento de Vigas de Concreto Armado à Força Cortante (2023), item 5.9:

- Modelo de Cálculo I: bielas a 45° e Vc = Vc0 constante.
- Modelo de Cálculo II: bielas com θ entre 30° e 45° e Vc = Vc1, que cai
  linearmente de Vc0 (VSd ≤ Vc0) até zero (VSd = VRd2).

Redução da força cortante (17.4.1.2.1-a, apoio direto e carga distribuída):
opcional. No trecho até d/2 da face do apoio vale o cortante dessa seção,
V − q·(t/2 + d/2), com t a largura do apoio. A redução vale só para a
armadura; as bielas (VRd2) e os espaçamentos máximos usam o cortante cheio.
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
THETA_MIN, THETA_MAX = 30.0, 45.0  # graus, Modelo II


@dataclass
class ResultadoCisalhamento:
    vsd: float            # kN, cortante cheio (bielas e espaçamentos)
    vsd_armadura: float   # kN, cortante usado na armadura (reduzido, se pedido)
    vrd2: float           # força cortante resistente das bielas (kN)
    vc0: float            # Vc0 = 0,6·fctd·bw·d (kN)
    vc: float             # parcela do concreto usada: Vc0 (Modelo I) ou Vc1 (Modelo II) (kN)
    vsd_min: float        # cortante que corresponde à armadura mínima (kN)
    asw: float            # armadura calculada (cm²/m)
    asw_min: float        # armadura mínima (cm²/m)
    s_max: float          # espaçamento longitudinal máximo (cm)
    st_max: float         # espaçamento máximo entre os ramos (cm)
    st: float             # espaçamento entre os ramos do estribo escolhido (cm)
    espacamento: float    # espaçamento adotado (cm), já arredondado para baixo
    diametro_ok: bool     # 5 mm ≤ φt ≤ bw/10
    modelo: int = 1
    theta: float = 45.0   # graus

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

    @property
    def reduzido(self) -> bool:
        return self.vsd_armadura < self.vsd


def fywd(ca_estribo: float) -> float:
    return min(materiais.fyd(ca_estribo), FYWD_MAX)


def reducao_apoio(q: float, largura_apoio: float, d: float) -> float:
    """Quanto o cortante característico cai até d/2 da face do apoio (kN): q·(t/2 + d/2).

    q em kN/m, largura do apoio t e d em cm.
    """
    if q < 0 or largura_apoio < 0:
        raise ValueError("A carga e a largura do apoio da redução não podem ser negativas")
    return q * (largura_apoio / 2 + d / 2) / 100


def _vc1(vsd: float, vc0: float, vrd2: float) -> float:
    """Vc1 do Modelo II: Vc0 até VSd = Vc0, zero em VSd = VRd2, linear entre os dois."""
    if vsd <= vc0:
        return vc0
    return max(vc0 * (vrd2 - vsd) / (vrd2 - vc0), 0.0)


def dimensionar(
    vk: float, fck: float, bw: float, d: float, ca_estribo: float, fit: float, ramos: int, c: float,
    modelo: int = 1, theta: float = 45.0, reducao: float = 0.0,
) -> ResultadoCisalhamento:
    """vk em kN (módulo), fck em MPa, bw, d, fit e c em cm, ca_estribo em kgf/mm² (60 para CA-60).

    `modelo` 1 ou 2; `theta` (graus) só vale no Modelo II. `reducao` (kN, característico)
    é descontada de vk só no cálculo da armadura (ver `reducao_apoio`).
    """
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira altura e cobrimento")
    if bw <= 0 or fck <= 0 or ca_estribo <= 0:
        raise ValueError("Base, fck e aço do estribo devem ser maiores que zero")
    if fit <= 0:
        raise ValueError("Informe o diâmetro do estribo")
    if ramos < 2 or ramos != int(ramos):
        raise ValueError("O estribo deve ter um número inteiro de ramos, no mínimo 2")
    if modelo not in (1, 2):
        raise ValueError("O modelo de cálculo deve ser I ou II")
    if modelo == 1:
        theta = 45.0
    elif not THETA_MIN <= theta <= THETA_MAX:
        raise ValueError("No Modelo II, θ deve estar entre 30° e 45°")

    vsd = materiais.GAMA_F * abs(vk)
    vsd_arm = materiais.GAMA_F * max(abs(vk) - reducao, 0.0)
    fcd = materiais.fcd(fck)
    t = math.radians(theta)
    cotg = 1 / math.tan(t)
    # Modelo I é o caso θ = 45° desta expressão: 0,54·sen²45°·cotg45° = 0,27
    vrd2 = 0.54 * (1 - fck / 250) * fcd * bw * d * math.sin(t) ** 2 * cotg
    fctd = 0.7 * resistencia_tracao_media(fck) / materiais.GAMA_C
    vc0 = 0.6 * fctd * bw * d
    vc = vc0 if modelo == 1 else _vc1(vsd_arm, vc0, vrd2)
    f_ywd = fywd(ca_estribo)
    braco = 0.9 * d * f_ywd * cotg  # Vsw = (Asw/s)·0,9·d·fywd·cotg θ

    # armaduras em cm²/cm; × 100 para cm²/m
    asw_s = max(vsd_arm - vc, 0.0) / braco
    asw_s_min = 0.2 * resistencia_tracao_media(fck) / ca_estribo * bw
    vsw_min = asw_s_min * braco
    if modelo == 1:
        vsd_min = vc0 + vsw_min
    else:
        # VSd,mín = Vc1(VSd,mín) + Vsw,mín; como Vsw,mín > 0, VSd,mín > Vc0 e Vc1 é a reta
        k = vc0 / (vrd2 - vc0)
        vsd_min = (k * vrd2 + vsw_min) / (1 + k)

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
        vsd_armadura=vsd_arm,
        vrd2=vrd2,
        vc0=vc0,
        vc=vc,
        vsd_min=vsd_min,
        asw=asw_s * 100,
        asw_min=asw_s_min * 100,
        s_max=s_max,
        st_max=st_max,
        st=st,
        espacamento=espacamento,
        diametro_ok=DIAMETRO_MIN_ESTRIBO <= fit * 10 <= bw,  # φt ≤ bw/10, com φt em mm e bw em cm
        modelo=modelo,
        theta=theta,
    )
