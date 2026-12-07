"""Validação com exemplos resolvidos da pasta `bibliografia/`.

Cada caso cita a fonte e a página. Os livros usam tabelas (Kc, Ks), que
arredondam Ks em três casas; por isso As é comparado com 3% de tolerância.
"""
import pytest

from pystruct.calculo import escada, flexao

# (fonte, Md em kN·m, fck MPa, d cm, bw cm, x/d esperado, As esperado cm²)
CASOS_FLEXAO = [
    ("Bastos, Vigas, 16.12 (p. 59): viga biapoiada C20", 350.0, 20, 77, 20, 0.35, 12.27),
    ("Bastos, Vigas, 19.7.3 (p. 83): VS1 apoio P2", 161.10, 30, 55, 19, 0.21, 7.32),
    ("Bastos, Vigas, 19.7.5 (p. 85): VS1 apoio P3", 45.11, 30, 57, 19, 0.05, 1.82),
    ("Bastos, Vigas, 19.7.6 (p. 86): VS1 tramo 1", 122.29, 30, 57, 19, 0.15, 5.15),
    ("Melges et al., Escadas, tab. 4 (p. 44): my", 4.754, 20, 9, 100, None, 1.27),
    ("Melges et al., Escadas, tab. 4 (p. 44): myb", 8.047, 20, 9, 100, None, 2.15),
    ("Gelain (2016), quadro 7 (p. 79): escada longitudinal", 46.86, 30, 16.5, 100, 0.12, 6.87),
    ("Bastos, Lajes, 3.18.5 (p. 61): negativo L2/L3", 21.77, 25, 10, 100, None, 5.44),
]


@pytest.mark.parametrize(
    "md, fck, d, bw, x_d, as_esperado",
    [caso[1:] for caso in CASOS_FLEXAO],
    ids=[caso[0] for caso in CASOS_FLEXAO],
)
def test_flexao_exemplos_resolvidos(md, fck, d, bw, x_d, as_esperado):
    res = flexao.dimensionar(md, fck, 50, d, bw, as_min=0)
    assert res.as_calc == pytest.approx(as_esperado, rel=0.03)
    if x_d is not None:
        assert res.x_d == pytest.approx(x_d, abs=0.01)


def test_flexao_gelain_linha_neutra():
    # Gelain (2016), quadro 7: x = 2,05 cm (fórmula fechada, sem tabela)
    res = flexao.dimensionar(46.86, 30, 50, 16.5, 100, as_min=0)
    assert res.x == pytest.approx(2.05, abs=0.01)


def test_escada_geometria_melges():
    # Melges et al., Escadas, item 7.2 (p. 40): s = 30 cm, e = 16,67 cm, h = 10 cm
    res = escada.dimensionar(escada.DadosEscada(
        h=3.0, espelho=16.67, piso=30, espessura=10, c=2, ca=50, fck=20,
        rev=1.0, com_acesso=True, bitola=10, bitola_sec=6.3,
    ))
    assert res.alfa == pytest.approx(29.06, abs=0.01)
    assert res.h1 == pytest.approx(11.44, abs=0.01)
    assert res.hm == pytest.approx(19.78, abs=0.01)


def dados_escada_gelain():
    # Gelain (2016), 7.1 a 7.3: 17 degraus, vão de 4,76 m, piso a piso de 3,00 m,
    # h = 19 cm, C30, CA-50, c = 2 cm, revestimento 1 kN/m², acidental 3 kN/m²
    return escada.DadosEscada(
        h=4.76, espelho=300 / 17, piso=476 / 17, espessura=19, c=2, ca=50, fck=30,
        rev=1.0, com_acesso=True, bitola=10, bitola_sec=6.3,
    )


def test_escada_momento_gelain():
    # Gelain (2016), quadro 7 (p. 79): Md = 46,86 kN·m/m
    res = escada.dimensionar(dados_escada_gelain())
    assert res.md == pytest.approx(46.86, rel=0.01)


def test_escada_altura_util_gelain():
    # Gelain (2016), quadro 7 (p. 79): d = h − c − φ/2 = 16,50 cm
    res = escada.dimensionar(dados_escada_gelain())
    assert res.d == pytest.approx(16.5)


def test_escada_armadura_minima_gelain():
    # Gelain (2016), quadro 7 (p. 79): As,mín = 0,15% · 100 · 19 = 2,85 cm²/m
    res = escada.dimensionar(dados_escada_gelain())
    assert res.flexao.as_min == pytest.approx(2.85)


def test_viga_armadura_minima_bastos():
    # Bastos, Vigas, 19.7.1 (p. 82): VS1 19 × 60, C30: As,mín = 0,15% · 19 · 60 = 1,71 cm²
    assert flexao.area_aco_minima_secao(19, 60, 30) == pytest.approx(1.71)
    # 21.6.1 (p. 139): viga 25 × 65, C45, ρmín = 0,194%: As,mín = 3,15 cm²
    assert flexao.area_aco_minima_secao(25, 65, 45) == pytest.approx(3.15, abs=0.01)


# Armadura dupla: Bastos, Flexão Normal Simples - Vigas (UNESP), item 8.3, e Carvalho e Figueiredo.
# (fonte, Md kN·m, fck, d, d', bw, M1d kN·m, A's cm², As cm², tolerância)
CASOS_ARMADURA_DUPLA = [
    # resolvido com as equações teóricas: deve bater na casa decimal
    ("8.3, 1º exemplo (p. 38): C25, 20×50, equações teóricas", 219.80, 25, 45, 3, 20, 181.47, 2.10, 13.41, 0.005),
    # resolvido com Kc,lim = 1,9 tabelado (o exato é 1,86): M1d fica 2% menor que o exato e, como
    # A's sai só de M2d = Md − M1d, A's fica ~10% maior; As total (As1 + As2) bate em 1%
    ("8.3, 2º exemplo (p. 41): C30, 14×60, coeficientes K", 259.00, 30, 54, 4, 14, 214.86, None, 13.17, 0.025),
    ("8.3, 2º exemplo (p. 42): recalculado com d = 52,9", 259.00, 30, 52.9, 4, 14, None, None, 13.39, 0.01),
    # segunda fonte, independente: Carvalho e Figueiredo Filho, Cálculo e detalhamento (4. ed.),
    # 3.7.6, exemplo 7 (p. 146-147): Mk = 45 kN·m, 12 × (d = 29), C20, d' = 3,6 cm
    ("Carvalho e Figueiredo, 3.7.6, exemplo 7 (p. 147): C20, bw = 12", 63.0, 20, 29, 3.6, 12, 36.19, 2.43, 5.93, 0.005),
]


@pytest.mark.parametrize(
    "md, fck, d, d_linha, bw, m1d, as_comp, as_tracao, tol",
    [caso[1:] for caso in CASOS_ARMADURA_DUPLA],
    ids=[caso[0] for caso in CASOS_ARMADURA_DUPLA],
)
def test_armadura_dupla_bastos(md, fck, d, d_linha, bw, m1d, as_comp, as_tracao, tol):
    res = flexao.dimensionar(md, fck, 50, d, bw, as_min=0, d_linha=d_linha)
    assert res.armadura_dupla and res.x_d == pytest.approx(0.45)
    assert res.tensao_comp == pytest.approx(50 / 1.15)  # d'/d ≈ 0,07: A's escoa (tabela A-5: 435 MPa)
    if m1d is not None:
        assert res.momento_limite == pytest.approx(m1d, rel=tol)
    if as_comp is not None:
        assert res.as_comp == pytest.approx(as_comp, rel=max(tol, 0.01))
    assert res.as_calc == pytest.approx(as_tracao, rel=max(tol, 0.01))
