import math

import pytest

from pystruct.calculo import armadura, detalhamento_laje as dl, laje
from pystruct.calculo.laje import A, E, L
from pystruct.export import autocad


def dados(**alteracoes):
    base = dict(lx=4.86, ly=4.86, espessura=10, c=2.0, fck=25, ca=50, revestimento=2.9, acidental=1.5,
                bitola=8, bitola_sec=5, x1=E, x2=E, y1=E, y2=E)
    base.update(alteracoes)
    return laje.DadosLaje(**base)


@pytest.mark.parametrize("bitola, fck, boa, tabela", [
    # Bastos (2005), Tabela A-19, CA-50 sem gancho (embaixo: boa aderência; em cima: má)
    (6.3, 25, True, 24), (6.3, 20, True, 28), (8, 20, True, 35), (8, 25, True, 30), (10, 25, True, 38),
    (12.5, 30, True, 42), (8, 25, False, 43), (10, 15, False, 76),
])
def test_ancoragem_basica_igual_a_tabela_a19(bitola, fck, boa, tabela):
    assert dl.comprimento_ancoragem(bitola, fck, 50, boa) == pytest.approx(tabela, abs=1)


def test_ancoragem_ca60_e_ca_invalido():
    assert dl.comprimento_ancoragem(5, 25, 60) > dl.comprimento_ancoragem(5, 25, 50)
    with pytest.raises(ValueError, match="η1"):
        dl.comprimento_ancoragem(8, 25, 45)


def test_laje_engastada_nas_quatro_bordas():
    d = dados()
    res = laje.dimensionar(d)
    posicoes = dl.detalhar(d, res)
    assert [p.descricao for p in posicoes] == [
        "Positiva, direção horizontal", "Positiva, direção vertical", "Negativa, borda esquerda",
        "Negativa, borda direita", "Negativa, borda inferior", "Negativa, borda superior",
    ]
    n1 = posicoes[0]
    assert n1.reto == pytest.approx(486) and n1.gancho == 0
    assert n1.quantidade == math.floor(486 / n1.espacamento + 1e-9)  # largura / espaçamento, para baixo (Figura 62)
    neg = posicoes[2]
    lb = dl.comprimento_ancoragem(8, 25, 50)
    as_ef = res.negativo_x.armadura.n_barras * armadura.area_barra(8)
    lb_nec = max(0.7 * lb * res.negativo_x.flexao.as_adotada / as_ef, 0.3 * lb, 10)
    assert neg.reto == pytest.approx(2 * (0.25 * 486 + lb_nec))
    assert neg.gancho == pytest.approx(10 - 2 * 2)
    assert neg.trecho[0] == pytest.approx(-neg.trecho[2])  # centrada sobre a borda esquerda (x = 0)
    assert neg.comprimento == pytest.approx(neg.reto + 12)


def test_massa():
    p = dl.Posicao(1, "", 10, 10, 10, 500, 0, (0, 0, 500, 0))
    assert p.massa == pytest.approx(10 * 5 * 0.617, rel=0.01)  # 0,617 kg/m para ø10
    assert dl.massa_por_bitola([p, p]) == {10: pytest.approx(2 * p.massa)}


def test_rotulo_no_estilo_de_bastos():
    p = dl.Posicao(13, "", 8, 50, 8, 334, 8, (0, 0, 1, 0))
    assert p.rotulo == "N13 - 50 ø8 c/8 C=350"


def test_balanco_l1_vai_ate_a_ponta():
    # Bastos (2005), Figura 63: negativa da L1 com 167 + 167 de trecho reto e C = 350 cm
    d = dados(lx=6.0, ly=1.63, c=1.6, revestimento=1.66, acidental=2.0, x1=A, x2=A, y1=E, y2=L,
              carga_borda_livre=2.0)
    posicoes = dl.detalhar(d, laje.dimensionar(d))
    assert [p.descricao for p in posicoes] == ["Negativa, borda inferior"]
    neg = posicoes[0]
    x1, y1, x2, y2 = neg.trecho
    assert x1 == x2 and y1 == pytest.approx(-163) and y2 == pytest.approx(163 - 1.6)
    assert 330 < neg.comprimento < 350
    assert neg.quantidade == math.floor(600 / neg.espacamento + 1e-9) == 66  # 11 barras por metro


def test_laje_uma_direcao_com_parede():
    d = dados(lx=2.86, ly=7.86, espessura=9, revestimento=1.16, acidental=2.0, x1=A, x2=E, y1=A, y2=A,
              parede=laje.Parede(13, 0.13, 2.8, 1.9))
    res = laje.dimensionar(d)
    posicoes = {p.descricao: p for p in dl.detalhar(d, res)}
    assert set(posicoes) == {"Positiva, direção horizontal", "Positiva, região com parede", "Distribuição",
                             "Negativa, borda direita", "Negativa, borda direita (região com parede)"}
    largura = res.regiao_parede.largura * 100
    regiao = posicoes["Positiva, região com parede"]
    assert regiao.quantidade == math.floor(largura / regiao.espacamento + 1e-9)
    principal = posicoes["Positiva, direção horizontal"]
    assert principal.quantidade == math.floor((786 - largura) / principal.espacamento + 1e-9)
    assert posicoes["Distribuição"].bitola == 5 and posicoes["Distribuição"].reto == pytest.approx(786)


def test_vao_horizontal_maior_troca_as_direcoes():
    d = dados(lx=6.0, ly=4.0, x1=A, x2=A, y1=E, y2=A)  # engaste na borda inferior
    posicoes = dl.detalhar(d, laje.dimensionar(d))
    neg = next(p for p in posicoes if p.gancho)
    assert neg.descricao == "Negativa, borda inferior"
    x1, y1, x2, y2 = neg.trecho
    assert x1 == x2 and y1 < 0 < y2  # atravessa a borda inferior (y = 0) na vertical


def test_script_autocad_da_armacao():
    d = dados()
    posicoes = dl.detalhar(d, laje.dimensionar(d))
    script = autocad.script_armacao_laje(486, 486, posicoes, dl.massa_por_bitola(posicoes))
    assert script.startswith("_RECTANGLE\n0,0\n486,486\n")
    ganchos = sum(2 for p in posicoes if p.gancho)
    assert script.count("_LINE\n") == len(posicoes) + ganchos
    assert "QUADRO DE BARRAS" in script and posicoes[0].rotulo in script
    assert script.count("_TEXT\n") == len(posicoes) + 2 + len(posicoes) + 1 + 1
