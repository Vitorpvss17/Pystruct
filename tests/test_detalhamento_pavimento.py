"""Armação do pavimento: negativas no arranjo 3, balanço até a ponta e barras iguais com o mesmo número."""
import math

import pytest

from pystruct.app.tela_pavimento import TelaPavimento
from pystruct.calculo import detalhamento_laje as dl
from pystruct.calculo import detalhamento_pavimento as dp
from pystruct.calculo import laje, pavimento
from pystruct.calculo.laje import A, E
from pystruct.export import autocad


@pytest.fixture(scope="module")
def tela():
    t = TelaPavimento()
    t.carregar_exemplo()  # Bastos (2005), exemplo 3.18
    t.calcular()
    assert t.resultado.erro is None
    return t


@pytest.fixture(scope="module")
def armacao(tela):
    return tela.armacao


def negativa(armacao, a, b, regiao=""):
    return next(n for n in armacao.negativas
                if (n.compatibilizacao.laje_a, n.compatibilizacao.laje_b) == (a, b)
                and regiao == (n.compatibilizacao.regiao_a or n.compatibilizacao.regiao_b))


def test_uma_negativa_por_trecho_comum(tela, armacao):
    assert len(armacao.negativas) == len(tela.res.compatibilizacoes)
    for n in armacao.negativas:
        c, p = n.compatibilizacao, n.posicao
        u1, u2 = (p.trecho[0], p.trecho[2]) if c.borda_a in ("esquerda", "direita") else (p.trecho[1], p.trecho[3])
        assert u1 < c.linha * 100 < u2  # atravessa a viga
        assert p.quantidade == math.floor((c.fim - c.inicio) * 100 / p.espacamento + 1e-9)
        assert p.espacamento == c.secao.armadura.espacamento


def test_arranjo_3_com_o_maior_dos_menores_vaos(armacao):
    n = negativa(armacao, "L5", "L6")  # lx: 4,86 (L5) e 2,56 (L6)
    assert n.lx == pytest.approx(486)
    assert n.extensao == pytest.approx(0.25 * 486 + n.lb_nec)
    assert n.posicao.reto == pytest.approx(1.5 * n.extensao)


def test_l2_l3_confere_com_a_figura_63(armacao):
    # Bastos: N1 - 64 ø8 C=274, com 1,5·170 de trecho reto (0,25·586 + lb, arredondado) e ganchos de cada laje
    n = negativa(armacao, "L2", "L3")
    assert n.posicao.bitola == 8
    assert n.posicao.comprimento == pytest.approx(274, rel=0.03)
    assert n.posicao.ganchos == (12 - 4, 13 - 4)  # h − 2c da L2 (esquerda) e da L3, com c = 2 cm


def test_balanco_da_l1_vai_ate_a_ponta(armacao):
    # Bastos, Figura 63: N13 com 167 + 167 de trecho reto (L1 com 1,63 m em balanço sobre a L2)
    n = negativa(armacao, "L1", "L2")
    assert n.balanco == "L1"
    assert n.posicao.reto == pytest.approx(334, abs=3)
    x1, y1, x2, y2 = n.posicao.trecho
    assert x1 == x2 and y2 == pytest.approx((14.07 + 1.63) * 100 - 2)  # ponta do balanço menos o cobrimento
    assert n.posicao.ganchos == (12 - 4, 10 - 4)  # L2 embaixo, L1 em cima


def test_regiao_com_parede_tem_negativa_propria(armacao):
    com = negativa(armacao, "L4", "L5", "com parede")
    sem = negativa(armacao, "L4", "L5", "")
    assert "com parede" in com.posicao.descricao and com.posicao.numero != sem.posicao.numero


def test_positivas_usam_os_momentos_compatibilizados(tela, armacao):
    item = tela.res.lajes["L3"]
    vertical = next(p for p in armacao.posicoes if p.descricao == "L3: Positiva, direção vertical")
    secao = dict((d, s) for d, _, s in item.positivos_na_planta())["vertical"]
    assert secao is not item.resultado.positivo_y  # mudou com a compatibilização
    assert vertical.espacamento == secao.armadura.espacamento
    # coordenadas da planta: a L3 começa em (8,07; 8,07) m
    assert vertical.trecho[1] == pytest.approx(807) and vertical.trecho[3] == pytest.approx(807 + 586)


def test_barras_iguais_tem_o_mesmo_numero(armacao):
    numeros = sorted({p.numero for p in armacao.posicoes})
    assert numeros == list(range(1, len(numeros) + 1))
    por_numero = {}
    for p in armacao.posicoes:
        por_numero.setdefault(p.numero, []).append(p)
    repetidos = [ps for ps in por_numero.values() if len(ps) > 1]
    assert repetidos  # N1 nas positivas verticais da L2 e da L3
    for ps in repetidos:
        assert len({(p.bitola, p.espacamento, round(p.comprimento)) for p in ps}) == 1
    linha = next(l for l in armacao.quadro if l.numero == repetidos[0][0].numero)
    assert linha.quantidade == sum(p.quantidade for p in repetidos[0])
    assert sum(l.quantidade * l.comprimento for l in armacao.quadro) == pytest.approx(
        sum(p.quantidade * p.comprimento for p in armacao.posicoes))


def test_borda_engastada_sem_vizinha_usa_a_negativa_isolada():
    dados = laje.DadosLaje(lx=4, ly=5, espessura=10, c=2, fck=25, ca=50, revestimento=1, acidental=1.5,
                           bitola=8, bitola_sec=5, x1=E, x2=A, y1=A, y2=A)
    lajes = [pavimento.LajePavimento("L1", 1, 2, dados)]
    res = pavimento.calcular(lajes)
    arm = dp.detalhar(lajes, res)
    assert arm.negativas == []
    neg = [p for p in arm.posicoes if p.negativa]
    isolada = [p for p in dl.detalhar(dados, laje.dimensionar(dados)) if p.negativa]
    assert [p.descricao for p in neg] == ["L1: Negativa, borda esquerda"]
    assert neg[0].comprimento == pytest.approx(isolada[0].comprimento)
    assert neg[0].trecho[0] == pytest.approx(isolada[0].trecho[0] + 100)  # transladada para x = 1 m


def test_numerar_agrupa_pela_chave():
    a = dl.Posicao(0, "a", 8, 10, 12.5, 300, 6, (0, 0, 1, 0), gancho_fim=7)
    b = dl.Posicao(0, "b", 8, 4, 12.5, 300, 7, (0, 0, 1, 0), gancho_fim=6)  # ganchos trocados: mesma barra
    c = dl.Posicao(0, "c", 8, 4, 12.5, 301, 6, (0, 0, 1, 0), gancho_fim=7)
    assert [p.numero for p in dp.numerar([a, b, c])] == [1, 1, 2]
    assert a.comprimento == 313


def test_tela_mostra_quadro_armacao_e_script(tela, armacao):
    rotulos = [l.rotulo for l in tela.resultado.linhas]
    assert "Quadro de barras" in rotulos and "Aço total" in rotulos
    assert tela.cartao_armacao.visible and not tela.botao_autocad.disabled
    script = autocad.script_armacao_pavimento(tela._retangulos_cm(), armacao.posicoes, armacao.massas)
    assert script.count("_RECTANGLE\n") == 10
    assert script.count("_TEXT\n") == len(armacao.posicoes) + 2 + len(armacao.quadro) + len(armacao.massas) + 1


def test_camadas_separam_positivas_e_negativas(tela):
    positivas = tela._desenhar_armacao(600, 460)

    class Evento:
        data = ["negativas"]
    tela._camada_alterada(Evento())
    negativas = tela._desenhar_armacao(600, 460)
    tela.camada.selected = ["positivas"]
    assert positivas and negativas and len(positivas) != len(negativas)


def test_historico_explica_o_comprimento(tela, armacao):
    etapas = tela.resultado.historico.etapas
    neg = next(e for e in etapas if e.titulo.startswith("Armação - negativas"))
    n = negativa(armacao, "L2", "L3")
    passos = neg.passos[neg.passos.index(next(p for p in neg.passos if p.titulo.startswith(f"N{n.posicao.numero}:"))):]
    reto = next(p for p in passos if p.titulo.startswith("Trecho reto"))
    assert "1,5 · a" in reto.formula
    assert reto.resultado.startswith(f"reto = {n.posicao.reto:.1f}".replace(".", ","))
    assert any(e.titulo.startswith("Quadro de barras") for e in etapas)


def test_entrada_alterada_esconde_a_armacao():
    t = TelaPavimento()
    t.carregar_exemplo()
    t.calcular()
    t.adicionar_laje()
    assert t.armacao is None and not t.cartao_armacao.visible
