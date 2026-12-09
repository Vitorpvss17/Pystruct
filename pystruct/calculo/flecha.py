"""Flecha em serviço de seção retangular sem armadura de compressão.

NBR 6118, itens 17.3.1 (momento de fissuração) e 17.3.2 (rigidez equivalente
de Branson e flecha diferida), conforme BASTOS, Lajes de Concreto (2005),
item 3.10, e Vigas de Concreto Armado (2024), cap. 16. Expressões de fct,m e
Eci válidas para fck ≤ 50 MPa. Unidades: cm, kN, kN/cm².
"""
from __future__ import annotations

import math

ES = 21000.0  # módulo de elasticidade do aço (kN/cm²)
ALFA_SECAO_RETANGULAR = 1.5  # α do momento de fissuração
CA_BARRAS_LISAS = 25  # no CA-25 o momento de fissuração cai à metade
TEMPO_FLUENCIA_FINAL = 70  # meses; depois disso ξ(t) = 2
XI_FINAL = 2.0

# αE do módulo de elasticidade conforme o agregado graúdo (NBR 6118, 8.2.8)
AGREGADOS = {"basalto": 1.2, "granito": 1.0, "calcário": 0.9, "arenito": 0.7}


def resistencia_tracao_media(fck: float) -> float:
    """fct,m = 0,3·fck^(2/3), em kN/cm² (fck em MPa)."""
    return 0.3 * fck ** (2 / 3) / 10


def modulo_secante(fck: float, alfa_agregado: float = 1.0) -> float:
    """Ecs = αi·αE·5600·√fck, em kN/cm², com αi = 0,8 + 0,2·fck/80 ≤ 1."""
    alfa_i = min(0.8 + 0.2 * fck / 80, 1.0)
    return alfa_i * alfa_agregado * 5600 * math.sqrt(fck) / 10


def inercia_bruta(b: float, h: float) -> float:
    return b * h ** 3 / 12


def momento_fissuracao(fck: float, b: float, h: float, barras_lisas: bool = False) -> float:
    """Mr = α·fct,m·Ic/yt, em kN·cm, com yt = h/2."""
    mr = ALFA_SECAO_RETANGULAR * resistencia_tracao_media(fck) * inercia_bruta(b, h) / (h / 2)
    return mr / 2 if barras_lisas else mr


def linha_neutra_estadio_ii(
    as_: float, d: float, b: float, razao_modular: float, as_linha: float = 0.0, d_linha: float = 0.0,
) -> float:
    """xII (cm): raiz positiva de x² + 2·αe·(As + A's)/b·x − 2·αe·(As·d + A's·d')/b = 0."""
    k = razao_modular * (as_ + as_linha) / b
    return -k + math.sqrt(k ** 2 + 2 * razao_modular * (as_ * d + as_linha * d_linha) / b)


def inercia_estadio_ii(
    as_: float, d: float, b: float, razao_modular: float, as_linha: float = 0.0, d_linha: float = 0.0,
) -> float:
    """III (cm⁴) da seção fissurada, com a linha neutra no estádio II e A's opcional."""
    x = linha_neutra_estadio_ii(as_, d, b, razao_modular, as_linha, d_linha)
    return b * x ** 3 / 3 + razao_modular * as_ * (d - x) ** 2 + razao_modular * as_linha * (x - d_linha) ** 2


def rigidez_equivalente(ecs: float, ic: float, iii: float, mr: float, ma: float) -> float:
    """(EI)eq de Branson (kN·cm²); Ecs·Ic quando a seção não fissura (Ma ≤ Mr)."""
    if ma <= mr:
        return ecs * ic
    r = (mr / ma) ** 3
    return min(ecs * (r * ic + (1 - r) * iii), ecs * ic)


def coeficiente_tempo(t: float) -> float:
    """ξ(t) da fluência, com t em meses."""
    if t > TEMPO_FLUENCIA_FINAL:
        return XI_FINAL
    return 0.68 * 0.996 ** t * t ** 0.32


def fator_flecha_diferida(t0: float, t: float = math.inf, rho_linha: float = 0.0) -> float:
    """αf = [ξ(t) − ξ(t0)]/(1 + 50·ρ'), com t0 = idade (meses) na aplicação da carga."""
    if t0 < 0 or t < t0:
        raise ValueError("A idade de aplicação da carga deve estar entre zero e o tempo final")
    return (coeficiente_tempo(t) - coeficiente_tempo(t0)) / (1 + 50 * rho_linha)
