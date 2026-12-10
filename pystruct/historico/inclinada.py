"""Histórico da rampa e da escada (lajes inclinadas armadas em uma direção)."""
from __future__ import annotations

import math

from ..calculo import escada, materiais, rampa
from ..calculo.laje_inclinada import DIAMETRO_ESTIMADO, FAIXA, SecaoLaje
from .base import Etapa, Passo, eq, n
from .comum import GF, passo_as_min, passos_armadura_laje, passos_armadura_secundaria, passos_flexao, passos_materiais

GAMA_CONCRETO = n(materiais.PESO_ESPECIFICO_CONCRETO, 0)


def _etapas_secao(md: float, espessura: float, c: float, fck: float, ca: float, bitola: float, bitola_sec: float,
                  res: SecaoLaje) -> list[Etapa]:
    fl = res.flexao
    return [
        Etapa("Materiais", passos_materiais(fck, ca)),
        Etapa("Flexão da faixa de 1 m", [
            eq("Altura útil", "d", "h − c − φ/2", f"{n(espessura, 1)} − {n(c, 2)} − {n(DIAMETRO_ESTIMADO, 1)}/2",
               res.d, "cm", 2, nota="φ estimado em 1 cm antes da escolha da bitola"),
            passo_as_min(FAIXA, espessura, fck),
            *passos_flexao(md, res.d, FAIXA, fl),
        ]),
        Etapa("Armadura principal", passos_armadura_laje(fl.as_adotada, bitola, espessura, res.principal)),
        Etapa("Armadura secundária (distribuição)",
              passos_armadura_secundaria(fl.as_adotada, fl.as_min, bitola_sec, res.secundaria)),
    ]


def historico_rampa(dados: rampa.DadosRampa, res: rampa.ResultadoRampa) -> list[Etapa]:
    alfa = math.radians(res.alfa)
    pp = res.altura_vertical / 100 * materiais.PESO_ESPECIFICO_CONCRETO
    m_carga = res.carga * dados.h ** 2 / 8
    m_extra = 100 * materiais.GAMA_F * (dados.h / 2) ** 2 / dados.h
    return [
        Etapa("Geometria", [
            eq("Inclinação da rampa", "α", "arctg(V / H)", f"arctg({n(dados.v, 3)} / {n(dados.h, 3)})", res.alfa,
               "°", 2),
            eq("Espessura medida na vertical", "hv", "h / cos α", f"{n(dados.espessura, 1)} / cos {n(res.alfa, 2)}°",
               res.altura_vertical, "cm", 2, nota=f"cos α = {n(math.cos(alfa), 4)}"),
        ]),
        Etapa("Cargas e momento", [
            eq("Peso próprio (por m² de projeção horizontal)", "pp", "hv · γconcreto",
               f"{n(res.altura_vertical / 100, 4)} · {GAMA_CONCRETO}", pp, "kN/m²", 3),
            eq("Carga de cálculo", "p", "(pp + revestimento) · γf", f"({n(pp, 3)} + {n(dados.rev, 2)}) · {GF}",
               res.carga, "kN/m²", 3),
            eq("Momento de cálculo (vão biapoiado)", "Md", "p · H² / 8 + 100 · γf · (H/2)² / H",
               f"{n(res.carga, 3)} · {n(dados.h, 3)}² / 8 + 100 · {GF} · ({n(dados.h, 3)}/2)² / {n(dados.h, 3)} "
               f"= {n(m_carga, 3)} + {n(m_extra, 3)}", res.md, "kN·m/m", 3,
               nota="a segunda parcela vem da formulação original do programa e está em revisão (MELHORIAS, item 5)"),
        ]),
        *_etapas_secao(res.md, dados.espessura, dados.c, dados.fck, dados.ca, dados.bitola, dados.bitola_sec, res),
    ]


def historico_escada(dados: escada.DadosEscada, res: escada.ResultadoEscada) -> list[Etapa]:
    alfa = math.radians(res.alfa)
    pp = res.hm / 100 * materiais.PESO_ESPECIFICO_CONCRETO
    sobrecarga = escada.SOBRECARGA_COM_ACESSO if dados.com_acesso else escada.SOBRECARGA_SEM_ACESSO
    return [
        Etapa("Geometria", [
            eq("Inclinação da escada", "α", "arctg(e / s)", f"arctg({n(dados.espelho, 1)} / {n(dados.piso, 1)})",
               res.alfa, "°", 2),
            eq("Espessura medida na vertical", "h1", "h / cos α", f"{n(dados.espessura, 1)} / cos {n(res.alfa, 2)}°",
               res.h1, "cm", 2, nota=f"cos α = {n(math.cos(alfa), 4)}"),
            eq("Espessura média com os degraus", "hm", "h1 + e / 2", f"{n(res.h1, 2)} + {n(dados.espelho, 1)} / 2",
               res.hm, "cm", 2),
        ]),
        Etapa("Cargas e momento", [
            eq("Peso próprio (laje e degraus)", "pp", "hm · γconcreto",
               f"{n(res.hm / 100, 4)} · {GAMA_CONCRETO}", pp, "kN/m²", 3,
               nota="espessura média, como em Melges et al. (1997)"),
            Passo("Sobrecarga", resultado=f"q = {n(sobrecarga, 1)} kN/m² "
                                          + ("(escada com acesso ao público)" if dados.com_acesso
                                             else "(escada sem acesso ao público)"),
                  nota="NBR 6120"),
            eq("Carga de cálculo", "p", "(pp + revestimento + q) · γf",
               f"({n(pp, 3)} + {n(dados.rev, 2)} + {n(sobrecarga, 1)}) · {GF}", res.carga, "kN/m²", 3),
            eq("Momento de cálculo (vão biapoiado)", "Md", "p · l² / 8",
               f"{n(res.carga, 3)} · {n(dados.h, 3)}² / 8", res.md, "kN·m/m", 3),
        ]),
        *_etapas_secao(res.md, dados.espessura, dados.c, dados.fck, dados.ca, dados.bitola, dados.bitola_sec, res),
    ]
