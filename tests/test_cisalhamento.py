"""Armadura transversal, validada com BASTOS, Vigas de Concreto Armado (2024).

Bastos usa a área nominal arredondada do estribo (2 φ 5 = 0,40 cm²); aqui
ela é π·φ²/4 (0,393 cm²), por isso o espaçamento pode dar 1 cm a menos.
"""
import pytest

from pystruct.calculo import cisalhamento

# (fonte, Vk kN, fck MPa, bw cm, d cm, CA do estribo, VRd2, VSd,mín, Asw cm²/m, Asw,mín cm²/m, s cm)
CASOS = [
    ("19.10.1 (p. 96): VS1 pilar P2", 95.7, 30, 19, 55, 50, 533.0, 137.9, None, None, None),
    ("19.10.1 (p. 97): VS1 Asw,mín com CA-60", 95.7, 30, 19, 55, 60, 533.0, None, None, 1.84, None),
    ("19.10.2 (p. 97): VS1 pilares P1 e P3", 69.1, 30, 19, 57, 50, 552.3, 143.0, None, None, None),
    ("20.10.1 (p. 124): VS2 pilar P5", 147.6, 30, 14, 65, 50, 464.1, 120.1, 5.03, 1.62, 8),
    ("20.10.2 (p. 125): VS2 pilar P6", 107.0, 30, 14, 67, 50, 478.4, 123.8, 2.62, 1.62, 15),
    ("21.9 (p. 151): viga C45 pilar P2", 152.3, 45, 25, 60, 50, 1065.0, 259.5, None, 3.80, 10),
]


@pytest.mark.parametrize(
    "vk, fck, bw, d, ca, vrd2, vsd_min, asw, asw_min, s",
    [caso[1:] for caso in CASOS],
    ids=[caso[0] for caso in CASOS],
)
def test_exemplos_de_bastos(vk, fck, bw, d, ca, vrd2, vsd_min, asw, asw_min, s):
    res = cisalhamento.dimensionar(vk, fck, bw, d, ca, fit=0.5, ramos=2, c=2.5)
    assert res.vsd == pytest.approx(1.4 * vk)
    assert res.vrd2 == pytest.approx(vrd2, rel=0.01)  # Bastos arredonda o coeficiente (0,51·bw·d)
    assert res.bielas_ok
    if vsd_min is not None:
        assert res.vsd_min == pytest.approx(vsd_min, rel=0.01)
        assert res.armadura_minima == (res.vsd <= vsd_min)
    if asw is not None:
        assert res.asw == pytest.approx(asw, rel=0.01)
    if asw_min is not None:
        assert res.asw_min == pytest.approx(asw_min, rel=0.01)
    if s is not None:
        assert res.espacamento == pytest.approx(s, abs=1)
    assert res.s_max == 30


def test_vs1_com_ca60_calcula_a_armadura():
    """Bastos decide pela armadura mínima com o VSd,mín da tabela A-5, feita para CA-50 (137,9 kN).

    Com estribo CA-60 o VSd,mín coerente é 130,4 kN < VSd = 134,0 kN, e a armadura
    calculada (2,0 cm²/m) supera a mínima (1,84): o Pystruct fica a favor da segurança.
    """
    res = cisalhamento.dimensionar(95.7, 30, 19, 55, 60, 0.5, 2, 2.5)
    assert res.vsd_min == pytest.approx(130.4, rel=0.01)
    assert not res.armadura_minima
    assert res.asw == pytest.approx(2.0, rel=0.02)
    assert res.espacamento == 19  # Bastos: 2 φ 5 c/ 21 com Asw,mín


def test_espacamentos_maximos_mudam_com_vsd():
    base = dict(fck=25, bw=20, d=45, ca_estribo=50, fit=0.63, ramos=2, c=2.5)
    baixo = cisalhamento.dimensionar(20, **base)
    assert baixo.s_max == pytest.approx(27)  # 0,6·d
    assert baixo.st_max == pytest.approx(45)  # d ≤ 80
    alto = cisalhamento.dimensionar(250, **base)  # VSd = 350 > 0,67·VRd2 = 336
    assert alto.vsd > 0.67 * alto.vrd2 and alto.bielas_ok
    assert alto.s_max == pytest.approx(13.5)  # 0,3·d
    assert alto.st_max == pytest.approx(27)  # 0,6·d
    assert alto.espacamento <= 13


def test_bielas_esmagadas():
    res = cisalhamento.dimensionar(400, 25, 15, 30, 50, 0.5, 2, 2.5)
    assert not res.bielas_ok


def test_diametro_e_ramos():
    assert not cisalhamento.dimensionar(50, 25, 20, 45, 60, 0.42, 2, 2.5).diametro_ok  # < 5 mm
    assert not cisalhamento.dimensionar(50, 25, 12, 45, 50, 1.25, 2, 2.5).diametro_ok  # > bw/10
    largo = cisalhamento.dimensionar(250, 25, 60, 45, 50, 0.63, 2, 2.5)
    assert largo.st == pytest.approx(60 - 5 - 0.63)
    assert not largo.ramos_ok
    assert cisalhamento.dimensionar(250, 25, 60, 45, 50, 0.63, 4, 2.5).ramos_ok


def test_mais_ramos_aumentam_o_espacamento():
    dois = cisalhamento.dimensionar(150, 25, 20, 45, 50, 0.63, 2, 2.5)
    quatro = cisalhamento.dimensionar(150, 25, 20, 45, 50, 0.63, 4, 2.5)
    assert quatro.espacamento > dois.espacamento


@pytest.mark.parametrize("args", [
    (50, 25, 20, 0, 50, 0.5, 2, 2.5),
    (50, 25, 20, 45, 50, 0, 2, 2.5),
    (50, 25, 20, 45, 50, 0.5, 1, 2.5),
    (50, 25, 20, 45, 50, 0.5, 2.5, 2.5),
])
def test_entradas_invalidas(args):
    with pytest.raises(ValueError):
        cisalhamento.dimensionar(*args)
