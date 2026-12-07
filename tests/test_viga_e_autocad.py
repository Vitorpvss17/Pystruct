import pytest

from pystruct.calculo import armadura, viga
from pystruct.export import autocad

# Viga.scr gerado pela versão original: viga 20x60, c = 3, estribo 0,5 cm, barras de 10 mm.
# Na versão original algumas linhas saíam como "CIRCLE" (sem "_"); aqui todas usam "_CIRCLE".
SCRIPT_ORIGINAL = """_RECTANGLE 0,0 20.0,60.0 _RECTANGLE 3.0,3.0 17.0,57.0 _RECTANGLE 3.5,3.5 16.5,56.5
_CIRCLE 4.0,4.0 0.5 _CIRCLE 7.28,4.0 0.5 _CIRCLE 10.56,4.0 0.5 _CIRCLE 13.84,4.0 0.5
_CIRCLE 4.0,7.0 0.5 _CIRCLE 7.28,7.0 0.5 _CIRCLE 10.56,7.0 0.5 _CIRCLE 13.84,7.0 0.5
_CIRCLE 4.0,10.0 0.5 _CIRCLE 7.28,10.0 0.5"""


def _tokens(script):
    """Separa comandos e números para comparar com tolerância."""
    saida = []
    for tok in script.split():
        if tok.startswith("_"):
            saida.append(tok)
        else:
            saida.extend(float(v) for v in tok.split(","))
    return saida


def test_distribuicao_em_camadas():
    dist = armadura.distribuir_barras_viga(as_=7.5, bitola_mm=10, bw=20, c=3, fit=0.5)
    assert dist.n_barras == 10
    assert dist.ah == pytest.approx(2.28)
    assert dist.av == pytest.approx(2.0)
    assert dist.barras_por_camada == 4
    assert dist.barras_em_cada_camada() == [4, 4, 2]


def test_script_autocad_igual_ao_original():
    dist = armadura.distribuir_barras_viga(as_=7.5, bitola_mm=10, bw=20, c=3, fit=0.5)
    script = autocad.script_secao_viga(base=20, altura=60, c=3, fit=0.5, bitola_mm=10, distribuicao=dist)
    assert _tokens(script) == pytest.approx(_tokens(SCRIPT_ORIGINAL))


def test_viga_nao_cabe_nenhuma_barra():
    with pytest.raises(ValueError):
        armadura.distribuir_barras_viga(as_=5, bitola_mm=10, bw=5, c=3, fit=0.5)


def test_dimensionar_secao_viga():
    dados = viga.DadosSecaoViga(mk=50, fck=25, altura=50, base=20, c=3, fil=1.25, fit=0.5, ca=50, bitola=12.5)
    res = viga.dimensionar(dados)
    assert res.md == pytest.approx(70)
    assert res.d == pytest.approx(50 - 3 - 0.5 - 1.25 / 2)
    assert res.flexao.ductil
    assert res.distribuicao.n_barras * armadura.area_barra(12.5) >= res.flexao.as_calc


def test_barras_da_viga_respeitam_as_min():
    dados = viga.DadosSecaoViga(mk=10, fck=25, altura=60, base=25, c=3, fil=1.25, fit=0.5, ca=50, bitola=10)
    res = viga.dimensionar(dados)
    assert res.flexao.as_calc < res.flexao.as_min == pytest.approx(0.0015 * 25 * 60)
    assert res.distribuicao.n_barras * armadura.area_barra(10) >= res.flexao.as_min


def test_viga_com_armadura_dupla():
    dados = viga.DadosSecaoViga(mk=180, fck=25, altura=50, base=20, c=2.5, fil=1.6, fit=0.5, ca=50, bitola=16)
    res = viga.dimensionar(dados)
    assert res.d_linha == pytest.approx(2.5 + 0.5 + 0.8)
    assert res.flexao.armadura_dupla
    assert res.n_barras_comp * armadura.area_barra(16) >= res.flexao.as_comp
    assert res.distribuicao.n_barras * armadura.area_barra(16) >= res.flexao.as_calc
    assert res.as_max == pytest.approx(0.04 * 20 * 50) and res.taxa_maxima_ok


def test_viga_acima_da_taxa_maxima():
    dados = viga.DadosSecaoViga(mk=400, fck=25, altura=50, base=20, c=2.5, fil=1.6, fit=0.5, ca=50, bitola=16)
    res = viga.dimensionar(dados)
    assert res.flexao.armadura_dupla and not res.taxa_maxima_ok


def test_d_considera_varias_camadas():
    # 14 × 50, φ 16: só cabem 2 barras por camada; com d de uma camada a armadura sairia menor
    dados = viga.DadosSecaoViga(mk=120, fck=25, altura=50, base=14, c=2, fil=1.6, fit=0.5, ca=50, bitola=16)
    res = viga.dimensionar(dados)
    dist = res.distribuicao
    assert dist.n_camadas > 1
    assert res.d_uma_camada == pytest.approx(50 - 2 - 0.5 - 0.8)
    # CG das camadas: a primeira a 3,3 cm da face, as seguintes a cada φ + av = 1,6 + 2,0
    camadas = dist.barras_em_cada_camada()
    acg = sum(n * (3.3 + i * 3.6) for i, n in enumerate(camadas)) / sum(camadas)
    assert res.d == pytest.approx(50 - acg)
    assert res.d < res.d_uma_camada
    # convergiu: redimensionar com esse d dá a mesma distribuição
    de_novo = armadura.distribuir_barras_viga(
        viga.flexao.dimensionar(res.md, 25, 50, res.d, 14, res.flexao.as_min, d_linha=res.d_linha).as_adotada,
        16, 14, 2, 0.5,
    )
    assert de_novo.n_barras == dist.n_barras
    # e a armadura é maior que a calculada com d de uma camada
    uma = viga.flexao.dimensionar(res.md, 25, 50, res.d_uma_camada, 14, res.flexao.as_min, d_linha=res.d_linha)
    assert res.flexao.as_calc > uma.as_calc


def test_uma_camada_nao_muda_d():
    dados = viga.DadosSecaoViga(mk=50, fck=25, altura=50, base=20, c=3, fil=1.25, fit=0.5, ca=50, bitola=12.5)
    res = viga.dimensionar(dados)
    assert res.distribuicao.n_camadas == 1 and res.d == res.d_uma_camada
