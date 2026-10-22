"""Laje maciça retangular com carga uniforme.

Convenção: lx é o menor vão e ly o maior (vãos efetivos, em m). As bordas
`x1` e `x2` são as duas bordas que limitam o vão lx (paralelas a ly); `y1` e
`y2` limitam o vão ly. Momentos (kN·m/m) e reações (kN/m) por metro de largura.

- λ = ly/lx > 2: laje armada em uma direção, calculada como faixa de 1 m no
  vão lx (BASTOS, Lajes de Concreto, 2005, item 3.8.1).
- λ ≤ 2: laje armada em duas direções, pelas tabelas de Bares (tipos 1 a 6,
  item 3.8.2), com interpolação linear em λ. Bordas livres em laje armada em
  duas direções (tipos 7 a 10) ainda não são aceitas.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from . import armadura, flexao, materiais
from .tabelas_bares import COEFICIENTES, LAMBDAS

LIMITE_UMA_DIRECAO = 2.0  # λ acima do qual a laje é armada em uma direção
FAIXA = 100.0  # cm
FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES = 0.67  # NBR 6118, tabela 19.1


class Vinculo(Enum):
    APOIADA = "apoiada"
    ENGASTADA = "engastada"
    LIVRE = "livre"


A, E, L = Vinculo.APOIADA, Vinculo.ENGASTADA, Vinculo.LIVRE

# número de bordas engastadas (em x, em y) → tipo de laje das tabelas de Bares
TIPOS_BARES = {
    (0, 0): "1", (0, 1): "2A", (1, 0): "2B", (1, 1): "3", (0, 2): "4A",
    (2, 0): "4B", (1, 2): "5A", (2, 1): "5B", (2, 2): "6",
}


@dataclass
class DadosLaje:
    lx: float          # vão (m)
    ly: float          # vão (m)
    espessura: float   # h (cm)
    c: float           # cobrimento (cm)
    fck: float         # MPa
    ca: float          # kgf/mm²
    revestimento: float  # carga permanente além do peso próprio (kN/m²)
    acidental: float   # kN/m²
    bitola: float      # mm
    bitola_sec: float  # mm
    x1: Vinculo = A
    x2: Vinculo = A
    y1: Vinculo = A
    y2: Vinculo = A


@dataclass
class EsforcosFaixa:
    """Momentos característicos (kN·m/m) e reações (kN/m) de uma faixa de 1 m."""
    positivo: float
    negativo_1: float  # momento na borda 1 (≤ 0)
    negativo_2: float  # momento na borda 2 (≤ 0)
    reacao_1: float
    reacao_2: float


def esforcos_faixa(p: float, vao: float, borda_1: Vinculo, borda_2: Vinculo) -> EsforcosFaixa:
    """Esforços de uma faixa de 1 m com carga uniforme p (kN/m²) e vão em m."""
    pl, pl2 = p * vao, p * vao ** 2
    match borda_1, borda_2:
        case (Vinculo.APOIADA, Vinculo.APOIADA):
            return EsforcosFaixa(pl2 / 8, 0.0, 0.0, pl / 2, pl / 2)
        case (Vinculo.APOIADA, Vinculo.ENGASTADA):
            return EsforcosFaixa(9 * pl2 / 128, 0.0, -pl2 / 8, 3 * pl / 8, 5 * pl / 8)
        case (Vinculo.ENGASTADA, Vinculo.APOIADA):
            return EsforcosFaixa(9 * pl2 / 128, -pl2 / 8, 0.0, 5 * pl / 8, 3 * pl / 8)
        case (Vinculo.ENGASTADA, Vinculo.ENGASTADA):
            return EsforcosFaixa(pl2 / 24, -pl2 / 12, -pl2 / 12, pl / 2, pl / 2)
        case (Vinculo.ENGASTADA, Vinculo.LIVRE):
            return EsforcosFaixa(0.0, -pl2 / 2, 0.0, pl, 0.0)
        case (Vinculo.LIVRE, Vinculo.ENGASTADA):
            return EsforcosFaixa(0.0, 0.0, -pl2 / 2, 0.0, pl)
    raise ValueError("Vinculação instável: a faixa precisa de um engaste ou de dois apoios")


def tipo_bares(x1: Vinculo, x2: Vinculo, y1: Vinculo, y2: Vinculo) -> str:
    """Tipo da laje nas tabelas de Bares (1 a 6) conforme as bordas engastadas."""
    if L in (x1, x2, y1, y2):
        raise ValueError("Laje armada em duas direções com borda livre ainda não é aceita")
    return TIPOS_BARES[((x1, x2).count(E), (y1, y2).count(E))]


def coeficiente(tipo: str, nome: str, lambda_: float) -> float:
    """Coeficiente da tabela de Bares interpolado linearmente em λ (1 ≤ λ ≤ 2)."""
    valores = COEFICIENTES[tipo][nome]
    if not LAMBDAS[0] <= lambda_ <= LAMBDAS[-1]:
        raise ValueError(f"λ = {lambda_:.2f} fora das tabelas de Bares (1,00 a 2,00)")
    i = min(int((lambda_ - LAMBDAS[0]) / 0.05 + 1e-9), len(LAMBDAS) - 2)
    t = (lambda_ - LAMBDAS[i]) / (LAMBDAS[i + 1] - LAMBDAS[i])
    return valores[i] + t * (valores[i + 1] - valores[i])


@dataclass
class SecaoArmada:
    mk: float  # momento característico (kN·m/m, com sinal)
    md: float  # momento de cálculo (kN·m/m, em módulo)
    as_min: float  # cm²/m
    flexao: flexao.ResultadoFlexao
    armadura: armadura.ArmaduraLaje


@dataclass
class ResultadoLaje:
    lx: float
    ly: float
    x1: Vinculo
    x2: Vinculo
    y1: Vinculo
    y2: Vinculo
    lambda_: float
    tipo: str            # "uma direção" ou o tipo de Bares (1 a 6)
    peso_proprio: float  # kN/m²
    p: float             # carga total característica (kN/m²)
    d: float             # cm
    # momentos característicos (kN·m/m): positivos e negativos nas bordas engastadas
    mx: float
    my: float
    mx_neg: float
    my_neg: float
    reacoes: dict[str, float]  # kN/m em cada borda: "x1", "x2", "y1", "y2"
    positivo_x: SecaoArmada | None
    positivo_y: SecaoArmada | None
    negativo_x: SecaoArmada | None
    negativo_y: SecaoArmada | None
    distribuicao: armadura.ArmaduraLaje | None = None  # só na laje armada em uma direção
    avisos: list[str] = field(default_factory=list)

    @property
    def uma_direcao(self) -> bool:
        return self.lambda_ > LIMITE_UMA_DIRECAO


def _armar(mk: float, dados: DadosLaje, d: float, as_min: float) -> SecaoArmada | None:
    """Dimensiona um momento característico; None quando ele é nulo."""
    if mk == 0:
        return None
    md = materiais.GAMA_F * abs(mk)
    res = flexao.dimensionar(md, dados.fck, dados.ca, d, FAIXA, as_min)
    return SecaoArmada(
        mk, md, as_min, res,
        armadura.armadura_principal_laje(res.as_adotada, dados.bitola, dados.espessura, ajustar_espacamento=True),
    )


def _orientar(dados: DadosLaje) -> tuple[float, float, Vinculo, Vinculo, Vinculo, Vinculo]:
    """Garante lx ≤ ly, trocando também as bordas quando os vãos vêm invertidos."""
    if dados.lx <= dados.ly:
        return dados.lx, dados.ly, dados.x1, dados.x2, dados.y1, dados.y2
    return dados.ly, dados.lx, dados.y1, dados.y2, dados.x1, dados.x2


def dimensionar(dados: DadosLaje) -> ResultadoLaje:
    if min(dados.lx, dados.ly) <= 0:
        raise ValueError("Os vãos da laje devem ser maiores que zero")
    lx, ly, x1, x2, y1, y2 = _orientar(dados)
    lambda_ = ly / lx

    pp = dados.espessura / 100 * materiais.PESO_ESPECIFICO_CONCRETO
    p = pp + dados.revestimento + dados.acidental
    d = dados.espessura - dados.c - dados.bitola / 10 / 2
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira espessura e cobrimento")
    as_min = flexao.area_aco_minima_secao(FAIXA, dados.espessura)
    comum = dict(lx=lx, ly=ly, x1=x1, x2=x2, y1=y1, y2=y2, lambda_=lambda_, peso_proprio=pp, p=p, d=d)

    if lambda_ > LIMITE_UMA_DIRECAO:
        esf = esforcos_faixa(p, lx, x1, x2)
        positivo = _armar(esf.positivo, dados, d, as_min)
        distribuicao = None
        if positivo:
            distribuicao = armadura.armadura_secundaria_laje(
                positivo.flexao.as_adotada, as_min, dados.bitola_sec, ajustar_espacamento=True
            )
        mx_neg = min(esf.negativo_1, esf.negativo_2)
        return ResultadoLaje(
            **comum,
            tipo="uma direção",
            mx=esf.positivo, my=0.0, mx_neg=mx_neg, my_neg=0.0,
            # nas bordas y a carga é desprezada na laje armada em uma direção
            reacoes={"x1": esf.reacao_1, "x2": esf.reacao_2, "y1": 0.0, "y2": 0.0},
            positivo_x=positivo,
            positivo_y=None,
            negativo_x=_armar(mx_neg, dados, d, as_min),
            negativo_y=None,
            distribuicao=distribuicao,
        )

    tipo = tipo_bares(x1, x2, y1, y2)
    tabela = COEFICIENTES[tipo]

    def momento(nome: str) -> float:
        return coeficiente(tipo, nome, lambda_) * p * lx ** 2 / 100 if nome in tabela else 0.0

    def reacao(borda: Vinculo, nome: str) -> float:
        nome = f"{nome}_neg" if borda == E else nome
        return coeficiente(tipo, nome, lambda_) * p * lx / 10

    mx, my = momento("mx"), momento("my")
    mx_neg, my_neg = -momento("mx_neg"), -momento("my_neg")
    as_min_pos = FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES * as_min
    avisos = []
    if tipo == "2A" and 1.75 <= lambda_ <= 1.85:
        avisos.append("µx do tipo 2A entre λ = 1,75 e 1,85 parece ter erro de impressão na fonte")
    if tipo == "5A" and 1.20 < lambda_ < 1.30:
        avisos.append("µ'x do tipo 5A em λ = 1,25 parece ter erro de impressão na fonte")
    return ResultadoLaje(
        **comum,
        tipo=tipo,
        mx=mx, my=my, mx_neg=mx_neg, my_neg=my_neg,
        reacoes={"x1": reacao(x1, "vx"), "x2": reacao(x2, "vx"), "y1": reacao(y1, "vy"), "y2": reacao(y2, "vy")},
        positivo_x=_armar(mx, dados, d, as_min_pos),
        positivo_y=_armar(my, dados, d, as_min_pos),
        negativo_x=_armar(mx_neg, dados, d, as_min),
        negativo_y=_armar(my_neg, dados, d, as_min),
        avisos=avisos,
    )
