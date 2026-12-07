"""Flecha de um vão de viga contínua de seção retangular.

Conforme BASTOS, Vigas de Concreto Armado (2024), cap. 16 e item 19.8:
- combinação quase permanente (g + ψ2·q) para Ma e para a flecha; como a
  análise só tem a carga total, a parcela variável entra como fração da carga,
  a mesma em todos os vãos, e os esforços quase permanentes são os da análise
  multiplicados por 1 − (1 − ψ2)·fração (análise linear);
- rigidez equivalente de Branson com o momento positivo do vão (Ma), As das
  barras adotadas e A's (armadura dupla ou porta-estribo) no estádio II;
- flecha diferida pelo fator αf = [ξ(t) − ξ(t0)]/(1 + 50·ρ').

A flecha imediata é a da linha elástica do vão com EI constante, carga
uniforme e os momentos dos apoios (superposição exata, com o máximo procurado
ao longo do vão). Bastos soma três casos calculados em seções diferentes, uma
estimativa: na VS1 dá 0,60 cm, contra 0,62 cm aqui e no Ftool.
Unidades de entrada: m, kN/m e kN·m; seção em cm.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import flecha
from .viga_continua import ResultadoViga

PONTOS = 401
FCK_MAX = 50  # MPa; fct,m e Ecs têm outras expressões acima disso


@dataclass
class DadosFlechaViga:
    fck: float               # MPa
    base: float              # cm
    altura: float            # cm
    d: float                 # cm
    as_tracao: float         # área das barras adotadas no vão (cm²)
    as_comp: float = 0.0     # A's: armadura dupla ou porta-estribo (cm²)
    d_linha: float = 0.0     # cm
    ca: float = 50           # categoria do aço (CA-25 tem barras lisas)
    alfa_agregado: float = 1.0
    psi2: float = 0.3
    fracao_variavel: float = 0.0  # parcela variável da carga total (0 a 1)
    idade_carga: float = 1.0      # t0, meses
    limite_flecha: float = 250    # vão/limite


@dataclass
class ResultadoFlechaViga:
    fator_qp: float          # esforços quase permanentes / esforços da análise
    p_qp: float              # carga quase permanente (kN/m)
    m_esq: float             # momentos quase permanentes nos apoios (kN·m)
    m_dir: float
    ecs: float               # kN/cm²
    ic: float                # cm⁴
    mr: float                # momento de fissuração (kN·m)
    ma: float                # momento positivo quase permanente do vão (kN·m)
    iii: float               # cm⁴; igual a Ic quando a seção não fissura
    rigidez: float           # (EI)eq (kN·cm²)
    imediata: float          # cm
    posicao: float           # posição da flecha máxima a partir do apoio esquerdo (m)
    rho_linha: float
    fator_diferida: float    # αf
    vao: float               # cm
    limite: float            # cm
    avisos: list[str]

    @property
    def fissurada(self) -> bool:
        return self.ma > self.mr

    @property
    def total(self) -> float:
        return self.imediata * (1 + self.fator_diferida)

    @property
    def atende(self) -> bool:
        return self.total <= self.limite


def linha_elastica(p: float, L: float, m_esq: float, m_dir: float, ei: float, x: np.ndarray) -> np.ndarray:
    """Deslocamento para baixo (cm) de vão biapoiado com carga p e momentos nos apoios.

    p em kN/cm, L e x em cm, momentos fletores em kN·cm (negativo traciona em cima), EI em kN·cm².
    """
    return (
        p * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / 24
        + m_esq * x * (L - x) * (2 * L - x) / (6 * L)
        + m_dir * x * (L ** 2 - x ** 2) / (6 * L)
    ) / ei


def calcular(
    vao: float, p_qp: float, m_esq: float, m_dir: float, ma: float, dados: DadosFlechaViga,
    fator_qp: float = 1.0,
) -> ResultadoFlechaViga:
    """Flecha de um vão (m) com os esforços já na combinação quase permanente (kN/m e kN·m)."""
    if vao <= 0:
        raise ValueError("O vão deve ser positivo")
    if dados.as_tracao <= 0:
        raise ValueError("A flecha precisa da armadura tracionada do vão")
    if dados.d <= 0 or dados.d >= dados.altura:
        raise ValueError("A altura útil d deve estar entre zero e a altura")
    if not 0 <= dados.psi2 <= 1 or not 0 <= dados.fracao_variavel <= 1:
        raise ValueError("ψ2 e a parcela variável devem estar entre 0 e 100%")
    if dados.limite_flecha <= 0:
        raise ValueError("O limite da flecha (vão/limite) deve ser maior que zero")

    ecs = flecha.modulo_secante(dados.fck, dados.alfa_agregado)
    ic = flecha.inercia_bruta(dados.base, dados.altura)
    mr = flecha.momento_fissuracao(dados.fck, dados.base, dados.altura, dados.ca == flecha.CA_BARRAS_LISAS)
    ma_cm = abs(ma) * 100
    razao = flecha.ES / ecs
    iii = flecha.inercia_estadio_ii(dados.as_tracao, dados.d, dados.base, razao, dados.as_comp, dados.d_linha)
    rigidez = flecha.rigidez_equivalente(ecs, ic, iii, mr, ma_cm)

    l_cm = vao * 100
    x = np.linspace(0, l_cm, PONTOS)
    y = linha_elastica(p_qp / 100, l_cm, m_esq * 100, m_dir * 100, rigidez, x)
    k = int(np.argmax(y))
    rho_linha = dados.as_comp / (dados.base * dados.d)
    avisos = []
    if dados.fck > FCK_MAX:
        avisos.append("A flecha usa as expressões de fct,m e Ecs para fck ≤ 50 MPa")
    return ResultadoFlechaViga(
        fator_qp=fator_qp,
        p_qp=p_qp,
        m_esq=m_esq,
        m_dir=m_dir,
        ecs=ecs,
        ic=ic,
        mr=mr / 100,
        ma=abs(ma),
        iii=iii if ma_cm > mr else ic,
        rigidez=rigidez,
        imediata=max(float(y[k]), 0.0),
        posicao=float(x[k]) / 100,
        rho_linha=rho_linha,
        fator_diferida=flecha.fator_flecha_diferida(dados.idade_carga, rho_linha=rho_linha),
        vao=l_cm,
        limite=l_cm / dados.limite_flecha,
        avisos=avisos,
    )


def verificar(res: ResultadoViga, vao: int, dados: DadosFlechaViga) -> ResultadoFlechaViga:
    """Flecha do vão `vao` (0 = primeiro) a partir da análise feita com a carga total."""
    if not 0 <= vao < res.n_vaos:
        raise ValueError("Vão inexistente na análise")
    if not 0 <= dados.psi2 <= 1 or not 0 <= dados.fracao_variavel <= 1:
        raise ValueError("ψ2 e a parcela variável devem estar entre 0 e 100%")
    fator = 1 - (1 - dados.psi2) * dados.fracao_variavel
    return calcular(
        res.L[vao], fator * res.q[vao], fator * res.momentos_apoio[vao], fator * res.momentos_apoio[vao + 1],
        fator * res.momentos_positivos[vao], dados, fator_qp=fator,
    )
