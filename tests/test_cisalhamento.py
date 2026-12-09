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


# Bastos, Dimensionamento de Vigas de Concreto Armado à Força Cortante (UNESP, 2023)
# (fonte, Vk kN, bw, d, modelo, θ, VRd2, Vc, Asw cm²/m, Asw,mín cm²/m)
CASOS_CORTANTE = [
    ("5.15.1.1 (p. 42): Modelo I", 109.3, 14, 46, 1, 45, 279.5, 49.6, 5.73, 1.44),
    ("5.15.1.2 (p. 43-45): Modelo II, θ = 30°", 109.3, 14, 46, 2, 30, 242.0, 22.9, 4.17, 1.44),
    ("5.16.1.1 (p. 51): Modelo I, apoio A", 165.8, 25, 80, 1, 45, 867.9, 153.9, 2.49, 2.56),
    ("5.16.1.1 (p. 51): Modelo I, apoio B", 187.2, 25, 80, 1, 45, 867.9, 153.9, 3.45, 2.56),
    ("5.16.3.2 (p. 51-53): Modelo II, θ = 30°, apoio A", 165.8, 25, 80, 2, 30, 751.6, 133.8, 1.81, 2.56),
    ("5.16.3.2 (p. 53): Modelo II, θ = 30°, apoio B", 187.2, 25, 80, 2, 30, 751.6, 126.0, 2.51, 2.56),
    ("5.16.3.3 (p. 53-55): Modelo II, θ = 45°, apoio A", 165.8, 25, 80, 2, 45, 867.9, 137.0, 3.04, 2.56),
    ("5.16.3.3 (p. 55): Modelo II, θ = 45°, apoio B", 187.2, 25, 80, 2, 45, 867.9, 130.6, 4.20, 2.56),
]


@pytest.mark.parametrize(
    "vk, bw, d, modelo, theta, vrd2, vc, asw, asw_min",
    [caso[1:] for caso in CASOS_CORTANTE],
    ids=[caso[0] for caso in CASOS_CORTANTE],
)
def test_exemplos_de_bastos_forca_cortante(vk, bw, d, modelo, theta, vrd2, vc, asw, asw_min):
    res = cisalhamento.dimensionar(vk, 25, bw, d, 50, 0.5, 2, 2.5, modelo=modelo, theta=theta)
    assert res.vrd2 == pytest.approx(vrd2, rel=0.002)
    assert res.vc == pytest.approx(vc, rel=0.005)
    assert res.asw == pytest.approx(asw, rel=0.005)
    assert res.asw_min == pytest.approx(asw_min, rel=0.005)
    assert res.armadura_minima == (asw < asw_min)


def test_modelo_i_e_o_modelo_ii_a_45_graus_sem_reducao_de_vc():
    um = cisalhamento.dimensionar(187.2, 25, 25, 80, 50, 0.5, 2, 2.5, modelo=1)
    dois = cisalhamento.dimensionar(187.2, 25, 25, 80, 50, 0.5, 2, 2.5, modelo=2, theta=45)
    assert dois.vrd2 == pytest.approx(um.vrd2)
    assert dois.vc < um.vc and dois.asw > um.asw


def test_vsd_min_do_modelo_ii_e_o_ponto_onde_asw_iguala_o_minimo():
    # Bastos (5.15.2.2, p. 46) compara com Vc1(VSd da seção) + Vsw,mín = 67,5 kN; aqui VSd,mín é o
    # ponto exato em que a armadura calculada iguala a mínima (85,2 kN), mais longo no diagrama
    res = cisalhamento.dimensionar(109.3, 25, 14, 46, 50, 0.5, 2, 2.0, modelo=2, theta=30)
    assert res.vsd_min == pytest.approx(85.2, abs=0.1)
    no_limite = cisalhamento.dimensionar(res.vsd_min / 1.4, 25, 14, 46, 50, 0.5, 2, 2.0, modelo=2, theta=30)
    assert no_limite.asw == pytest.approx(no_limite.asw_min)


def test_vc1_e_vc0_abaixo_de_vc0():
    res = cisalhamento.dimensionar(20, 25, 14, 46, 50, 0.5, 2, 2.0, modelo=2, theta=30)
    assert res.vsd < res.vc0 and res.vc == pytest.approx(res.vc0) and res.asw == 0


def test_reducao_junto_ao_apoio():
    # Bastos, 5.15: q = 43,7 kN/m, d = 46; apoio de 20 cm: V cai q·(10 + 23) cm = 14,42 kN
    red = cisalhamento.reducao_apoio(43.7, 20, 46)
    assert red == pytest.approx(43.7 * 0.33)
    cheio = cisalhamento.dimensionar(109.3, 25, 14, 46, 50, 0.5, 2, 2.0)
    reduzido = cisalhamento.dimensionar(109.3, 25, 14, 46, 50, 0.5, 2, 2.0, reducao=red)
    assert reduzido.reduzido and reduzido.vsd_armadura == pytest.approx(1.4 * (109.3 - red))
    assert reduzido.asw < cheio.asw
    # bielas e espaçamentos continuam com o cortante cheio
    assert reduzido.vsd == cheio.vsd and reduzido.s_max == cheio.s_max


@pytest.mark.parametrize("kwargs", [dict(modelo=3), dict(modelo=2, theta=25), dict(modelo=2, theta=50)])
def test_modelo_e_theta_invalidos(kwargs):
    with pytest.raises(ValueError):
        cisalhamento.dimensionar(100, 25, 20, 45, 50, 0.5, 2, 2.5, **kwargs)


def test_reducao_negativa():
    with pytest.raises(ValueError):
        cisalhamento.reducao_apoio(-1, 20, 45)
