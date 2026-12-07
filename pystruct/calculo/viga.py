"""Dimensionamento da seção transversal de viga à flexão.

A altura útil parte de uma camada de barras (d = h − c − φt − φl/2). Se as
barras não cabem numa camada, d passa a ser medido até o centro de gravidade
das camadas e a seção é redimensionada, até a distribuição não mudar mais.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import armadura, flexao, materiais


@dataclass
class DadosSecaoViga:
    mk: float      # momento característico, em módulo (kN·m)
    fck: float     # MPa
    altura: float  # cm
    base: float    # cm
    c: float       # cobrimento (cm)
    fit: float     # diâmetro do estribo (cm)
    ca: float      # kgf/mm²
    bitola: float  # bitola das barras longitudinais (mm), também usada em d e d'

    @property
    def fil(self) -> float:
        """Diâmetro das barras longitudinais (cm)."""
        return self.bitola / 10


@dataclass
class ResultadoSecaoViga:
    md: float      # kN·m
    d: float       # cm, até o centro de gravidade das barras tracionadas
    flexao: flexao.ResultadoFlexao
    distribuicao: armadura.DistribuicaoViga
    d_linha: float = 0.0       # do bordo comprimido ao centro de A's (cm)
    n_barras_comp: int = 0     # barras comprimidas, com a mesma bitola, na armadura dupla
    as_max: float = 0.0        # As + A's máximo: 4% de bw·h (cm²)
    d_uma_camada: float = 0.0  # d com todas as barras na primeira camada (cm)

    @property
    def taxa_maxima_ok(self) -> bool:
        return self.flexao.as_adotada + self.flexao.as_comp <= self.as_max


MAX_ITERACOES = 10


def distancia_cg(dados: DadosSecaoViga, dist: armadura.DistribuicaoViga) -> float:
    """acg (cm): da face tracionada ao centro de gravidade das camadas de barras.

    A primeira camada fica a c + φt + φl/2; cada camada seguinte sobe φ + av.
    """
    passo = dados.bitola / 10 + dist.av
    primeira = dados.c + dados.fit + dados.fil / 2
    camadas = dist.barras_em_cada_camada()
    return sum(n * (primeira + i * passo) for i, n in enumerate(camadas)) / sum(camadas)


def dimensionar(dados: DadosSecaoViga) -> ResultadoSecaoViga:
    md = materiais.GAMA_F * abs(dados.mk)
    d_uma_camada = dados.altura - dados.c - dados.fit - dados.fil / 2
    # A's com o mesmo φl, numa camada junto ao bordo comprimido
    d_linha = dados.c + dados.fit + dados.fil / 2
    as_min = flexao.area_aco_minima_secao(dados.base, dados.altura, dados.fck)

    d = d_uma_camada
    for _ in range(MAX_ITERACOES):
        res_flexao = flexao.dimensionar(md, dados.fck, dados.ca, d, dados.base, as_min, d_linha=d_linha)
        distribuicao = armadura.distribuir_barras_viga(
            res_flexao.as_adotada, dados.bitola, dados.base, dados.c, dados.fit
        )
        novo_d = dados.altura - distancia_cg(dados, distribuicao)
        if abs(novo_d - d) < 1e-6:
            break
        d = novo_d
    else:
        raise ValueError("A altura útil não convergiu; confira a seção e as bitolas")
    return ResultadoSecaoViga(
        md=md, d=d, flexao=res_flexao, distribuicao=distribuicao, d_linha=d_linha, d_uma_camada=d_uma_camada,
        n_barras_comp=math.ceil(res_flexao.as_comp / armadura.area_barra(dados.bitola) - 1e-9),
        as_max=flexao.TAXA_MAXIMA * dados.base * dados.altura,
    )
