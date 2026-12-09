import pytest

from pystruct.calculo import laje
from pystruct.calculo.laje import A, E, L
from pystruct.calculo.tabelas_bares import COEFICIENTES, COEFICIENTES_LAMBDA_MAIOR_QUE_2, LAMBDAS


def dados(**alteracoes):
    base = dict(lx=2.0, ly=5.0, espessura=10, c=2.0, fck=25, ca=50, revestimento=1.0,
                acidental=2.0, bitola=8, bitola_sec=5)
    base.update(alteracoes)
    return laje.DadosLaje(**base)


# laje armada em uma direção

@pytest.mark.parametrize("b1, b2, positivo, neg1, neg2, r1, r2", [
    (A, A, 1 / 8, 0, 0, 1 / 2, 1 / 2),
    (A, E, 1 / 14.22, 0, -1 / 8, 3 / 8, 5 / 8),
    (E, A, 1 / 14.22, -1 / 8, 0, 5 / 8, 3 / 8),
    (E, E, 1 / 24, -1 / 12, -1 / 12, 1 / 2, 1 / 2),
    (E, L, 0, -1 / 2, 0, 1, 0),
    (L, E, 0, 0, -1 / 2, 0, 1),
])
def test_esforcos_faixa(b1, b2, positivo, neg1, neg2, r1, r2):
    p, vao = 6.0, 3.0
    esf = laje.esforcos_faixa(p, vao, b1, b2)
    assert esf.positivo == pytest.approx(positivo * p * vao ** 2, rel=1e-3)
    assert esf.negativo_1 == pytest.approx(neg1 * p * vao ** 2)
    assert esf.negativo_2 == pytest.approx(neg2 * p * vao ** 2)
    assert esf.reacao_1 + esf.reacao_2 == pytest.approx(p * vao)
    assert esf.reacao_1 == pytest.approx(r1 * p * vao)


@pytest.mark.parametrize("b1, b2", [(A, L), (L, A), (L, L)])
def test_faixa_instavel(b1, b2):
    with pytest.raises(ValueError):
        laje.esforcos_faixa(5.0, 3.0, b1, b2)


@pytest.mark.parametrize("tipo, b1, b2", [("1", A, A), ("2B", A, E), ("4B", E, E)])
def test_faixa_igual_a_linha_lambda_maior_que_2_de_bares(tipo, b1, b2):
    # a linha "λ > 2" das tabelas de Bares é a própria faixa de 1 m
    esf = laje.esforcos_faixa(100.0, 1.0, b1, b2)
    linha = COEFICIENTES_LAMBDA_MAIOR_QUE_2[tipo]
    assert esf.positivo == pytest.approx(linha["mx"], abs=0.01)
    assert -min(esf.negativo_1, esf.negativo_2) == pytest.approx(linha.get("mx_neg", 0), abs=0.01)


def test_laje_uma_direcao_biapoiada():
    res = laje.dimensionar(dados())
    assert res.uma_direcao and res.tipo == "uma direção"
    assert res.lambda_ == pytest.approx(2.5)
    assert res.peso_proprio == pytest.approx(2.5)
    assert res.p == pytest.approx(5.5)
    assert res.d == pytest.approx(10 - 2 - 0.4)
    assert res.positivo_x.as_min == pytest.approx(0.0015 * 100 * 10)
    assert res.positivo_x.md == pytest.approx(1.4 * 5.5 * 2 ** 2 / 8)
    assert res.negativo_x is None and res.positivo_y is None
    assert res.reacoes == pytest.approx({"x1": 5.5, "x2": 5.5, "y1": 0, "y2": 0})
    assert res.distribuicao is not None


def test_armadura_usa_area_adotada():
    # momento pequeno: As calculado < As,mín, as barras devem cobrir As,mín
    res = laje.dimensionar(dados(lx=1.0, ly=3.0, acidental=0, revestimento=0))
    pos = res.positivo_x
    assert pos.flexao.as_calc < pos.as_min
    assert pos.armadura.n_barras * laje.armadura.area_barra(8) >= pos.as_min


def test_laje_engastada_dos_dois_lados():
    res = laje.dimensionar(dados(x1=E, x2=E))
    assert res.negativo_x.md == pytest.approx(1.4 * 5.5 * 4 / 12)
    assert res.positivo_x.md == pytest.approx(1.4 * 5.5 * 4 / 24)


def test_balanco_so_tem_momento_negativo():
    res = laje.dimensionar(dados(x1=E, x2=L))
    assert res.positivo_x is None and res.distribuicao is None
    assert res.negativo_x.md == pytest.approx(1.4 * 5.5 * 4 / 2)
    assert res.reacoes["x1"] == pytest.approx(5.5 * 2)


def test_vaos_invertidos_trocam_as_bordas():
    res = laje.dimensionar(dados(lx=5.0, ly=2.0, y1=E, y2=A))
    assert (res.lx, res.ly) == (2.0, 5.0)
    assert (res.x1, res.x2) == (E, A)
    assert res.negativo_x is not None


# laje armada em duas direções

@pytest.mark.parametrize("x1, x2, y1, y2, tipo", [
    (A, A, A, A, "1"), (A, A, E, A, "2A"), (A, E, A, A, "2B"), (E, A, A, E, "3"),
    (A, A, E, E, "4A"), (E, E, A, A, "4B"), (E, A, E, E, "5A"), (E, E, A, E, "5B"),
    (E, E, E, E, "6"),
])
def test_tipo_bares(x1, x2, y1, y2, tipo):
    assert laje.tipo_bares(x1, x2, y1, y2) == tipo


def test_tipo_bares_com_borda_livre():
    with pytest.raises(ValueError, match="livre"):
        laje.tipo_bares(E, L, A, A)


def test_tabelas_tem_uma_linha_por_lambda():
    for tipo, colunas in COEFICIENTES.items():
        for nome, valores in colunas.items():
            assert len(valores) == len(LAMBDAS), (tipo, nome)


def test_coeficiente_interpola_entre_linhas():
    assert laje.coeficiente("1", "mx", 1.00) == pytest.approx(4.23)
    assert laje.coeficiente("1", "mx", 2.00) == pytest.approx(9.91)
    assert laje.coeficiente("1", "mx", 1.025) == pytest.approx((4.23 + 4.62) / 2)
    with pytest.raises(ValueError):
        laje.coeficiente("1", "mx", 2.1)


# Bastos, Lajes de Concreto (2005), item 3.18, tabelas 17 e 18 (pp. 56 e 59).
# O autor usa a linha da tabela mais próxima de λ, sem interpolar; aqui o
# coeficiente é lido nessa mesma linha para comparar os números.
# (laje, tipo, lx, λ da linha usada, p, {momentos kN·m/m}, {reações kN/m})
EXEMPLO_PAVIMENTO = [
    ("L2", "3", 5.86, 1.05, 5.87, dict(mx=5.93, mx_neg=14.98, my=5.40, my_neg=14.47),
     dict(vx=7.81, vx_neg=11.42, vy=7.46, vy_neg=10.90)),
    ("L3", "3", 5.86, 1.10, 6.58, dict(mx=7.21, mx_neg=17.78, my=6.03, my_neg=16.63),
     dict(vx=9.10, vx_neg=13.34, vy=8.37, vy_neg=12.22)),
    ("L5", "6", 4.86, 1.00, 6.90, dict(mx=3.29, mx_neg=8.39, my=3.29, my_neg=8.39),
     dict(vx_neg=8.38, vy_neg=8.38)),
    ("L6", "6", 2.56, 1.90, 6.24, dict(mx=1.63, mx_neg=3.37, my=0.41, my_neg=2.34),
     dict(vx_neg=5.88, vy_neg=3.99)),
    ("L7", "5A", 3.86, 1.25, 6.13, dict(mx=2.95, mx_neg=8.05, my=2.41, my_neg=6.72),
     dict(vx=5.04, vx_neg=7.41, vy_neg=7.50)),
    ("L8", "5A", 2.86, 1.70, 5.88, dict(mx=2.33, mx_neg=4.97, my=1.07, my_neg=3.90),
     dict(vx=4.57, vx_neg=6.69, vy_neg=5.33)),
    ("L9", "5B", 2.56, 1.10, 8.11, dict(mx=1.53, mx_neg=3.59, my=1.02, my_neg=3.00),
     dict(vx_neg=6.66, vy=3.55, vy_neg=5.19)),
    ("L10", "3", 2.86, 1.35, 4.91, dict(mx=1.70, mx_neg=3.88, my=0.98, my_neg=3.16),
     dict(vx=3.83, vx_neg=5.60, vy=3.05, vy_neg=4.45)),
]


@pytest.mark.parametrize("nome, tipo, lx, lambda_, p, momentos, reacoes", EXEMPLO_PAVIMENTO,
                         ids=[caso[0] for caso in EXEMPLO_PAVIMENTO])
def test_bastos_pavimento_momentos_e_reacoes(nome, tipo, lx, lambda_, p, momentos, reacoes):
    for coef, esperado in momentos.items():
        assert laje.coeficiente(tipo, coef, lambda_) * p * lx ** 2 / 100 == pytest.approx(esperado, abs=0.011)
    for coef, esperado in reacoes.items():
        assert laje.coeficiente(tipo, coef, lambda_) * p * lx / 10 == pytest.approx(esperado, abs=0.011)


def test_bastos_laje_l5_completa():
    # L5: tipo 6, 4,86 m × 4,86 m, h = 10 cm, p = 6,90 kN/m² (tabelas 17 e 18)
    res = laje.dimensionar(dados(lx=4.86, ly=4.86, espessura=10, revestimento=2.0, acidental=2.4,
                                 x1=E, x2=E, y1=E, y2=E))
    assert res.tipo == "6" and res.p == pytest.approx(6.90)
    assert res.mx == pytest.approx(3.29, abs=0.01) and res.my == pytest.approx(3.29, abs=0.01)
    assert res.mx_neg == pytest.approx(-8.39, abs=0.01) and res.my_neg == pytest.approx(-8.39, abs=0.01)
    assert res.reacoes == pytest.approx({"x1": 8.38, "x2": 8.38, "y1": 8.38, "y2": 8.38}, abs=0.01)


def test_bastos_laje_l6_completa():
    # L6: tipo 6, 2,56 m × 4,86 m (λ = 1,90), h = 8 cm, p = 6,24 kN/m²
    res = laje.dimensionar(dados(lx=2.56, ly=4.86, espessura=8, c=1.5, revestimento=2.0, acidental=2.24,
                                 x1=E, x2=E, y1=E, y2=E))
    assert res.mx == pytest.approx(1.63, rel=0.01)
    assert res.mx_neg == pytest.approx(-3.37, rel=0.01)
    assert res.my_neg == pytest.approx(-2.34, rel=0.01)
    assert res.reacoes["x1"] == pytest.approx(5.88, rel=0.01)
    assert res.reacoes["y1"] == pytest.approx(3.99, rel=0.01)


def test_duas_direcoes_armadura_minima_positiva_reduzida():
    res = laje.dimensionar(dados(ly=3.0))
    assert res.tipo == "1"
    assert res.positivo_x.as_min == pytest.approx(0.67 * 0.0015 * 100 * 10)
    assert res.negativo_x is None and res.negativo_y is None


def test_reacao_usa_coeficiente_da_borda_engastada():
    res = laje.dimensionar(dados(ly=3.0, x2=E))  # tipo 2B, λ = 1,5
    assert res.tipo == "2B"
    p, lx = res.p, 2.0
    assert res.reacoes["x1"] == pytest.approx(laje.coeficiente("2B", "vx", 1.5) * p * lx / 10)
    assert res.reacoes["x2"] == pytest.approx(laje.coeficiente("2B", "vx_neg", 1.5) * p * lx / 10)


def test_aviso_de_coeficiente_suspeito_da_fonte():
    res = laje.dimensionar(dados(lx=4.0, ly=5.0, x1=E, y1=E, y2=E))  # tipo 5A, λ = 1,25
    assert res.tipo == "5A" and res.avisos


def test_laje_adota_espacamento_maximo_em_vez_de_recusar():
    # Pystruct no navegador: tipo 2B, λ = 1,03; As = 2,0 cm²/m com φ8 daria 4 barras (s = 25 cm)
    res = laje.dimensionar(dados(lx=5.86, ly=6.06, espessura=12, revestimento=1.37, acidental=1.5, x1=E))
    for secao in (res.positivo_x, res.positivo_y, res.negativo_x):
        assert secao.armadura.permitido
        assert secao.armadura.espacamento <= 20


# carga linear na ponta do balanço e parede sobre a laje (Bastos, 2005, exemplo 3.18)

def test_carga_ponta_no_balanco():
    esf = laje.esforcos_faixa(6.0, 2.0, E, L, carga_ponta=2.0)
    assert esf.negativo_1 == pytest.approx(-6 * 4 / 2 - 2 * 2)
    assert esf.reacao_1 == pytest.approx(6 * 2 + 2) and esf.reacao_2 == 0
    esf = laje.esforcos_faixa(6.0, 2.0, L, E, carga_ponta=2.0)
    assert esf.negativo_2 == pytest.approx(-16) and esf.reacao_2 == pytest.approx(14)


def test_carga_ponta_so_no_balanco():
    with pytest.raises(ValueError, match="balanço"):
        laje.esforcos_faixa(6.0, 2.0, A, E, carga_ponta=2.0)
    with pytest.raises(ValueError, match="balanço"):
        laje.dimensionar(dados(lx=4.0, ly=5.0, carga_borda_livre=2.0))
    with pytest.raises(ValueError, match="negativa"):
        laje.dimensionar(dados(x1=E, x2=L, carga_borda_livre=-1.0))


def test_bastos_laje_l1_balanco_com_carga_na_ponta():
    # Figura 54: balanço de 1,63 m, p = 6,16 kN/m² e 2 kN/m na ponta: Vk = 12,04 kN, Mk = -11,44 kN·m;
    # item 3.18.6.2: As calculada = 5,01 cm²/m (d = 8 cm) e Ma da flecha sem a carga da ponta = 8,18 kN·m
    res = laje.dimensionar(dados(lx=1.63, ly=6.0, espessura=10, c=1.6, revestimento=1.66, acidental=2.0,
                                 psi2=0.4, x1=E, x2=L, y1=A, carga_borda_livre=2.0))
    assert res.p == pytest.approx(6.16)
    assert res.reacoes["x1"] == pytest.approx(12.04, abs=0.01) and res.reacoes["x2"] == 0
    assert res.mx_neg == pytest.approx(-11.44, abs=0.01)
    assert res.negativo_x.flexao.as_calc == pytest.approx(5.01, rel=0.02)
    assert res.flecha.ma == pytest.approx(8.18, abs=0.01)
    assert any("não na flecha" in a for a in res.avisos)


L4 = dict(lx=2.86, ly=7.86, espessura=9, c=2.0, revestimento=1.16, acidental=2.0, x1=A, x2=E)
PAREDE_L4 = laje.Parede(peso_especifico=13, espessura=0.13, altura=2.80, comprimento=1.90)


def test_bastos_laje_l4_regiao_sem_parede():
    # Figura 56: região I, p = 5,41 kN/m²: reações 5,80 e 9,67 kN/m, M = 3,11 e X = -5,53 kN·m/m
    res = laje.dimensionar(dados(**L4, parede=PAREDE_L4))
    assert res.uma_direcao and res.p == pytest.approx(5.41)
    assert res.reacoes["x1"] == pytest.approx(5.80, abs=0.01)
    assert res.reacoes["x2"] == pytest.approx(9.67, abs=0.01)
    assert res.mx == pytest.approx(3.11, abs=0.01)
    assert res.mx_neg == pytest.approx(-5.53, abs=0.01)


def test_bastos_laje_l4_regiao_com_parede():
    # item 3.18.3 c: gpar = 3·(13·0,13·2,80·1,90)/(2·2,86²) = 1,65 kN/m² na largura 2/3·2,86 = 1,91 m
    res = laje.dimensionar(dados(**L4, parede=PAREDE_L4))
    r = res.regiao_parede
    assert res.g_parede == pytest.approx(1.65, abs=0.005)
    assert r.largura == pytest.approx(1.91, abs=0.005)
    assert r.p == pytest.approx(5.41 + res.g_parede)
    assert r.reacoes["x1"] == pytest.approx(3 / 8 * r.p * 2.86)
    assert r.mx_neg == pytest.approx(-r.p * 2.86 ** 2 / 8)
    assert r.negativo_x.flexao.as_calc > res.negativo_x.flexao.as_calc
    assert r.distribuicao is not None and r.flecha.imediata > res.flecha.imediata


def test_bastos_laje_l4_figura_57():
    # A Figura 57 usa p = 7,15 kN/m² (5,41 + 1,74, a carga de parede da L5) em vez de 5,41 + 1,65 = 7,06;
    # com a mesma carga a faixa reproduz os valores dela: 7,67 e 12,78 kN/m, 4,11 e -7,31 kN·m/m
    esf = laje.esforcos_faixa(7.15, 2.86, A, E)
    assert (esf.reacao_1, esf.reacao_2) == pytest.approx((7.67, 12.78), abs=0.01)
    assert (esf.positivo, esf.negativo_2) == pytest.approx((4.11, -7.31), abs=0.01)


def test_parede_em_duas_direcoes_distribuida_na_area():
    # Bastos (2005), item 3.18.3 b: L3 (6,56 × 5,86) com 5,45 m de parede: gpar = 0,67 kN/m²
    parede = laje.Parede(13, 0.13, 2.80, 5.45)
    sem = laje.dimensionar(dados(lx=5.86, ly=6.56, espessura=13))
    com = laje.dimensionar(dados(lx=5.86, ly=6.56, espessura=13, parede=parede))
    assert com.g_parede == pytest.approx(0.67, abs=0.005)
    assert com.p == pytest.approx(sem.p + com.g_parede)
    assert com.regiao_parede is None and com.mx > sem.mx


def test_parede_perpendicular_em_uma_direcao_recusada():
    parede = laje.Parede(13, 0.13, 2.80, 2.0, paralela_ao_menor_vao=False)
    with pytest.raises(ValueError, match="perpendicular"):
        laje.dimensionar(dados(parede=parede))


def test_parede_vazia_e_ignorada():
    res = laje.dimensionar(dados(parede=laje.Parede(13, 0.13, 2.80, 0.0, paralela_ao_menor_vao=False)))
    assert res.regiao_parede is None and res.g_parede == 0
