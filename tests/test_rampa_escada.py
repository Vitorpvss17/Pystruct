import math

import pytest

from pystruct.calculo import escada, rampa


def dados_rampa(**alteracoes):
    base = dict(v=0.3, h=1.2, espessura=20, c=2.5, ca=50, fck=25, rev=1.0, bitola=10, bitola_sec=6.3)
    base.update(alteracoes)
    return rampa.DadosRampa(**base)


def test_rampa_angulo_e_altura_vertical():
    res = rampa.dimensionar(dados_rampa())
    alfa = math.atan(0.3 / 1.2)
    assert res.alfa == pytest.approx(math.degrees(alfa))
    # o cosseno deve ser calculado em radianos
    assert res.altura_vertical == pytest.approx(20 / math.cos(alfa))


def test_rampa_momento():
    res = rampa.dimensionar(dados_rampa())
    carga = (res.altura_vertical / 100 * 25 + 1.0) * 1.4
    assert res.carga == pytest.approx(carga)
    assert res.md == pytest.approx(carga * 1.2 ** 2 / 8 + 100 * 1.4 * 0.6 ** 2 / 1.2)


def test_rampa_altura_util_sai_da_espessura():
    res = rampa.dimensionar(dados_rampa())
    # d = h − c − φ/2, com h medido perpendicular ao plano (não a espessura na vertical)
    assert res.d == pytest.approx(20 - 2.5 - 0.5)
    assert res.altura_vertical > 20


def test_rampa_horizontal_zero():
    with pytest.raises(ValueError):
        rampa.dimensionar(dados_rampa(h=0))


def test_rampa_usa_bitola_secundaria_informada():
    a = rampa.dimensionar(dados_rampa(bitola_sec=5))
    b = rampa.dimensionar(dados_rampa(bitola_sec=8))
    assert a.secundaria.n_barras > b.secundaria.n_barras


def dados_escada(**alteracoes):
    base = dict(h=3.0, espelho=17.5, piso=28, espessura=10, c=2.5, ca=50, fck=25,
                rev=1.0, com_acesso=True, bitola=10, bitola_sec=6.3)
    base.update(alteracoes)
    return escada.DadosEscada(**base)


def test_escada_geometria():
    res = escada.dimensionar(dados_escada())
    alfa = math.atan(17.5 / 28)
    assert res.alfa == pytest.approx(math.degrees(alfa))
    assert res.h1 == pytest.approx(10 / math.cos(alfa))
    assert res.hm == pytest.approx(res.h1 + 17.5 / 2)
    # d sai da laje h, sem os degraus
    assert res.d == pytest.approx(10 - 2.5 - 0.5)


def test_escada_peso_proprio_e_armadura_minima():
    res = escada.dimensionar(dados_escada())
    assert res.carga == pytest.approx((res.hm / 100 * 25 + 1.0 + 3.0) * 1.4)
    # NBR 6118: 0,15% de bw·h, com bw = 100 cm
    assert res.flexao.as_min == pytest.approx(0.0015 * 100 * 10)


def test_escada_sobrecarga_de_acesso():
    com = escada.dimensionar(dados_escada(com_acesso=True))
    sem = escada.dimensionar(dados_escada(com_acesso=False))
    assert com.carga - sem.carga == pytest.approx(0.5 * 1.4)
    assert com.md == pytest.approx(com.carga * 9 / 8)


def test_rampa_adota_as_min_e_as_barras_respeitam():
    # laje grossa e vão curto: As calculado < As,mín, que passa a governar
    res = rampa.dimensionar(dados_rampa(v=0.1, h=0.5, espessura=60))
    assert res.flexao.as_calc < res.flexao.as_min == pytest.approx(0.0015 * 100 * 60)
    assert res.flexao.as_adotada == res.flexao.as_min
    assert res.principal.n_barras * math.pi * 1.0 ** 2 / 4 >= res.flexao.as_min
    assert res.secundaria.n_barras * math.pi * 0.63 ** 2 / 4 >= 0.2 * res.flexao.as_min


def test_escada_barras_respeitam_as_min():
    res = escada.dimensionar(dados_escada(h=1.0))
    assert res.flexao.as_calc < res.flexao.as_min
    assert res.principal.n_barras * math.pi * 1.0 ** 2 / 4 >= res.flexao.as_min


def test_as_min_acompanha_o_fck():
    c25 = escada.dimensionar(dados_escada(fck=25))
    c40 = escada.dimensionar(dados_escada(fck=40))
    assert c40.flexao.as_min == pytest.approx(0.00179 * 100 * 10)
    assert c40.flexao.as_min > c25.flexao.as_min
