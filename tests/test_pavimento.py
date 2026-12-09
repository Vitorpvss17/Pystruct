"""Pavimento do exemplo 3.18 de Bastos, Lajes de Concreto (2005), Figuras 51, 59 e 60."""
import pytest

from pystruct.calculo import laje, pavimento
from pystruct.calculo.laje import A, E, L

PESO_PROPRIO = 25.0


def _laje(nome, x, y, horizontal, vertical, h, p, esquerda, direita, inferior, superior, q=1.5, **extra):
    """Laje com a carga total p de Bastos (Tabela 17); o revestimento completa p."""
    dados = laje.DadosLaje(
        lx=horizontal, ly=vertical, espessura=h, c=2.0, fck=25, ca=50,
        revestimento=p - h / 100 * PESO_PROPRIO - q, acidental=q, bitola=8, bitola_sec=5,
        x1=esquerda, x2=direita, y1=inferior, y2=superior, **extra,
    )
    return pavimento.LajePavimento(nome, x, y, dados)


# eixos das vigas (Figura 51): x = 0; 3,0; 8,0; 10,7; 14,7 e y = 0; 3,0; 8,0; 14,0;
# cada laje recuada 7 cm das vigas de 20 cm, o que dá os vãos efetivos da Tabela 14
PAREDE_L4 = laje.Parede(13, 0.13, 2.80, 2.005)  # gpar = 1,74 kN/m², como na Figura 57 (p = 7,15)
BASTOS = [
    _laje("L1", 1.87, 14.07, 6.00, 1.63, 10, 6.16, A, A, E, L, q=2.0, carga_borda_livre=2.0),
    _laje("L2", 1.87, 8.07, 6.06, 5.86, 12, 5.87, A, E, E, A),
    _laje("L3", 8.07, 8.07, 6.56, 5.86, 13, 6.58, E, A, E, A),
    _laje("L4", 0.07, 0.07, 2.86, 7.86, 9, 5.41, A, E, A, A, q=2.0, parede=PAREDE_L4),
    _laje("L5", 3.07, 3.07, 4.86, 4.86, 10, 6.90, E, E, E, E),
    _laje("L6", 8.07, 3.07, 2.56, 4.86, 8, 6.24, E, E, E, E),
    _laje("L7", 10.77, 3.07, 3.86, 4.86, 10, 6.13, E, A, E, E),
    _laje("L8", 3.07, 0.07, 4.86, 2.86, 9, 5.88, E, E, A, E),
    _laje("L9", 8.07, 0.07, 2.56, 2.86, 7, 8.11, E, E, A, E),
    _laje("L10", 10.77, 0.07, 3.86, 2.86, 9, 4.91, E, A, A, E),
]


@pytest.fixture(scope="module")
def res():
    return pavimento.calcular(BASTOS)


def _contato(res, a, b, regiao=""):
    for c in res.compatibilizacoes:
        if {c.laje_a, c.laje_b} == {a, b} and {c.regiao_a, c.regiao_b} == {regiao, ""}:
            return c
    raise AssertionError(f"sem contato {a}/{b}")


@pytest.mark.parametrize("xa, xb, x", [
    # Figuras 59 e 60 (kN·cm/m): o maior de 0,8·X maior e da média
    (1447, 1663, 1555), (1498, 839, 1198), (1778, 234, 1422), (1778, 672, 1422), (553, 839, 696),
    (731, 839, 785), (839, 337, 671), (839, 497, 671), (337, 805, 644), (234, 300, 267),
    (672, 388, 538), (390, 359, 375), (359, 316, 338),
])
def test_regra_de_bastos(xa, xb, x):
    assert -pavimento.compatibilizar(-xa, -xb) == pytest.approx(x, abs=0.6)


def test_contatos_do_pavimento(res):
    pares = {frozenset((c.laje_a, c.laje_b)) for c in res.compatibilizacoes}
    esperados = {("L1", "L2"), ("L2", "L3"), ("L2", "L4"), ("L2", "L5"), ("L3", "L6"), ("L3", "L7"),
                 ("L4", "L5"), ("L4", "L8"), ("L5", "L6"), ("L5", "L8"), ("L6", "L7"), ("L6", "L9"),
                 ("L7", "L10"), ("L8", "L9"), ("L9", "L10")}
    assert pares == {frozenset(p) for p in esperados}
    assert not res.avisos


def test_balanco_e_borda_apoiada_mantem_o_negativo(res):
    # nota b da Tabela 15: L2 não se engasta no balanço L1; L1 mantém Xk = -11,44 kN·m/m
    c = _contato(res, "L1", "L2")
    assert not c.compatibilizado and c.x == pytest.approx(-11.44, abs=0.01)
    assert not _contato(res, "L2", "L4").compatibilizado  # L4 apoiada na borda superior


def test_negativos_seguem_a_regra(res):
    for c in res.compatibilizacoes:
        if c.compatibilizado:
            assert c.x == pytest.approx(pavimento.compatibilizar(c.xa, c.xb))
            assert c.secao is not None and c.secao.mk == c.x


@pytest.mark.parametrize("a, b, regiao, x", [
    # Figura 60, em kN·m/m; os momentos de cada laje vêm das tabelas interpoladas em λ
    ("L2", "L3", "", -15.55), ("L2", "L5", "", -11.98), ("L3", "L6", "", -14.22), ("L3", "L7", "", -14.22),
    ("L4", "L5", "", -6.96), ("L4", "L5", "com parede", -7.85), ("L5", "L6", "", -6.71), ("L5", "L8", "", -6.71),
    ("L6", "L7", "", -6.44), ("L6", "L9", "", -2.67), ("L7", "L10", "", -5.38), ("L8", "L9", "", -3.75),
    ("L9", "L10", "", -3.38),
])
def test_negativos_de_bastos(res, a, b, regiao, x):
    # Bastos lê a linha de λ mais próxima nas tabelas; o Pystruct interpola (diferença de até ~4%)
    assert _contato(res, a, b, regiao).x == pytest.approx(x, rel=0.045)


def test_l4_l8_figura_60(res):
    # a Figura 60 repete 553 em L4/L8, mas o positivo 352 da L4 ao lado só sai com X = (553 + 390)/2 = 471,5
    assert _contato(res, "L4", "L8").x == pytest.approx(-4.715, abs=0.01)
    assert res.lajes["L4"].mx == pytest.approx(3.52, abs=0.01)


@pytest.mark.parametrize("nome, horizontal, vertical", [
    # positivos compatibilizados da Figura 60 (kN·m/m) nas direções horizontal e vertical da planta
    ("L2", 5.40, 7.43), ("L3", 6.57, 8.99), ("L5", 4.84, 4.13), ("L6", 1.63, 0.41), ("L7", 3.76, 3.08),
    ("L8", 1.15, 2.33), ("L9", 1.64, 1.19), ("L10", 0.98, 1.70),
])
def test_positivos_de_bastos(res, nome, horizontal, vertical):
    (_, h, _), (_, v, _) = res.lajes[nome].positivos_na_planta()
    assert h == pytest.approx(horizontal, rel=0.06)
    assert v == pytest.approx(vertical, rel=0.06)


def test_regiao_com_parede_da_l4(res):
    item = res.lajes["L4"]
    assert item.mx_parede == pytest.approx(4.11, abs=0.01)  # 731 → 785: o negativo cresce, o positivo fica


def test_flecha_da_l2_com_o_momento_compatibilizado(res):
    item = res.lajes["L2"]
    assert item.flecha.ma == pytest.approx(item.mx)
    assert item.flecha.ma > item.resultado.flecha.ma


def test_borda_engastada_sem_vizinha_avisa():
    sozinha = pavimento.calcular([_laje("L1", 0, 0, 4, 5, 10, 6.0, E, A, A, A)])
    assert sozinha.avisos == ["L1: borda esquerda engastada sem laje vizinha"]
    assert sozinha.compatibilizacoes == []


def test_nomes_repetidos():
    with pytest.raises(ValueError, match="mesmo nome"):
        pavimento.calcular([BASTOS[1], BASTOS[1]])


def test_erro_identifica_a_laje():
    with pytest.raises(ValueError, match="^L9: "):
        pavimento.calcular([_laje("L9", 0, 0, 4, 5, 10, 6.0, L, L, A, A)])
