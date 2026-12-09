"""Laje com uma borda livre: BASTOS, Lajes de Concreto (2005), item 3.17 e Tabelas A-21 a A-27."""
import pytest

from pystruct.calculo import laje, tabelas_borda_livre
from pystruct.calculo.laje import A, E, L

# exemplo 3.17.2 (p. 48-50, figura 47): borda livre de 3,0 m, vão perpendicular de 4,5 m,
# borda oposta e uma lateral engastadas (caso A-25), F = 6,0 kN/m²; na convenção do módulo
# lx = 3,0 (limitado por x1 e x2, de 4,5 m) e a borda livre é y2
EXEMPLO = dict(x1=E, x2=A, y1=E, y2=L)


def test_exemplo_3_17_2_momentos():
    esf, _ = laje.esforcos_borda_livre(6.0, 3.0, 4.5, EXEMPLO)
    assert esf.caso == "A-25" and esf.livre == "y2"
    assert (esf.lx, esf.ly, esf.lambda_) == pytest.approx((3.0, 4.5, 1.5))
    assert esf.mr == pytest.approx(3.60, abs=0.005)
    assert esf.mx == pytest.approx(2.93, abs=0.005)
    assert esf.my == pytest.approx(0.62, abs=0.005)
    assert esf.xr == pytest.approx(-7.23, abs=0.005)
    assert esf.xx == pytest.approx(-5.74, abs=0.005)
    assert esf.xy == pytest.approx(-4.20, abs=0.005)


def test_exemplo_3_17_2_reacoes():
    _, reacoes = laje.esforcos_borda_livre(6.0, 3.0, 4.5, EXEMPLO)
    assert reacoes["x1"] == pytest.approx(9.0, abs=0.05)   # lateral engastada (νx1)
    assert reacoes["x2"] == pytest.approx(5.0, abs=0.05)   # lateral apoiada (νx2)
    assert reacoes["y1"] == pytest.approx(5.9, abs=0.05)   # oposta à livre (νy)
    assert reacoes["y2"] == 0
    # verificação de Bastos: (5,0 + 9,0)·4,5 + 5,9·3,0 ≈ 81 kN
    total = (reacoes["x1"] + reacoes["x2"]) * 4.5 + reacoes["y1"] * 3.0
    assert total == pytest.approx(81.0, rel=0.01)


def test_borda_livre_em_x_troca_as_direcoes():
    # o mesmo exemplo girado: a borda livre (3,0 m) passa a ser x2, com lx = 4,5 e ly = 3,0
    esf, reacoes = laje.esforcos_borda_livre(6.0, 4.5, 3.0, dict(x1=E, x2=L, y1=E, y2=A))
    assert esf.caso == "A-25" and esf.lambda_ == pytest.approx(1.5)
    assert esf.mr == pytest.approx(3.60, abs=0.005)
    assert reacoes == pytest.approx({"x2": 0.0, "x1": 5.94, "y1": 9.0, "y2": 5.04})


@pytest.mark.parametrize("bordas, caso", [
    (dict(x1=A, x2=A, y1=A, y2=L), "A-21"),
    (dict(x1=A, x2=A, y1=E, y2=L), "A-22"),
    (dict(x1=E, x2=A, y1=A, y2=L), "A-23"),
    (dict(x1=E, x2=E, y1=A, y2=L), "A-24"),
    (dict(x1=A, x2=E, y1=E, y2=L), "A-25"),
    (dict(x1=E, x2=E, y1=E, y2=L), "A-26"),
    (dict(x1=L, x2=E, y1=A, y2=E), "A-25"),
])
def test_casos(bordas, caso):
    assert laje.caso_borda_livre(bordas)[0] == caso


def test_duas_bordas_livres():
    with pytest.raises(ValueError, match="mais de uma borda livre"):
        laje.caso_borda_livre(dict(x1=L, x2=A, y1=A, y2=L))


def test_lambda_fora_da_tabela():
    # borda livre curta (2 m) com vão perpendicular de 3,6 m: λ = 1,8 > 1,5
    with pytest.raises(ValueError, match="fora das tabelas"):
        laje.esforcos_borda_livre(6.0, 2.0, 3.6, dict(x1=A, x2=A, y1=A, y2=L))


def test_tabelas_completas():
    n = len(tabelas_borda_livre.LAMBDAS)
    for tabela in (tabelas_borda_livre.MOMENTOS, tabelas_borda_livre.REACOES):
        assert set(tabela) == set(tabelas_borda_livre.CASOS.values())
        for colunas in tabela.values():
            assert all(len(v) == n for v in colunas.values())


@pytest.mark.parametrize("caso", ["A-24", "A-25", "A-26"])  # A-21 a A-23 têm cantos que levantam
def test_reacoes_equilibram_a_carga(caso):
    # sem cantos levantando, as reações somam a carga: 2νx + νy ≈ 1 (confere a extração)
    r = tabelas_borda_livre.REACOES[caso]
    for i in range(len(tabelas_borda_livre.LAMBDAS)):
        soma = (r["vx1"][i] + r["vx2"][i] if "vx1" in r else 2 * r["vx"][i]) + r["vy"][i]
        assert soma == pytest.approx(1.0, abs=0.10), (caso, tabelas_borda_livre.LAMBDAS[i])  # νs com 2 casas


def test_dimensionar_laje_com_borda_livre():
    d = laje.DadosLaje(lx=3.0, ly=4.5, espessura=12, c=2.0, fck=25, ca=50, revestimento=1.0, acidental=2.0,
                       bitola=8, bitola_sec=5, **EXEMPLO)
    res = laje.dimensionar(d)
    assert res.tipo == "A-25" and not res.uma_direcao
    esf = res.borda_livre
    # borda livre em y: x é a direção paralela a ela
    assert res.mx == pytest.approx(max(esf.mr, esf.mx))
    assert res.my == pytest.approx(esf.my)
    assert res.mx_neg == pytest.approx(min(esf.xr, esf.xx)) and res.my_neg == pytest.approx(esf.xy)
    assert res.positivo_x.as_min == pytest.approx(0.67 * 0.0015 * 100 * 12)
    assert res.flecha is None and any("Flecha não verificada" in a for a in res.avisos)
    assert res.reacoes["y2"] == 0


def test_laje_com_balanco_em_uma_direcao_continua_igual():
    # λ > 2 com borda livre segue como faixa de 1 m
    d = laje.DadosLaje(lx=1.5, ly=5.0, espessura=12, c=2.0, fck=25, ca=50, revestimento=1.0, acidental=2.0,
                       bitola=8, bitola_sec=5, x1=E, x2=L)
    res = laje.dimensionar(d)
    assert res.uma_direcao and res.borda_livre is None


def test_aviso_de_valor_suspeito():
    d = laje.DadosLaje(lx=4.0, ly=5.6, espessura=12, c=2.0, fck=25, ca=50, revestimento=1.0, acidental=2.0,
                       bitola=8, bitola_sec=5, x1=E, x2=E, y1=E, y2=L)
    res = laje.dimensionar(d)   # borda livre de 4,0 m, λ = 1,4
    assert res.tipo == "A-26" and any("mr do caso A-26" in a for a in res.avisos)
