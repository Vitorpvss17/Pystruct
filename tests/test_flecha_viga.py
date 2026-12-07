"""Flecha de viga, validada com BASTOS, Vigas de Concreto Armado (2024)."""
import numpy as np
import pytest

from pystruct.calculo import flecha, flecha_viga, viga_continua

BASALTO = flecha.AGREGADOS["basalto"]


def dados_exemplo_16_12(**alteracoes):
    # 16.12 (p. 58-62): biapoiada de 10 m, 20 × 80, d = 77, C20 com basalto, 4 φ 20 (12,60 cm²),
    # g = q = 10 kN/m, ψ2 = 0,3, t0 = 1 mês, A's desprezada
    base = dict(fck=20, base=20, altura=80, d=77, as_tracao=12.60, alfa_agregado=BASALTO,
                psi2=0.3, fracao_variavel=0.5, idade_carga=1)
    base.update(alteracoes)
    return flecha_viga.DadosFlechaViga(**base)


def test_exemplo_16_12_viga_biapoiada():
    res = flecha_viga.calcular(10, 13.0, 0, 0, 162.50, dados_exemplo_16_12())
    assert res.ecs == pytest.approx(2554.5, rel=0.001)
    assert res.mr == pytest.approx(70.72, rel=0.002)
    assert res.fissurada
    assert res.iii == pytest.approx(383_483, rel=0.002)
    assert res.rigidez == pytest.approx(1_078_538_307, rel=0.002)
    assert res.imediata == pytest.approx(1.57, abs=0.005)
    assert res.posicao == pytest.approx(5.0)
    assert res.fator_diferida == pytest.approx(1.32, abs=0.005)
    assert res.total == pytest.approx(3.64, abs=0.01)
    assert res.limite == pytest.approx(4.0) and res.atende


def test_exemplo_16_12_pela_analise():
    # a mesma viga pela análise com a carga total (20 kN/m) e 50% de carga variável
    analise = viga_continua.analisar([20], [10], 1, 1)
    res = flecha_viga.verificar(analise, 0, dados_exemplo_16_12())
    assert res.fator_qp == pytest.approx(0.65)
    assert res.p_qp == pytest.approx(13.0) and res.ma == pytest.approx(162.5)
    assert res.imediata == pytest.approx(1.57, abs=0.005)


def dados_vs1():
    # 19.8 (p. 87-91): tramo 1 da VS1, 19 × 60, d = 57, C30 com basalto, 4 φ 12,5 (5,00 cm²),
    # porta-estribo 2 φ 10 (A's = 1,60 cm², d' = 3), ψ2 = 0,3, t0 = 5 meses
    return flecha_viga.DadosFlechaViga(
        fck=30, base=19, altura=60, d=57, as_tracao=5.00, as_comp=1.60, d_linha=3.0,
        alfa_agregado=BASALTO, psi2=0.3, fracao_variavel=0.2312, idade_carga=5,
    )


def test_vs1_tramo_1():
    # esforços quase permanentes de Bastos, já com a redistribuição: p = 18,96 kN/m,
    # M(P1) = −9,81 kN·m, M(P2) = −96,45 kN·m, Ma = 73,21 kN·m; vão de 719 cm
    res = flecha_viga.calcular(7.19, 18.96, -9.81, -96.45, 73.21, dados_vs1())
    assert res.ecs == pytest.approx(3221, rel=0.001)
    assert res.mr == pytest.approx(49.59, rel=0.002)
    assert flecha.linha_neutra_estadio_ii(5.0, 57, 19, flecha.ES / res.ecs, 1.6, 3.0) == pytest.approx(12.02, abs=0.01)
    assert res.iii == pytest.approx(77_804, rel=0.001)
    assert res.rigidez == pytest.approx(515_083_780, rel=0.003)  # Bastos arredonda fct,m em 0,29
    # Bastos estima 0,60 cm somando três casos em seções diferentes; o Ftool (exato) dá 0,62 cm
    assert res.imediata == pytest.approx(0.62, abs=0.005)
    assert res.posicao == pytest.approx(0.45 * 7.19, abs=0.05)
    assert res.rho_linha == pytest.approx(0.0014774, rel=0.001)
    assert res.fator_diferida == pytest.approx(0.8195, abs=0.005)  # Bastos lê ξ(5) = 1,12 na tabela; a fórmula dá 1,116
    assert res.limite == pytest.approx(2.876, abs=0.001) and res.atende


def test_linha_elastica_casos_classicos():
    x = np.linspace(0, 500, 101)
    # momento uniforme M num vão biapoiado: y = M·x·(L − x)/(2EI)
    y = flecha_viga.linha_elastica(0, 500, 100, 100, 1e6, x)
    assert y == pytest.approx(100 * x * (500 - x) / 2e6)
    # biengastada com carga uniforme: momentos −pL²/12 e flecha pL⁴/(384EI) no meio
    p, L = 0.2, 500
    y = flecha_viga.linha_elastica(p, L, -p * L ** 2 / 12, -p * L ** 2 / 12, 1e9, np.array([250.0]))
    assert y[0] == pytest.approx(p * L ** 4 / (384 * 1e9))


def test_secao_sem_fissurar_usa_ecs_ic():
    res = flecha_viga.calcular(4, 5, 0, 0, 10, dados_exemplo_16_12())
    assert not res.fissurada
    assert res.rigidez == pytest.approx(res.ecs * res.ic) and res.iii == res.ic


def test_flecha_acima_do_limite():
    res = flecha_viga.calcular(10, 13.0, 0, 0, 162.5, dados_exemplo_16_12(limite_flecha=500))
    assert res.limite == pytest.approx(2.0) and not res.atende


@pytest.mark.parametrize("alteracoes", [dict(as_tracao=0), dict(d=0), dict(d=90), dict(psi2=1.5),
                                         dict(fracao_variavel=-0.1), dict(limite_flecha=0)])
def test_entradas_invalidas(alteracoes):
    with pytest.raises(ValueError):
        flecha_viga.calcular(10, 13.0, 0, 0, 162.5, dados_exemplo_16_12(**alteracoes))


def test_vao_inexistente():
    with pytest.raises(ValueError):
        flecha_viga.verificar(viga_continua.analisar([20], [10], 1, 1), 1, dados_exemplo_16_12())
