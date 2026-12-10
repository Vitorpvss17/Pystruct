"""Histórico de cálculo: o passo a passo confere com o resultado e aparece na tela e na memória."""
import math
import re

import pytest

from pystruct.app.componentes import PainelHistorico
from pystruct.app.tela_laje import TelaLaje
from pystruct.app.tela_laje_inclinada import TelaEscada, TelaRampa
from pystruct.app.tela_pavimento import TelaPavimento
from pystruct.app.tela_viga import TelaViga
from pystruct.calculo import cisalhamento, escada, flecha, flecha_viga, laje, pavimento, rampa, viga, viga_continua
from pystruct.calculo.laje import A, E, L
from pystruct.historico import Etapa, Passo, texto_historico
from pystruct.historico.base import n
from pystruct.historico.inclinada import historico_escada, historico_rampa
from pystruct.historico.laje import historico_laje, historico_pavimento
from pystruct.historico.viga import historico_analise, historico_secao

NUMERO = re.compile(r"-?\d+(?:\.\d{3})*(?:,\d+)?(?:e[+-]\d+)?")


def numeros(texto: str) -> list[float]:
    """Números de um texto com vírgula decimal e ponto de milhar."""
    return [float(m.replace(".", "").replace(",", ".")) if "e" not in m else float(m.replace(",", "."))
            for m in NUMERO.findall(texto)]


def passos(etapas: list[Etapa]) -> list[Passo]:
    return [p for e in etapas for p in e.passos]


def passo(etapas: list[Etapa], titulo: str) -> Passo:
    return next(p for p in passos(etapas) if p.titulo.startswith(titulo))


def etapa(etapas: list[Etapa], titulo: str) -> Etapa:
    return next(e for e in etapas if e.titulo.startswith(titulo))


def valor(p: Passo) -> float:
    """Primeiro número do resultado, depois do "=" do símbolo."""
    return numeros(p.resultado.split("=", 1)[-1])[0]


def conferir_texto(etapas: list[Etapa]) -> None:
    """Todo passo tem conteúdo e os números saem com vírgula decimal, sem nan."""
    assert etapas
    for e in etapas:
        assert e.titulo and e.passos, e.titulo
        for p in e.passos:
            assert p.titulo and p.linhas(), p.titulo
            for linha in [*p.linhas(), p.nota]:
                assert not re.search(r"\b(nan|inf)\b", linha), linha
            for linha in p.linhas():  # a nota cita itens da norma (12.3.3)
                # ponto decimal (não de milhar) indica número sem formatar
                assert not re.search(r"\d\.\d(?!\d\d)", linha), linha


# rampa e escada

DADOS_RAMPA = rampa.DadosRampa(v=0.3, h=1.2, espessura=20, c=2.5, ca=50, fck=25, rev=1, bitola=10, bitola_sec=6.3)
DADOS_ESCADA = escada.DadosEscada(h=3, espelho=17.5, piso=28, espessura=10, c=2.5, ca=50, fck=25, rev=1,
                                  com_acesso=True, bitola=10, bitola_sec=6.3)


def test_rampa_passo_a_passo():
    res = rampa.dimensionar(DADOS_RAMPA)
    h = historico_rampa(DADOS_RAMPA, res)
    conferir_texto(h)
    assert [e.titulo for e in h] == ["Geometria", "Cargas e momento", "Materiais", "Flexão da faixa de 1 m",
                                     "Armadura principal", "Armadura secundária (distribuição)"]
    assert valor(passo(h, "Inclinação")) == pytest.approx(res.alfa, abs=0.01)
    assert valor(passo(h, "Carga de cálculo")) == pytest.approx(res.carga, abs=1e-3)
    assert valor(passo(h, "Momento de cálculo")) == pytest.approx(res.md, abs=1e-3)
    assert valor(passo(h, "Linha neutra")) == pytest.approx(res.flexao.x, abs=1e-3)
    assert valor(passo(h, "Área de aço adotada")) == pytest.approx(res.flexao.as_adotada, abs=1e-3)
    assert passo(h, "Armadura adotada").resultado == res.principal.descricao()


def test_coeficientes_da_linha_neutra_mostrados_resolvem_a_equacao():
    res = rampa.dimensionar(DADOS_RAMPA)
    a, b, c = numeros(passo(historico_rampa(DADOS_RAMPA, res), "Linha neutra").calculo)[:3]
    x = res.flexao.x
    assert a * x ** 2 - b * x + c == pytest.approx(0, abs=0.5)


def test_escada_passo_a_passo():
    res = escada.dimensionar(DADOS_ESCADA)
    h = historico_escada(DADOS_ESCADA, res)
    conferir_texto(h)
    assert valor(passo(h, "Espessura média")) == pytest.approx(res.hm, abs=0.01)
    assert "3,0 kN/m²" in passo(h, "Sobrecarga").resultado
    assert valor(passo(h, "Momento de cálculo")) == pytest.approx(res.md, abs=1e-3)


def test_armadura_da_escada_recusada_aparece_como_alerta():
    dados = escada.DadosEscada(**{**vars(DADOS_ESCADA), "h": 1, "bitola": 20})
    res = escada.dimensionar(dados)
    assert not res.principal.permitido
    adotada = etapa(historico_escada(dados, res), "Armadura principal").passos[-1]
    assert adotada.alerta and adotada.resultado == res.principal.motivo


# viga

SECAO = viga.DadosSecaoViga(mk=72.091, fck=25, altura=50, base=15, c=2.5, fit=0.5, ca=50, bitola=12.5)


def test_viga_com_duas_camadas_mostra_o_cg():
    res = viga.dimensionar(SECAO)
    h = historico_secao(SECAO, res)
    conferir_texto(h)
    assert res.distribuicao.n_camadas == 2
    assert valor(passo(h, "Centro de gravidade")) == pytest.approx(SECAO.altura - res.d, abs=0.01)
    assert valor(passo(h, "Altura útil até o CG")) == pytest.approx(res.d, abs=0.01)
    assert "armadura simples" in passo(h, "Momento limite").nota
    assert valor(passo(h, "Barras por camada")) == res.distribuicao.barras_por_camada


def test_viga_com_armadura_dupla():
    dados = viga.DadosSecaoViga(mk=250, fck=25, altura=50, base=20, c=2.5, fit=0.5, ca=50, bitola=16)
    res = viga.dimensionar(dados)
    assert res.flexao.armadura_dupla
    h = historico_secao(dados, res)
    conferir_texto(h)
    assert "armadura dupla" in passo(h, "Momento limite").nota
    assert valor(passo(h, "Momento limite")) == pytest.approx(res.flexao.momento_limite, abs=1e-3)
    assert valor(passo(h, "Armadura comprimida")) == pytest.approx(res.flexao.as_comp, abs=1e-3)
    assert valor(passo(h, "Armadura tracionada total")) == pytest.approx(res.flexao.as_calc, abs=1e-3)
    # As = As1 + As2 com os valores mostrados
    as1 = valor(passo(h, "Armadura tracionada do concreto"))
    as2 = valor(passo(h, "Armadura tracionada do binário"))
    assert as1 + as2 == pytest.approx(res.flexao.as_calc, abs=2e-3)
    assert valor(passo(h, "Barras comprimidas")) == res.n_barras_comp


@pytest.mark.parametrize("modelo, theta, reducao", [(1, 45.0, None), (2, 30.0, (25.0, 20.0))])
def test_estribos_passo_a_passo(modelo, theta, reducao):
    res = viga.dimensionar(SECAO)
    red = cisalhamento.reducao_apoio(*reducao, res.d) if reducao else 0.0
    est = cisalhamento.dimensionar(90, SECAO.fck, SECAO.base, res.d, 50, SECAO.fit, 2, SECAO.c,
                                   modelo=modelo, theta=theta, reducao=red)
    h = historico_secao(SECAO, res, (90, 50, 2, est, reducao))
    conferir_texto(h)
    cortante = etapa(h, "Força cortante")
    assert valor(passo([cortante], "Resistência das bielas")) == pytest.approx(est.vrd2, abs=0.01)
    assert valor(passo([cortante], "Armadura transversal calculada")) == pytest.approx(est.asw, abs=1e-3)
    assert valor(passo([cortante], "Espaçamento adotado")) == est.espacamento
    if modelo == 2:
        assert valor(passo([cortante], "Parcela do concreto no Modelo II")) == pytest.approx(est.vc, abs=0.01)
        assert valor(passo([cortante], "Cortante reduzido")) == pytest.approx(est.vsd_armadura, abs=0.01)
    else:
        assert not any(p.titulo.startswith("Redução") for p in cortante.passos)


def test_bielas_esmagadas_encerram_os_estribos():
    res = viga.dimensionar(SECAO)
    est = cisalhamento.dimensionar(400, SECAO.fck, SECAO.base, res.d, 50, SECAO.fit, 2, SECAO.c)
    cortante = etapa(historico_secao(SECAO, res, (400, 50, 2, est, None)), "Força cortante")
    assert cortante.passos[-1].titulo == "Verificação das bielas" and cortante.passos[-1].alerta


def _rigidez_pelos_passos(etapas: list[Etapa], f) -> float:
    """(EI)eq refeita com Ic e III mostrados no histórico."""
    ic = valor(passo(etapas, "Momento de inércia da seção bruta"))
    iii = valor(passo(etapas, "Inércia da seção fissurada"))
    r = (f.mr / f.ma) ** 3
    return valor(passo(etapas, "Módulo de elasticidade")) * (r * ic + (1 - r) * iii)


def test_flecha_da_viga_confere_com_o_resultado():
    analise = viga_continua.analisar([20, 25], [5, 6], 30e6, 26785)
    res = viga.dimensionar(SECAO)
    dados = flecha_viga.DadosFlechaViga(fck=25, base=15, altura=50, d=res.d, as_tracao=6.136, as_comp=0.8,
                                        d_linha=res.d_linha, fracao_variavel=0.4)
    f = flecha_viga.verificar(analise, 1, dados)
    h = historico_secao(SECAO, res, flecha_vao=(f, dados, analise, 1))
    conferir_texto(h)
    fl = etapa(h, "Flecha do vão 2")
    assert f.fissurada and "A's" in passo([fl], "Linha neutra no estádio II").formula
    assert _rigidez_pelos_passos([fl], f) == pytest.approx(f.rigidez, rel=1e-3)
    assert valor(passo([fl], "Fator da flecha diferida")) == pytest.approx(f.fator_diferida, abs=1e-3)
    assert valor(passo([fl], "Flecha total")) == pytest.approx(f.total, abs=1e-3)
    assert passo([fl], "Verificação").alerta == (not f.atende)


def test_analise_da_viga_continua():
    res = viga_continua.analisar([20, 25, 15], [5, 6, 4], 30e6, 26785,
                                 balanco_esq=viga_continua.Balanco(10, 1.5), balanco_dir=viga_continua.Balanco(5, 1))
    h = historico_analise(res, 30e6, 26785)
    conferir_texto(h)
    assert [e.titulo for e in h][:2] == ["Balanços", "Momentos de engastamento perfeito"]
    for k in (1, 2):
        assert valor(passo(h, f"Apoio {k + 1}")) == pytest.approx(res.momentos_apoio[k], abs=1e-3)
    for k in range(3):
        assert valor(passo(h, f"Vão {k + 1}: momento positivo")) == pytest.approx(res.momentos_positivos[k], abs=1e-3)
    soma_r, soma_q = numeros(passo(h, "Conferência do equilíbrio").resultado)
    assert soma_r == pytest.approx(soma_q)
    # M2 refeito com os números mostrados no passo
    m_dir, tres, ei, comp, d1 = numeros(passo(h, "Apoio 2").calculo)[1:6]
    assert m_dir + tres * ei / comp * d1 == pytest.approx(res.momentos_apoio[1], rel=1e-3)


def test_viga_de_um_vao_nao_monta_sistema():
    h = historico_analise(viga_continua.analisar([10], [4], 30e6, 26785), 30e6, 26785)
    assert not any(e.titulo.startswith("Sistema") for e in h)
    assert valor(passo(h, "Vão 1: momento positivo")) == pytest.approx(20)


# laje

def dados_laje(**kw) -> laje.DadosLaje:
    base = dict(lx=4, ly=5, espessura=10, c=2, fck=25, ca=50, revestimento=1, acidental=1.5, bitola=8, bitola_sec=5)
    return laje.DadosLaje(**{**base, **kw})


def test_laje_de_bares_confere_coeficientes():
    dados = dados_laje(x1=E)
    res = laje.dimensionar(dados)
    h = historico_laje(dados, res)
    conferir_texto(h)
    assert "tipo 2B" in passo(h, "Tipo da laje").resultado
    mu, p, lx = numeros(passo(h, "Momento positivo na direção lx").calculo)[:3]
    assert mu * p * lx ** 2 / 100 == pytest.approx(res.mx, abs=2e-3)
    assert valor(passo(h, "Momento negativo")) == pytest.approx(res.mx_neg, abs=1e-3)
    assert valor(passo(h, "Reação na borda esquerda")) == pytest.approx(res.reacoes["x1"], abs=1e-3)
    assert valor(passo(h, "Armadura mínima (positiva")) == pytest.approx(0.67 * 1.5, abs=1e-3)
    assert valor(passo(h, "Flecha total")) == pytest.approx(res.flecha.total, abs=1e-3)


def test_laje_fissurada_refaz_a_rigidez_de_branson():
    dados = dados_laje(lx=6, ly=7, espessura=10, acidental=3)
    res = laje.dimensionar(dados)
    assert res.flecha.fissurada
    fl = etapa(historico_laje(dados, res), "Flecha")
    assert _rigidez_pelos_passos([fl], res.flecha) == pytest.approx(res.flecha.rigidez, rel=1e-3)
    assert valor(passo([fl], "Flecha imediata")) == pytest.approx(res.flecha.imediata, abs=1e-3)


def test_laje_com_vaos_invertidos_avisa_a_orientacao():
    dados = dados_laje(lx=5, ly=4, y1=E)
    res = laje.dimensionar(dados)
    h = historico_laje(dados, res)
    assert "vertical" in passo(h, "Orientação dos vãos").resultado
    assert any("bordas inferior/superior" in e.titulo for e in h)


def test_balanco_com_carga_na_ponta():
    dados = dados_laje(lx=1.5, ly=5, x1=E, x2=L, carga_borda_livre=2)
    res = laje.dimensionar(dados)
    h = historico_laje(dados, res)
    conferir_texto(h)
    assert valor(passo(h, "Negativo com a carga linear")) == pytest.approx(res.mx_neg, abs=1e-3)
    assert "2 · l (balanço)" in passo(h, "Flecha limite").formula
    assert valor(passo(h, "Flecha total")) == pytest.approx(res.flecha.total, abs=1e-3)


def test_laje_em_uma_direcao_com_parede():
    parede = laje.Parede(13, 0.15, 2.8, 2)
    dados = dados_laje(lx=2, ly=6, x1=E, parede=parede)
    res = laje.dimensionar(dados)
    h = historico_laje(dados, res)
    conferir_texto(h)
    assert valor(passo(h, "Carga da parede na região")) == pytest.approx(res.g_parede, abs=1e-3)
    regiao = etapa(h, "Região com parede: cargas")
    assert valor(passo([regiao], "Carga total na região")) == pytest.approx(res.regiao_parede.p, abs=1e-3)
    assert valor(passo([regiao], "Momento positivo")) == pytest.approx(res.regiao_parede.mx, abs=1e-3)
    assert any(e.titulo == "Região com parede: flecha" for e in h)


def test_laje_com_borda_livre():
    dados = dados_laje(lx=4, ly=5, y2=L)
    res = laje.dimensionar(dados)
    h = historico_laje(dados, res)
    conferir_texto(h)
    assert f"caso {res.tipo}" in passo(h, "Laje com borda livre").titulo
    assert passo(h, "Flecha não verificada").alerta
    p, lx, ly, m = numeros(passo(h, "Momento positivo no meio da borda livre").calculo)[:4]
    assert p * lx * ly / m == pytest.approx(res.borda_livre.mr, abs=2e-3)


def test_detalhamento_no_historico_da_tela_de_laje():
    tela = TelaLaje()
    for nome, v in dict(horizontal="4", vertical="5", espessura="10", c="2", fck="25", revestimento="1",
                        acidental="1,5", bitola="8", bitola_sec="5").items():
        tela.campos[nome].value = v
    tela.vinculos["esquerda"].value = "engastada"
    tela.calcular()
    h = tela.resultado.historico.etapas
    detalhe = etapa(h, "Detalhamento")
    assert [p.titulo.split(":")[0] for p in detalhe.passos if p.titulo.startswith("N")] == \
        [f"N{p.numero}" for p in tela.posicoes]
    total = sum(p.massa for p in tela.posicoes)
    assert f"total = {n(total, 1)} kg" in detalhe.passos[-1].resultado


# pavimento

def test_pavimento_compatibiliza_no_historico():
    tela = TelaPavimento()
    tela.carregar_exemplo()
    tela.calcular()
    assert tela.resultado.erro is None
    h = tela.resultado.historico.etapas
    conferir_texto(h)
    compat = etapa(h, "Compatibilização")
    res = tela.res
    regra = [p for p in compat.passos if p.formula.startswith("X = máx")]
    compatibilizados = [c for c in res.compatibilizacoes if c.compatibilizado]
    assert len(regra) == len(compatibilizados) > 0
    for p, c in zip(regra, compatibilizados):
        assert p.titulo.startswith(f"{c.laje_a} ({c.borda_a}) / {c.laje_b} ({c.borda_b})")
        maior, xa, xb = numeros(p.calculo)[1:4]
        assert max(0.8 * maior, (xa + xb) / 2) == pytest.approx(abs(c.x), abs=2e-3)
    corrigidas = [e for e in h if e.titulo.endswith("positivos compatibilizados")]
    assert corrigidas
    for e in corrigidas:
        nome = e.titulo.split(" - ")[0]
        item = res.lajes[nome]
        for p in e.passos:
            if p.titulo.startswith("Positivo na direção x"):
                assert valor(p) == pytest.approx(item.mx, abs=1e-3)


# tela e memória

def test_painel_aparece_so_com_resultado():
    tela = TelaRampa()
    painel = tela.resultado.historico
    assert not painel.visible
    for nome, v in dict(v="0,3", h="1,2", espessura="20", c="2,5", ca="50", fck="25", rev="1", bitola="10",
                        bitola_sec="6,3").items():
        tela.campos[nome].value = v
    tela.calcular()
    assert painel.visible and len(painel.etapas) == 6
    tela.campos["h"].value = "0"
    tela.calcular()
    assert not painel.visible and painel.etapas == []


class _Evento:
    def __init__(self, data):
        self.data = data


def test_painel_monta_as_etapas_ao_abrir():
    painel = PainelHistorico()
    painel.mostrar([Etapa("Materiais", [Passo("fcd", resultado="fcd = 1 kN/cm²")])])
    assert not painel.controls  # nada é montado enquanto está fechado
    painel._alternar(_Evento(True))
    assert len(painel.controls) == 1
    tile = painel.controls[0]
    assert tile.expanded and len(tile.controls) == 1
    # com o painel aberto, um novo cálculo já aparece montado
    painel.mostrar([Etapa(str(i), [Passo("p", resultado="x")]) for i in range(20)])
    assert len(painel.controls) == 20
    fechada = painel.controls[0]
    assert not fechada.expanded and not fechada.controls  # muitas etapas: começam fechadas
    fechada._alternar(_Evento("true"))
    assert len(fechada.controls) == 1


def test_memoria_traz_o_historico():
    tela = TelaEscada()
    for nome, v in dict(h="3", espelho="17,5", piso="28", espessura="10", c="2,5", ca="50", fck="25", rev="1",
                        bitola="10", bitola_sec="6,3").items():
        tela.campos[nome].value = v
    tela.calcular()
    texto = tela.resultado.texto_memoria()
    assert "HISTÓRICO DE CÁLCULO (PASSO A PASSO)" in texto
    assert "1. GEOMETRIA" in texto and "  2.4 Momento de cálculo (vão biapoiado)" in texto
    assert texto.index("RESULTADOS") < texto.index("HISTÓRICO") < texto.index("REFERÊNCIAS")


def test_texto_marca_alertas():
    linhas = texto_historico([Etapa("X", [Passo("Verificação", resultado="não atende", alerta=True)])])
    assert "  1.1 Verificação  (!)" in linhas


def test_viga_tela_mostra_historico_da_analise_e_da_secao():
    tela = TelaViga()
    a = tela.analise
    a.adicionar_vao()
    for campos, (q, comp) in zip(a.vaos, [("20", "5"), ("25", "6")]):
        campos["q"].value, campos["L"].value = q, comp
    a.calcular()
    assert a.historico.visible and a.historico in a.saida.controls
    a.escolha_momento.value = "Vão 2 (positivo)"
    a.enviar_esforcos()
    d = tela.dimensionamento
    for nome, v in dict(altura="50", base="15", c="2,5", fck="25", ca="50", fit="0,5", bitola="12,5",
                        ca_estribo="50", ramos="2").items():
        d.campos[nome].value = v
    d.calcular()
    titulos = [e.titulo for e in d.resultado.historico.etapas]
    assert titulos[-2:] == ["Força cortante (Modelo I)", "Flecha do vão 2"]
    assert "HISTÓRICO" in d.resultado.texto_memoria()


def test_numeros_do_helper():
    assert numeros("x = 1.234.567 ; y = -0,25 ; z = 8,036e+11") == [1234567, -0.25, 8.036e11]
    assert math.isclose(numeros("12,5")[0], 12.5)
    assert flecha.ES == 21000.0  # o histórico usa Es = 21000 kN/cm² nos textos
    assert pavimento.FATOR_MAIOR == 0.8 and isinstance(A, laje.Vinculo)
