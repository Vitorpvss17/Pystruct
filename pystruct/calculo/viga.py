"""Dimensionamento da seção transversal de viga à flexão."""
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
    fil: float     # diâmetro da armadura longitudinal (cm)
    fit: float     # diâmetro do estribo (cm)
    ca: float      # kgf/mm²
    bitola: float  # bitola escolhida para as barras (mm)


@dataclass
class ResultadoSecaoViga:
    md: float      # kN·m
    d: float       # cm
    flexao: flexao.ResultadoFlexao
    distribuicao: armadura.DistribuicaoViga
    d_linha: float = 0.0       # do bordo comprimido ao centro de A's (cm)
    n_barras_comp: int = 0     # barras comprimidas, com a mesma bitola, na armadura dupla
    as_max: float = 0.0        # As + A's máximo: 4% de bw·h (cm²)

    @property
    def taxa_maxima_ok(self) -> bool:
        return self.flexao.as_adotada + self.flexao.as_comp <= self.as_max


def dimensionar(dados: DadosSecaoViga) -> ResultadoSecaoViga:
    md = materiais.GAMA_F * abs(dados.mk)
    d = dados.altura - dados.c - dados.fit - dados.fil / 2
    # A's com o mesmo φl, numa camada junto ao bordo comprimido
    d_linha = dados.c + dados.fit + dados.fil / 2
    as_min = flexao.area_aco_minima_secao(dados.base, dados.altura, dados.fck)
    res_flexao = flexao.dimensionar(md, dados.fck, dados.ca, d, dados.base, as_min, d_linha=d_linha)
    distribuicao = armadura.distribuir_barras_viga(
        res_flexao.as_adotada, dados.bitola, dados.base, dados.c, dados.fit
    )
    return ResultadoSecaoViga(
        md=md, d=d, flexao=res_flexao, distribuicao=distribuicao, d_linha=d_linha,
        n_barras_comp=math.ceil(res_flexao.as_comp / armadura.area_barra(dados.bitola) - 1e-9),
        as_max=flexao.TAXA_MAXIMA * dados.base * dados.altura,
    )
