"""Flecha das lajes, validada com Bastos, Lajes de Concreto (2005), item 3.18.6.

Bastos (2005) usa o Ecs da NBR 6118:2003 (0,85·5600·√fck = 2380 kN/cm² no C25);
o Pystruct usa o da NBR 6118:2014 (αi·αE·5600·√fck = 2415 kN/cm²), como Bastos,
Vigas (2024). Nos testes da laje inteira a diferença (1,5%) fica na tolerância.
"""
import pytest

from pystruct.calculo import flecha, laje
from pystruct.calculo.laje import A, E, L

ECS_NBR_2003_C25 = 2380.0  # kN/cm², Bastos (2005), p. 66


def test_resistencia_tracao_e_modulo():
    assert flecha.resistencia_tracao_media(25) == pytest.approx(0.2565, abs=1e-4)  # p. 63
    assert flecha.modulo_secante(25) == pytest.approx(0.8625 * 28000 / 10)
    # Bastos, Vigas (2024), p. 112: C30 com basalto, Ecs = 3221 kN/cm²
    assert flecha.modulo_secante(30, flecha.AGREGADOS["basalto"]) == pytest.approx(3221, abs=1)
    assert flecha.modulo_secante(90) == pytest.approx(5600 * 90 ** 0.5 / 10)  # αi ≤ 1


@pytest.mark.parametrize("h, mr", [(7, 314), (8, 410), (9, 519), (10, 641), (12, 923), (13, 1083)])
def test_momento_fissuracao_tabela_19(h, mr):
    assert flecha.momento_fissuracao(25, 100, h) == pytest.approx(mr, abs=1)


def test_momento_fissuracao_cai_a_metade_com_barras_lisas():
    assert flecha.momento_fissuracao(25, 100, 10, barras_lisas=True) == pytest.approx(641 / 2, abs=1)


def test_balanco_l1_estadio_ii():
    # 3.18.6.2 (pp. 65-67): h = 10, d = 8, φ8 c/ 8 (As = 6,25 cm²/m), Ma = 818 kN·cm
    ic = flecha.inercia_bruta(100, 10)
    razao = flecha.ES / ECS_NBR_2003_C25
    assert razao == pytest.approx(8.82, abs=0.01)
    assert flecha.linha_neutra_estadio_ii(6.25, 8, 100, razao) == pytest.approx(2.47, abs=0.01)
    iii = flecha.inercia_estadio_ii(6.25, 8, 100, razao)
    assert iii == pytest.approx(2188, abs=1)
    ei = flecha.rigidez_equivalente(ECS_NBR_2003_C25, ic, iii, 641, 818)
    assert ei == pytest.approx(12_244_853, rel=1e-3)
    ai = 1 / 8 * 0.0496 * 163 ** 4 / ei
    assert ai == pytest.approx(0.36, abs=0.005)
    assert ai * (1 + flecha.fator_flecha_diferida(1)) == pytest.approx(0.83, abs=0.01)


def test_rigidez_sem_fissura_e_limitada_a_ecs_ic():
    assert flecha.rigidez_equivalente(2380, 8333, 2188, 641, 500) == 2380 * 8333
    assert flecha.rigidez_equivalente(2380, 8333, 9000, 641, 818) == 2380 * 8333


@pytest.mark.parametrize("t, xi", [(0, 0), (0.5, 0.54), (1, 0.68), (2, 0.84), (3, 0.95), (4, 1.04),
                                   (5, 1.12), (10, 1.36), (20, 1.64), (40, 1.89), (71, 2)])
def test_coeficiente_tempo_tabela_3(t, xi):
    assert flecha.coeficiente_tempo(t) == pytest.approx(xi, abs=0.01)


def test_fator_flecha_diferida():
    assert flecha.fator_flecha_diferida(1) == pytest.approx(1.32, abs=0.01)  # p. 65
    assert flecha.fator_flecha_diferida(1, rho_linha=0.01) == pytest.approx(1.32 / 1.5, abs=0.01)
    with pytest.raises(ValueError):
        flecha.fator_flecha_diferida(-1)


# Tabela 19 (p. 63), lajes armadas em duas direções: (laje, tipo, λ da linha usada,
# lx cm, p = g + ψ2·q kN/m², α, EI kN·cm², ai cm, at cm)
TABELA_19 = [
    ("L2", "3", 1.05, 586, 4.82, 2.72, 34_272_000, 0.38, 0.87),
    ("L3", "3", 1.10, 586, 5.53, 2.96, 43_573_833, 0.37, 0.86),
    ("L5", "6", 1.00, 486, 5.85, 1.49, 19_833_333, 0.20, 0.47),
    ("L6", "6", 1.90, 256, 5.19, 2.90, 10_154_667, 0.05, 0.12),
    ("L7", "5A", 1.25, 386, 5.08, 3.00, 19_833_333, 0.14, 0.33),
    ("L8", "5A", 1.70, 286, 4.83, 4.59, 14_458_500, 0.09, 0.20),
    ("L9", "5B", 1.10, 256, 7.06, 2.08, 6_802_833, 0.08, 0.18),
    ("L10", "3", 1.35, 286, 3.86, 3.99, 14_458_500, 0.06, 0.14),
]


@pytest.mark.parametrize("nome, tipo, lambda_, lx, p, alfa, ei, ai, at", TABELA_19,
                         ids=[caso[0] for caso in TABELA_19])
def test_bastos_tabela_19_duas_direcoes(nome, tipo, lambda_, lx, p, alfa, ei, ai, at):
    assert laje.coeficiente(tipo, "alfa", lambda_) == pytest.approx(alfa)
    imediata = alfa / 12 * p / 10_000 * lx ** 4 / ei  # eq. 42
    assert imediata == pytest.approx(ai, abs=0.006)
    assert imediata * (1 + flecha.fator_flecha_diferida(1)) == pytest.approx(at, abs=0.011)


def dados(**alteracoes):
    base = dict(lx=5.86, ly=5.86 * 1.05, espessura=12, c=2.0, fck=25, ca=50, revestimento=1.37,
                acidental=1.5, bitola=8, bitola_sec=5, x1=E, y1=E)
    base.update(alteracoes)
    return laje.DadosLaje(**base)


def test_bastos_laje_l2_inteira():
    # 3.18.6.1 (pp. 63-65): tipo 3, g = 4,37, q = 1,5, ψ2 = 0,3; com λ = 1,05, a linha que o autor usa
    f = laje.dimensionar(dados()).flecha
    assert f.p_quase_permanente == pytest.approx(4.82)
    assert f.mr == pytest.approx(9.234, abs=0.01)
    assert not f.fissurada  # Bastos: Ma = 7,43 kN·m (compatibilizado) < Mr; aqui Ma = mx sem compatibilizar
    assert f.alfa == pytest.approx(2.72)
    assert f.rigidez == pytest.approx(f.ecs * 14_400)
    assert f.imediata == pytest.approx(0.38, rel=0.03)
    assert f.total == pytest.approx(0.88, rel=0.03)
    assert f.limite == pytest.approx(586 / 250)
    assert f.atende


def test_bastos_laje_l4_uma_direcao():
    # 3.18.6.3 (pp. 67-68): apoiada-engastada, lx = 2,86 m, h = 9, g = 5,06, q = 2,0, ψ2 = 0,3
    f = laje.dimensionar(dados(lx=2.86, ly=6.0, espessura=9, revestimento=2.81, acidental=2.0,
                               x1=A, x2=E, y1=A)).flecha
    assert f.alfa is None
    assert f.mr == pytest.approx(5.19, abs=0.01)
    assert f.ma == pytest.approx(7.06 * 2.86 ** 2 / 14.22, rel=0.01)  # Bastos: 4,11 kN·m
    assert not f.fissurada
    assert f.imediata == pytest.approx(0.14, abs=0.01)
    assert f.total == pytest.approx(0.32, rel=0.03)


def test_bastos_laje_l1_balanco():
    # 3.18.6.2: balanço de 1,63 m, h = 10, d = 8, ψ2 = 0,4. Bastos adota φ8 c/ 8 (6,25 cm²/m);
    # o Pystruct arma o As calculado (≈ 5 cm²/m), então a laje fissurada fica um pouco mais flexível
    f = laje.dimensionar(dados(lx=1.63, ly=6.0, espessura=10, c=1.6, revestimento=1.66, acidental=2.0,
                               psi2=0.4, x1=E, x2=L, y1=A)).flecha
    assert f.ma == pytest.approx(8.18, abs=0.01)
    assert f.fissurada
    assert f.p_quase_permanente == pytest.approx(4.96)
    assert f.ecs * flecha.inercia_estadio_ii(5.0, 8, 100, 8.7) < f.rigidez < 12_244_853 * f.ecs / 2380
    assert 0.83 < f.total < 1.0
    assert f.vao == pytest.approx(2 * 163) and f.limite == pytest.approx(1.304, abs=0.001)


def test_laje_esbelta_nao_atende_a_flecha():
    f = laje.dimensionar(dados(lx=4.0, ly=12.0, espessura=8, acidental=2.0, x1=A, y1=A)).flecha
    assert f.fissurada and not f.atende


def test_limite_e_psi2_da_flecha():
    assert laje.dimensionar(dados(limite_flecha=500)).flecha.limite == pytest.approx(586 / 500)
    with pytest.raises(ValueError, match="ψ2"):
        laje.dimensionar(dados(psi2=1.5))


def test_aviso_de_fck_acima_de_50():
    assert any("fck ≤ 50" in aviso for aviso in laje.dimensionar(dados(fck=60)).avisos)
