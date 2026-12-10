"""Referências usadas no Pystruct, no formato da ABNT NBR 6023:2018.

Uma fonte só para a aba "Referências" e para a memória de cálculo de cada tela.
O título vai em negrito (destaque da NBR 6023); `Referencia.partes` devolve o texto
em três pedaços (antes, título, depois) para a tela, e `texto` o texto corrido.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Referencia:
    chave: str
    autoria: str
    titulo: str       # em negrito
    resto: str        # subtítulo, edição, local, editora, data e notas
    uso: str          # onde o Pystruct usa a obra
    abas: tuple[str, ...] = ()

    @property
    def partes(self) -> tuple[str, str, str]:
        return f"{self.autoria}. ", self.titulo, self.resto

    @property
    def texto(self) -> str:
        return "".join(self.partes)


REFERENCIAS = [
    Referencia(
        "nbr6118", "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS", "NBR 6118",
        ": projeto de estruturas de concreto: procedimento. Rio de Janeiro: ABNT, 2014.",
        "Materiais, combinações, flexão, armaduras mínimas e máximas, ancoragem, força cortante "
        "(Modelos I e II), flecha e detalhamento.",
        ("Rampa", "Escada", "Viga", "Laje", "Pavimento"),
    ),
    Referencia(
        "nbr6120", "ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS", "NBR 6120",
        ": cargas para o cálculo de estruturas de edificações. Rio de Janeiro: ABNT, 1980.",
        "Carga linear de 2 kN/m na borda livre do balanço.",
        ("Laje", "Pavimento"),
    ),
    Referencia(
        "cortante", "BASTOS, Paulo Sérgio dos Santos",
        "Dimensionamento de vigas de concreto armado à força cortante",
        ". Bauru: UNESP, 2025. Notas de aula da disciplina 2123 - Estruturas de Concreto II.",
        "Estribos nos Modelos I e II e redução do cortante junto aos apoios (validação).",
        ("Viga",),
    ),
    Referencia(
        "flexao2015", "BASTOS, Paulo Sérgio dos Santos", "Flexão normal simples",
        ": vigas. Bauru: UNESP, 2015. Notas de aula da disciplina 2117 - Estruturas de Concreto I.",
        "Flexão simples das lajes inclinadas (rampa e escada).",
        ("Rampa", "Escada"),
    ),
    Referencia(
        "flexao2023", "BASTOS, Paulo Sérgio dos Santos", "Flexão normal simples",
        ": vigas. Bauru: UNESP, 2023. Notas de aula da disciplina 2117 - Estruturas de Concreto I.",
        "Armadura dupla (validação com o item 8.3).",
        ("Viga",),
    ),
    Referencia(
        "lajes", "BASTOS, Paulo Sérgio dos Santos", "Lajes de concreto",
        ". Bauru: UNESP, 2005. Notas de aula da disciplina 1288 - Estruturas de Concreto I.",
        "Cargas, tabelas de Bares (adaptadas por Pinheiro) e de Rocha e Hahn (borda livre), flecha, "
        "compatibilização dos momentos e detalhamento da armação; exemplo 3.18 usado na validação.",
        ("Laje", "Pavimento"),
    ),
    Referencia(
        "vigas", "BASTOS, Paulo Sérgio dos Santos", "Vigas de concreto armado",
        ": dimensionamento, flecha e fissuração. Bauru: UNESP, 2024. "
        "Notas de aula da disciplina 2123 - Estruturas de Concreto II.",
        "Dimensionamento à flexão, camadas de barras, estribos e flecha da viga (validação).",
        ("Viga",),
    ),
    Referencia(
        "carvalho", "CARVALHO, Roberto Chust; FIGUEIREDO FILHO, Jasson Rodrigues de",
        "Cálculo e detalhamento de estruturas usuais de concreto armado",
        ": segundo a NBR 6118:2014. 4. ed. São Carlos: EdUFSCar, 2014.",
        "Armadura dupla (validação independente).",
        ("Viga",),
    ),
    Referencia(
        "gelain", "GELAIN, Giovani Andreazza",
        "Escadas de concreto armado",
        ": estudo comparativo do consumo de aço e concreto em função das condições de apoio. 2016. "
        "Trabalho de Diplomação (Graduação em Engenharia Civil) - Escola de Engenharia, "
        "Universidade Federal do Rio Grande do Sul, Porto Alegre, 2016.",
        "Geometria e cálculo da escada longitudinal (validação).",
        ("Escada",),
    ),
    Referencia(
        "melges", "MELGES, José Luiz Pinheiro; PINHEIRO, Libânio Miranda; GIONGO, José Samuel",
        "Concreto armado", ": escadas. São Carlos: EESC-USP, 1997.",
        "Geometria e cargas da escada (validação).",
        ("Escada",),
    ),
    Referencia(
        "pinheiro", "PINHEIRO, Libânio Miranda", "Fundamentos do concreto e projeto de edifícios",
        ". São Carlos: EESC-USP, 2007.",
        "Conferência das tabelas de lajes (mesma origem das de Bastos).",
        ("Laje",),
    ),
]

POR_CHAVE = {r.chave: r for r in REFERENCIAS}

NOTA_APUD = (
    "As tabelas de Bares (1972), de Rocha (1987) e de Hahn (1966) foram usadas como publicadas em "
    "Bastos (2005), tabelas A-1 a A-10 e A-21 a A-27; no texto do TCC, cite-as como "
    "\"BARES, 1972 apud BASTOS, 2005\"."
)


def da_aba(aba: str) -> list[Referencia]:
    """Referências usadas numa aba, na ordem alfabética da lista."""
    return [r for r in REFERENCIAS if aba in r.abas]


def textos(*chaves: str) -> tuple[str, ...]:
    return tuple(POR_CHAVE[c].texto for c in chaves)


def lista_completa() -> str:
    """Lista para copiar no TCC: uma referência por parágrafo, separadas por uma linha em branco."""
    return "\n\n".join(r.texto for r in REFERENCIAS)
