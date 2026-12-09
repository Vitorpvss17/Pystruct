import math

import pytest

from pystruct.calculo import armadura, flexao, materiais


def test_resistencias_de_calculo():
    assert materiais.fcd(25) == pytest.approx(25 / 1.4 / 10)
    assert materiais.fyd(50) == pytest.approx(50 / 1.15)


def test_linha_neutra_satisfaz_equilibrio():
    md, fcd, d, bw = 30.0, materiais.fcd(25), 45.0, 20.0
    x = flexao.linha_neutra(md, fcd, d, bw)
    # Md = 0,68·fcd·bw·x·(d − 0,4x)
    assert 0.68 * fcd * bw * x * (d - 0.4 * x) == pytest.approx(md * 100)
    assert 0 < x < d


def test_linha_neutra_sem_solucao():
    with pytest.raises(ValueError):
        flexao.linha_neutra(md=10_000, fcd=1.0, d=10, bw=10)


def test_dimensionar():
    res = flexao.dimensionar(md=30, fck=25, ca=50, d=45, bw=20, as_min=1.5)
    assert res.ductil == (res.x / 45 < 0.45)
    assert res.as_calc == pytest.approx(30 * 100 / (res.fyd * (45 - 0.4 * res.x)))
    assert res.as_min == 1.5
    assert res.as_adotada == pytest.approx(max(res.as_calc, 1.5))


@pytest.mark.parametrize("fck, taxa", [(15, 0.150), (20, 0.150), (30, 0.150), (35, 0.164), (50, 0.208),
                                       (37.5, (0.164 + 0.179) / 2), (90, 0.256)])
def test_taxa_armadura_minima_tabela_17_3(fck, taxa):
    assert flexao.taxa_armadura_minima(fck) == pytest.approx(taxa / 100)


def test_taxa_armadura_minima_acima_de_c90():
    with pytest.raises(ValueError):
        flexao.taxa_armadura_minima(95)


def test_armadura_minima_secao():
    assert flexao.area_aco_minima_secao(20, 50, 25) == pytest.approx(0.0015 * 20 * 50)
    assert flexao.area_aco_minima_secao(20, 50, 40) == pytest.approx(0.00179 * 20 * 50)


def test_area_barra():
    assert armadura.area_barra(10) == pytest.approx(math.pi * 1 ** 2 / 4)


def test_armadura_principal_laje():
    arm = armadura.armadura_principal_laje(as_=4.0, bitola_mm=8, espessura=12)
    assert arm.n_barras == math.ceil(4.0 / armadura.area_barra(8))
    assert arm.espacamento == pytest.approx(100 / arm.n_barras)
    assert arm.permitido


def test_armadura_principal_laje_espacamento_excessivo():
    arm = armadura.armadura_principal_laje(as_=0.5, bitola_mm=10, espessura=12)
    assert not arm.permitido


def test_armadura_secundaria_usa_minimo_absoluto():
    arm = armadura.armadura_secundaria_laje(as_principal=1.0, as_min=0.5, bitola_mm=5)
    assert arm.n_barras == math.ceil(0.9 / armadura.area_barra(5))


# armadura dupla: bw = 20, d = 45, C25, CA-50 → Mlim = 0,68·fcd·bw·0,45d·(d − 0,18d) ≈ 181,5 kN·m
DUPLA = dict(fck=25, ca=50, d=45, bw=20, as_min=0)


def test_momento_limite():
    fcd = materiais.fcd(25)
    x = 0.45 * 45
    assert flexao.momento_limite(fcd, 45, 20) == pytest.approx(0.68 * fcd * 20 * x * (45 - 0.4 * x) / 100)


def test_abaixo_do_limite_nao_usa_armadura_dupla():
    com = flexao.dimensionar(md=150, d_linha=4, **DUPLA)
    sem = flexao.dimensionar(md=150, **DUPLA)
    assert not com.armadura_dupla and com.as_comp == 0
    assert com.as_calc == pytest.approx(sem.as_calc)


def test_armadura_dupla_com_aco_comprimido_escoando():
    res = flexao.dimensionar(md=250, d_linha=4, **DUPLA)
    fcd, fyd = materiais.fcd(25), materiais.fyd(50)
    x = 0.45 * 45
    assert res.armadura_dupla and res.ductil and res.x == pytest.approx(x)
    # ε's = 0,0035·(x − d')/x = 0,00281 > εyd = 0,00207: A's trabalha com fyd
    assert res.tensao_comp == pytest.approx(fyd)
    m2 = (250 - res.momento_limite) * 100
    assert res.as_comp == pytest.approx(m2 / (fyd * 41))
    # equilíbrio de forças e de momentos em relação a As
    rcc = 0.68 * fcd * 20 * x
    assert rcc + res.as_comp * res.tensao_comp == pytest.approx(res.as_calc * fyd)
    assert rcc * (45 - 0.4 * x) + res.as_comp * res.tensao_comp * 41 == pytest.approx(250 * 100)
    # valores à mão: Mlim = 181,5 kN·m, As = 15,15 cm², A's = 3,84 cm²
    assert res.momento_limite == pytest.approx(181.5, abs=0.1)
    assert res.as_calc == pytest.approx(15.15, abs=0.01)
    assert res.as_comp == pytest.approx(3.84, abs=0.01)


def test_armadura_dupla_com_aco_comprimido_sem_escoar():
    # d' = 10: ε's = 0,0035·(20,25 − 10)/20,25 = 0,00177 < εyd → σ's = Es·ε's
    res = flexao.dimensionar(md=250, d_linha=10, **DUPLA)
    x = 0.45 * 45
    assert res.tensao_comp == pytest.approx(21000 * 0.0035 * (x - 10) / x)
    assert res.tensao_comp < materiais.fyd(50)
    fcd, fyd = materiais.fcd(25), materiais.fyd(50)
    assert 0.68 * fcd * 20 * x + res.as_comp * res.tensao_comp == pytest.approx(res.as_calc * fyd)


def test_armadura_dupla_resolve_momento_que_a_secao_simples_nao_resiste():
    with pytest.raises(ValueError):
        flexao.dimensionar(md=500, **DUPLA)
    assert flexao.dimensionar(md=500, d_linha=4, **DUPLA).armadura_dupla


def test_armadura_dupla_d_linha_invalido():
    with pytest.raises(ValueError):
        flexao.dimensionar(md=250, d_linha=25, **DUPLA)  # além de 0,45d = 20,25
