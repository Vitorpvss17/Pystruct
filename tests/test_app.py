"""Testes das telas Flet, sem abrir janela: o Flet só atualiza a tela ao fim dos eventos."""
import flet.canvas as cv
import pytest

from pystruct.app import desenho_laje, desenho_viga
from pystruct.app.tela_laje import TelaLaje
from pystruct.app.tela_laje_inclinada import TelaEscada, TelaRampa
from pystruct.app.tela_pavimento import TelaPavimento
from pystruct.app.tela_viga import TelaViga
from pystruct.calculo import armadura, cisalhamento, escada, flecha_viga, laje, rampa, viga, viga_continua
from pystruct.formatacao import formatar

RAMPA = dict(v="0,3", h="1,2", espessura="20", c="2,5", ca="50", fck="25", rev="1", bitola="10", bitola_sec="6,3")
ESCADA = dict(h="3", espelho="17,5", piso="28", espessura="10", c="2,5", ca="50", fck="25",
              rev="1", bitola="10", bitola_sec="6,3")


def preencher(tela, valores):
    for nome, valor in valores.items():
        tela.campos[nome].value = valor


def linha(tela, rotulo):
    return next(l for l in tela.resultado.linhas if l.rotulo == rotulo)


def test_rampa_mostra_o_mesmo_md_do_back_end():
    tela = TelaRampa()
    preencher(tela, RAMPA)
    tela.calcular()
    assert tela.resultado.erro is None
    esperado = rampa.dimensionar(rampa.DadosRampa(v=0.3, h=1.2, espessura=20, c=2.5, ca=50, fck=25,
                                                  rev=1, bitola=10, bitola_sec=6.3))
    assert linha(tela, "Md").valor == pytest.approx(esperado.md)
    assert linha(tela, "Md").texto() == f"{esperado.md:.3f} kN·m/m".replace(".", ",")


def test_rampa_mostra_quando_as_min_governa():
    tela = TelaRampa()
    preencher(tela, {**RAMPA, "v": "0,1", "h": "0,5", "espessura": "60"})
    tela.calcular()
    assert linha(tela, "Área de aço").valor == f"{formatar(0.0015 * 100 * 60)} cm²/m (As,mín)"
    assert not linha(tela, "Armadura principal").alerta


def test_escada_usa_o_switch_de_acesso():
    tela = TelaEscada()
    preencher(tela, ESCADA)
    tela.calcular()
    com = linha(tela, "Md").valor
    tela.acesso.value = False
    tela.calcular()
    sem = linha(tela, "Md").valor
    dados = dict(h=3, espelho=17.5, piso=28, espessura=10, c=2.5, ca=50, fck=25, rev=1, bitola=10, bitola_sec=6.3)
    assert com == pytest.approx(escada.dimensionar(escada.DadosEscada(com_acesso=True, **dados)).md)
    assert sem == pytest.approx(escada.dimensionar(escada.DadosEscada(com_acesso=False, **dados)).md)


def test_campos_invalidos_ficam_marcados():
    tela = TelaRampa()
    preencher(tela, {**RAMPA, "fck": "abc", "c": ""})
    tela.calcular()
    assert tela.resultado.erro == "Corrija os campos marcados."
    assert tela.campos["fck"].error and tela.campos["c"].error
    assert tela.campos["v"].error is None

    # corrigir o campo apaga a marcação
    tela.campos["fck"]._limpar_erro()
    assert tela.campos["fck"].error is None


def test_erro_do_calculo_aparece_no_cartao():
    tela = TelaRampa()
    preencher(tela, {**RAMPA, "h": "0"})
    tela.calcular()
    assert tela.resultado.erro == "A distância horizontal deve ser maior que zero"
    assert tela.resultado.linhas == []


def test_aviso_quando_secao_nao_e_ductil():
    tela = TelaEscada()
    preencher(tela, {**ESCADA, "h": "4"})  # x/d ≈ 0,55
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "x/d").alerta


# viga

def preencher_vao(analise, k, q, L):
    analise.vaos[k]["q"].value = q
    analise.vaos[k]["L"].value = L


def textos(formas):
    return [f.value for f in formas if isinstance(f, cv.Text)]


def test_viga_vao_sem_comprimento():
    analise = TelaViga().analise
    preencher_vao(analise, 0, "10", "0")
    analise.calcular()
    assert "positivo" in analise.erro
    assert analise.botao_memoria.disabled


def test_viga_balanco_ligado_sem_carga_marca_o_campo():
    analise = TelaViga().analise
    preencher_vao(analise, 0, "10", "4")
    analise.bal_esq.chave.value = True
    analise.bal_esq._alternar()
    assert not analise.bal_esq.campos["q"].disabled
    analise.calcular()
    assert analise.erro == "Corrija os campos marcados."
    assert analise.bal_esq.campos["q"].error

    # desligar o balanço volta a permitir o cálculo
    analise.bal_esq.chave.value = False
    analise.bal_esq._alternar()
    analise.calcular()
    assert analise.erro is None and analise.resultado is not None


def test_viga_adicionar_e_remover_vaos():
    analise = TelaViga().analise
    assert analise.botao_remover.disabled
    analise.adicionar_vao()
    analise.adicionar_vao()
    assert len(analise.vaos) == len(analise.linhas_vaos.controls) == 3
    assert textos(analise.esquema.canvas.shapes) == ["vão 1", "vão 2", "vão 3"]
    analise.remover_vao()
    analise.remover_vao()
    analise.remover_vao()  # o último vão não é removido
    assert len(analise.vaos) == 1 and analise.botao_remover.disabled


def test_viga_momento_da_analise_vai_para_o_dimensionamento():
    tela = TelaViga()
    analise = tela.analise
    analise.adicionar_vao()
    preencher_vao(analise, 0, "10", "4")
    preencher_vao(analise, 1, "10", "4")
    analise.bal_dir.chave.value = True
    analise.bal_dir._alternar()
    analise.bal_dir.campos["q"].value = "10"
    analise.bal_dir.campos["L"].value = "1"
    analise.calcular()
    assert analise.erro is None

    esperado = viga_continua.analisar([10, 10], [4, 4], 30e6, 26785, balanco_dir=viga_continua.Balanco(10, 1))
    assert analise.resultado.momentos_apoio == pytest.approx(esperado.momentos_apoio)
    assert len(analise.tabela.rows) == 3
    assert analise.tabela.rows[1].cells[1].content.value == formatar(esperado.momentos_apoio[1])

    # diagrama com os valores dos apoios e dos máximos positivos
    rotulos = textos(analise.diagrama.canvas.shapes)
    assert formatar(esperado.momentos_apoio[1], 2) in rotulos
    assert formatar(esperado.momentos_positivos[0], 2) in rotulos
    # diagrama de cortantes com os dois lados de cada apoio, inclusive o do balanço
    rotulos_v = textos(analise.diagrama_v.canvas.shapes)
    for v_e, v_d in esperado.cortantes_apoios:
        for v in (v_e, v_d):
            if v is not None:
                assert formatar(v, 2) in rotulos_v

    # o maior momento em módulo vem pré-selecionado: apoio central de 2 vãos iguais
    assert analise.escolha_momento.value == "Apoio 2 (negativo)"
    # e o maior cortante: à esquerda do apoio central (o balanço alivia o vão 2)
    v_esq, v_dir = esperado.cortantes_apoios[1]
    assert abs(v_esq) > abs(v_dir)
    assert analise.escolha_cortante.value == "Apoio 2, à esquerda"
    assert analise.tabela.rows[1].cells[2].content.value == formatar(v_esq)
    assert analise.tabela.rows[0].cells[2].content.value == ""  # apoio 1 sem balanço
    assert analise.tabela.rows[2].cells[3].content.value == formatar(esperado.balanco_dir.q * esperado.balanco_dir.L)
    analise.enviar_esforcos()
    dim = tela.dimensionamento
    assert dim.mk.valor() == pytest.approx(abs(esperado.momentos_apoio[1]), abs=1e-3)
    assert "Apoio 2" in dim.mk.helper
    assert dim.vk.valor() == pytest.approx(abs(v_esq), abs=1e-3)
    assert dim.vk.helper == "da análise: Apoio 2, à esquerda"
    assert dim.reducao["q"].value == formatar(10)  # carga do vão 1, à esquerda do apoio 2
    assert tela.abas.selected_index == 1

    # editar Mk à mão apaga a indicação de origem
    dim.mk.value = "50"
    dim._mk_alterado()
    assert dim.mk.helper is None


SECAO = dict(mk="80", fck="25", altura="50", base="20", c="2,5", fit="0,5", ca="50", bitola="16")


def test_viga_dimensionamento_igual_ao_back_end():
    dim = TelaViga().dimensionamento
    preencher(dim, SECAO)
    dim.calcular()
    assert dim.resultado.erro is None and not dim.botao_autocad.disabled
    esperado = viga.dimensionar(viga.DadosSecaoViga(mk=80, fck=25, altura=50, base=20, c=2.5,
                                                    fit=0.5, ca=50, bitola=16))
    assert linha(dim, "Md").valor == pytest.approx(esperado.md)
    assert linha(dim, "Área de aço calculada").valor == pytest.approx(esperado.flexao.as_calc)
    assert linha(dim, "Área de aço adotada").valor == pytest.approx(esperado.flexao.as_adotada)
    assert linha(dim, "Número de barras").valor.startswith(str(esperado.distribuicao.n_barras))


def test_viga_armadura_dupla_na_tela():
    dim = TelaViga().dimensionamento
    preencher(dim, {**SECAO, "mk": "180"})
    dim.calcular()
    assert dim.resultado.erro is None
    esperado = viga.dimensionar(viga.DadosSecaoViga(mk=180, fck=25, altura=50, base=20, c=2.5,
                                                    fit=0.5, ca=50, bitola=16))
    assert not linha(dim, "x/d").alerta
    assert linha(dim, "Área de aço comprimida A's").valor == pytest.approx(esperado.flexao.as_comp)
    assert linha(dim, "Barras comprimidas").valor == f"{esperado.n_barras_comp} φ 16,0 mm"

    preencher(dim, {**SECAO, "mk": "400"})
    dim.calcular()
    assert linha(dim, "As + A's").alerta


def test_viga_flecha_do_vao_vindo_da_analise():
    tela = TelaViga()
    analise, dim = tela.analise, tela.dimensionamento
    analise.adicionar_vao()
    preencher_vao(analise, 0, "20", "6")
    preencher_vao(analise, 1, "20", "4")
    analise.calcular()
    analise.escolha_momento.value = "Vão 1 (positivo)"
    analise.enviar_esforcos()
    assert dim.analise_flecha is not None and dim.analise_flecha[1] == 0

    preencher(dim, {**SECAO, "mk": dim.mk.value})
    dim.campos_flecha["variavel"].value = "30"
    dim.campos_flecha["porta_estribo"].value = "1,6"
    dim.calcular()
    assert dim.resultado.erro is None
    d, res = dim.ultimo
    esperado = flecha_viga.verificar(analise.resultado, 0, flecha_viga.DadosFlechaViga(
        fck=25, base=20, altura=50, d=res.d, as_tracao=res.distribuicao.n_barras * armadura.area_barra(16),
        as_comp=1.6, d_linha=res.d_linha, psi2=0.3, fracao_variavel=0.3, idade_carga=1, limite_flecha=250,
    ))
    assert any(l.rotulo == "Flecha do vão 1" for l in dim.resultado.linhas)
    assert linha(dim, "Flecha imediata ai").valor == pytest.approx(esperado.imediata)
    assert linha(dim, "Flecha total at").valor == pytest.approx(esperado.total)

    # Mk editado à mão: sem vão, sem flecha
    dim.mk.value = "50"
    dim._mk_alterado()
    dim.calcular()
    assert linha(dim, "Verificação").valor.startswith("dimensione o momento positivo")


def test_viga_momento_de_apoio_nao_verifica_flecha():
    tela = TelaViga()
    analise = tela.analise
    analise.adicionar_vao()
    preencher_vao(analise, 0, "20", "6")
    preencher_vao(analise, 1, "20", "4")
    analise.calcular()
    analise.enviar_esforcos()  # o maior momento é o do apoio 2
    assert tela.dimensionamento.analise_flecha is None


def test_viga_estribos_iguais_ao_back_end():
    dim = TelaViga().dimensionamento
    preencher(dim, SECAO)
    dim.calcular()
    assert linha(dim, "Estribos").valor == "informe Vk para dimensionar"

    dim.vk.value = "120"
    dim.campos["ramos"].value = "2"
    dim.calcular()
    assert dim.resultado.erro is None
    d = viga.dimensionar(viga.DadosSecaoViga(mk=80, fck=25, altura=50, base=20, c=2.5,
                                             fit=0.5, ca=50, bitola=16)).d
    esperado = cisalhamento.dimensionar(120, 25, 20, d, 50, 0.5, 2, 2.5)
    assert linha(dim, "VSd").valor == pytest.approx(168)
    assert linha(dim, "Asw/s calculada").valor == pytest.approx(esperado.asw)
    assert linha(dim, "Estribos").valor == f"2 ramos φ 5,0 mm c/ {esperado.espacamento:.0f} cm"
    assert not linha(dim, "VRd2 - bielas").alerta


def test_viga_estribos_modelo_ii_e_reducao():
    dim = TelaViga().dimensionamento
    preencher(dim, SECAO)
    dim.vk.value = "120"
    assert dim.theta.disabled and all(c.disabled for c in dim.reducao.values())

    dim.modelo.value = "2"
    dim._modelo_alterado()
    assert not dim.theta.disabled
    dim.theta.value = "30"
    dim.calcular()
    d = viga.dimensionar(viga.DadosSecaoViga(mk=80, fck=25, altura=50, base=20, c=2.5,
                                             fit=0.5, ca=50, bitola=16)).d
    esperado = cisalhamento.dimensionar(120, 25, 20, d, 50, 0.5, 2, 2.5, modelo=2, theta=30)
    assert dim.resultado.erro is None
    assert any(l.rotulo == "Força cortante (Modelo II, θ = 30,0°)" for l in dim.resultado.linhas)
    assert linha(dim, "Vc1").valor == pytest.approx(esperado.vc)
    assert linha(dim, "Asw/s calculada").valor == pytest.approx(esperado.asw)

    dim.chave_reducao.value = True
    dim._reducao_alterada()
    dim.reducao["largura"].value = "20"
    dim.reducao["q"].value = "30"
    dim.calcular()
    reduzido = cisalhamento.dimensionar(120, 25, 20, d, 50, 0.5, 2, 2.5, modelo=2, theta=30,
                                        reducao=cisalhamento.reducao_apoio(30, 20, d))
    assert linha(dim, "VSd").valor == pytest.approx(168)
    assert linha(dim, "VSd reduzido (armadura)").valor == pytest.approx(reduzido.vsd_armadura)
    assert linha(dim, "Asw/s calculada").valor == pytest.approx(reduzido.asw)

    dim.theta.value = "25"
    dim.calcular()
    assert "θ" in dim.resultado.erro
    dim.reducao["q"].value = ""
    dim.calcular()
    assert dim.resultado.erro == "Corrija os campos marcados." and dim.reducao["q"].error


def test_viga_bielas_esmagadas_e_vk_invalido():
    dim = TelaViga().dimensionamento
    preencher(dim, SECAO)
    dim.vk.value = "500"
    dim.calcular()
    assert linha(dim, "VRd2 - bielas").alerta
    assert linha(dim, "Estribos").valor == "aumente a seção ou o fck"

    dim.vk.value = "abc"
    dim.calcular()
    assert dim.resultado.erro == "Corrija os campos marcados." and dim.vk.error

    dim.vk.value = "100"
    dim.campos["ramos"].value = "1"
    dim.calcular()
    assert "ramos" in dim.resultado.erro


def test_viga_d_com_varias_camadas_na_tela():
    dim = TelaViga().dimensionamento
    preencher(dim, {**SECAO, "mk": "120", "base": "14", "c": "2"})
    dim.calcular()
    _, res = dim.ultimo
    assert res.distribuicao.n_camadas > 1
    assert linha(dim, "Altura útil d").valor == pytest.approx(res.d)
    assert "camadas" in linha(dim, "d com uma camada").valor


def test_viga_secao_estreita_demais():
    dim = TelaViga().dimensionamento
    preencher(dim, {**SECAO, "mk": "5", "base": "6"})
    dim.calcular()
    assert "largura" in dim.resultado.erro
    assert dim.botao_autocad.disabled and dim.ultimo is None


def test_diagrama_sem_resultado_fica_vazio():
    assert TelaViga().analise.diagrama.canvas.shapes == []
    assert TelaViga().analise.diagrama_v.canvas.shapes == []


def test_esquema_com_balancos_ocupa_a_largura():
    formas = desenho_viga.esquema(2, True, True, 400, 130)
    viga_linha = formas[0]
    assert (viga_linha.x1, viga_linha.x2) == (desenho_viga.MARGEM, 400 - desenho_viga.MARGEM)


# laje

LAJE = dict(horizontal="4,86", vertical="4,86", espessura="10", c="2", ca="50", fck="25",
            revestimento="2", acidental="2,4", bitola="8", bitola_sec="5")


def textos_planta(tela):
    return [s.value for s in tela.planta.canvas.shapes if isinstance(s, cv.Text)]


def test_laje_bastos_l5_na_tela():
    # Bastos, Lajes de Concreto (2005), exemplo 3.18, laje L5: tipo 6, p = 6,90 kN/m²
    tela = TelaLaje()
    preencher(tela, LAJE)
    for dropdown in tela.vinculos.values():
        dropdown.value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "Laje armada em").valor.startswith("Duas direções, tipo 6")
    assert linha(tela, "Reação na borda esquerda").valor == pytest.approx(8.38, abs=0.01)
    assert "tipo 6" in textos_planta(tela)
    assert "8,38" in textos_planta(tela)


def test_laje_flecha_bastos_l5_na_tela():
    # Bastos (2005), tabela 19, L5: g = 5,4, q = 1,5, ψ2 = 0,3 → p = 5,85 kN/m², at = 0,47 cm
    tela = TelaLaje()
    preencher(tela, {**LAJE, "revestimento": "2,9", "acidental": "1,5"})
    for dropdown in tela.vinculos.values():
        dropdown.value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert linha(tela, "Flecha: estádio").valor.startswith("I ")
    assert linha(tela, "Flecha: carga quase permanente").valor == pytest.approx(5.85)
    total = linha(tela, "Flecha total at")
    assert total.valor == pytest.approx(0.47, rel=0.03) and not total.alerta
    assert linha(tela, "Flecha máxima").valor == pytest.approx(486 / 250)

    tela.agregado.value = "basalto"  # αE = 1,2: concreto mais rígido, flecha menor
    tela.calcular()
    assert linha(tela, "Flecha total at").valor == pytest.approx(total.valor / 1.2)


def test_laje_flecha_acima_do_limite_na_tela():
    tela = TelaLaje()
    preencher(tela, {**LAJE, "horizontal": "4", "vertical": "12", "espessura": "8", "acidental": "2"})
    tela.calcular()
    assert linha(tela, "Flecha total at").alerta
    assert any("aumente a espessura" in str(l.valor) for l in tela.resultado.linhas)


def test_laje_uma_direcao_com_vao_horizontal_maior():
    # vão horizontal maior: lx é o vertical, e as bordas x do cálculo viram inferior/superior
    tela = TelaLaje()
    preencher(tela, {**LAJE, "horizontal": "6", "vertical": "2"})
    tela.vinculos["inferior"].value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "Laje armada em").valor.startswith("Uma direção")
    p = linha(tela, "Carga total p").valor
    assert linha(tela, "Reação na borda inferior").valor == pytest.approx(5 / 8 * p * 2)
    assert linha(tela, "Reação na borda superior").valor == pytest.approx(3 / 8 * p * 2)
    assert linha(tela, "Reação na borda esquerda").valor == 0
    assert linha(tela, "Negativo, bordas inferior/superior: Mk").valor == pytest.approx(-p * 4 / 8)
    assert linha(tela, "Armadura de distribuição")


def test_laje_borda_livre_em_duas_direcoes():
    # exemplo 3.17.2 de Bastos na tela: borda livre de 3,0 m à direita, vão de 4,5 m
    tela = TelaLaje()
    preencher(tela, {**LAJE, "horizontal": "4,5", "vertical": "3"})
    tela.vinculos["direita"].value = laje.Vinculo.LIVRE.value
    tela.vinculos["esquerda"].value = laje.Vinculo.ENGASTADA.value
    tela.vinculos["inferior"].value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert tela.resultado.erro is None
    assert tela.res.tipo == "A-25" and tela.res.borda_livre.lambda_ == pytest.approx(1.5)
    assert linha(tela, "Laje armada em").valor.startswith("Duas direções, borda livre, caso A-25")
    assert linha(tela, "Borda livre").valor.startswith("direita")
    assert linha(tela, "Reação na borda direita").valor == 0
    assert "caso A-25" in textos_planta(tela)
    assert any("Flecha não verificada" in l.valor for l in tela.resultado.linhas if l.rotulo == "Atenção")


def test_laje_l1_balanco_com_carga_na_ponta():
    # Bastos (2005), Figura 54: balanço de 1,63 m engastado embaixo, 2 kN/m na ponta
    tela = TelaLaje()
    preencher(tela, {**LAJE, "horizontal": "6", "vertical": "1,63", "c": "1,6", "revestimento": "1,66",
                     "acidental": "2", "carga_borda_livre": "2"})
    tela.vinculos["inferior"].value = laje.Vinculo.ENGASTADA.value
    tela.vinculos["superior"].value = laje.Vinculo.LIVRE.value
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "Reação na borda inferior").valor == pytest.approx(12.04, abs=0.01)
    assert linha(tela, "Negativo, bordas inferior/superior: Mk").valor == pytest.approx(-11.44, abs=0.01)


def test_laje_l4_com_regiao_de_parede():
    # Bastos (2005), Figuras 55 a 57: L4 com 1,90 m de parede paralela ao vão de 2,86 m
    tela = TelaLaje()
    preencher(tela, {**LAJE, "horizontal": "2,86", "vertical": "7,86", "espessura": "9", "revestimento": "1,16",
                     "acidental": "2", "parede_comprimento": "1,9"})
    tela.vinculos["direita"].value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "Reação na borda esquerda").valor == pytest.approx(5.80, abs=0.01)
    assert linha(tela, "Com parede: carga da parede").valor == pytest.approx(1.65, abs=0.005)
    assert linha(tela, "Com parede: largura (2/3·lx)").valor == pytest.approx(1.91, abs=0.005)
    assert linha(tela, "Com parede: reação na borda direita").valor == pytest.approx(5 / 8 * 7.06 * 2.86, abs=0.02)
    assert linha(tela, "Com parede, flecha total at")
    assert {"parede", "5,80", "7,57"} <= set(textos_planta(tela))  # reações das duas regiões
    assert "Região com parede" in tela.resultado.texto_memoria()

    tela.direcao_parede.value = "maior"
    tela.calcular()
    assert "perpendicular" in tela.resultado.erro


def test_laje_parede_em_duas_direcoes_na_tela():
    tela = TelaLaje()
    preencher(tela, {**LAJE, "parede_comprimento": "8,7"})
    tela.calcular()
    # Bastos (2005), item 3.18.3 d: L5 (4,86 × 4,86) com 8,70 m de parede: 1,74 kN/m²
    assert linha(tela, "Carga da parede (em toda a área)").valor == pytest.approx(1.74, abs=0.005)
    assert "parede" not in textos_planta(tela)


def test_laje_armacao_e_autocad():
    tela = TelaLaje()
    preencher(tela, LAJE)
    assert tela.botao_autocad.disabled and not tela.cartao_armacao.visible
    for dropdown in tela.vinculos.values():
        dropdown.value = laje.Vinculo.ENGASTADA.value
    tela.calcular()
    assert not tela.botao_autocad.disabled and tela.cartao_armacao.visible
    assert len(tela.posicoes) == 6
    assert linha(tela, "N3: Negativa, borda esquerda").valor.startswith(tela.posicoes[2].rotulo.split(" - ")[1][:4])
    assert linha(tela, "Aço total").valor > 0
    rotulos = [s.value for s in tela.armacao.canvas.shapes if isinstance(s, cv.Text)]
    assert rotulos == [p.rotulo for p in tela.posicoes]
    assert "Quadro de barras" in tela.resultado.texto_memoria()
    tela._entrada_alterada()
    assert tela.botao_autocad.disabled and not tela.armacao.canvas.shapes


def test_laje_duas_bordas_livres_mostra_erro():
    tela = TelaLaje()
    preencher(tela, LAJE)
    tela.vinculos["direita"].value = laje.Vinculo.LIVRE.value
    tela.vinculos["superior"].value = laje.Vinculo.LIVRE.value
    tela.calcular()
    assert "mais de uma borda livre" in tela.resultado.erro


def test_laje_trocar_vinculo_limpa_o_resultado():
    tela = TelaLaje()
    preencher(tela, LAJE)
    tela.calcular()
    assert tela.resultado.linhas
    tela.vinculos["esquerda"].value = laje.Vinculo.ENGASTADA.value
    tela._entrada_alterada()
    assert not tela.resultado.linhas and tela.res is None


def test_planta_da_laje_desenha_engaste_com_hachuras():
    bordas = dict.fromkeys(desenho_laje.BORDAS, laje.Vinculo.APOIADA)
    so_apoios = desenho_laje.planta(4, 3, bordas, 400, 230)
    com_engaste = desenho_laje.planta(4, 3, {**bordas, "esquerda": laje.Vinculo.ENGASTADA}, 400, 230)
    assert len(com_engaste) > len(so_apoios) + 5


def test_planta_acompanha_os_vaos_digitados():
    tela = TelaLaje()
    assert not any(t.endswith(" m") for t in textos_planta(tela))  # sem vãos, sem cotas
    tela.campos["horizontal"].value = "3"
    tela.campos["horizontal"].on_change(None)
    tela.campos["vertical"].value = "4,5"
    tela.campos["vertical"].on_change(None)
    assert {"3,00 m", "4,50 m"} <= set(textos_planta(tela))


# memória de cálculo das telas

def test_memoria_da_secao_da_viga():
    tela = TelaViga()
    analise, dim = tela.analise, tela.dimensionamento
    assert dim.resultado.botao_memoria.disabled
    preencher_vao(analise, 0, "20", "6")
    analise.calcular()
    analise.escolha_momento.value = "Vão 1 (positivo)"
    analise.enviar_esforcos()
    preencher(dim, {**SECAO, "mk": dim.mk.value})
    dim.calcular()
    assert not dim.resultado.botao_memoria.disabled
    texto = dim.resultado.texto_memoria()
    assert texto.startswith("PYSTRUCT - MEMÓRIA DE CÁLCULO\nVIGA - DIMENSIONAMENTO DA SEÇÃO")
    assert "da análise: Vão 1" in texto            # origem do Mk
    assert "Bitola das barras ....." in texto and " 16 mm" in texto
    assert "Modelo de cálculo" in texto and "Modelo I (45°)" in texto
    assert "θ - inclinação" not in texto            # desabilitado no Modelo I
    assert "Flecha do vão 1:" in texto and "Flecha total at" in texto
    assert "Vigas de concreto armado" in texto

    # erro no cálculo desabilita o botão
    dim.campos["altura"].value = "abc"
    dim.calcular()
    assert dim.resultado.botao_memoria.disabled
    with pytest.raises(ValueError):
        dim.resultado.texto_memoria()


@pytest.mark.parametrize("classe, valores, titulo", [
    (TelaRampa, RAMPA, "RAMPA"),
    (TelaEscada, dict(h="3", espelho="17", piso="28", espessura="12", c="2,5", fck="25", rev="1",
                      bitola="10", bitola_sec="5"), "ESCADA"),
])
def test_memoria_rampa_e_escada(classe, valores, titulo):
    tela = classe()
    preencher(tela, valores)
    tela.calcular()
    texto = tela.resultado.texto_memoria()
    assert texto.splitlines()[1] == titulo
    assert "Geometria:" in texto and "Espessura da laje" in texto
    for l in tela.resultado.linhas:
        assert l.rotulo in texto
    assert tela.resultado.memoria.arquivo == f"memoria_{titulo.lower()}.txt"


def test_memoria_laje_com_alerta():
    tela = TelaLaje()
    preencher(tela, dict(horizontal="4", vertical="5", espessura="8", c="2", ca="50", fck="25",
                         revestimento="1", acidental="2", bitola="8", bitola_sec="5", limite_flecha="500"))
    tela.calcular()
    assert tela.resultado.erro is None
    texto = tela.resultado.texto_memoria()
    assert "LAJE MACIÇA" in texto and "Vínculos das bordas:" in texto
    if any(l.alerta for l in tela.resultado.linhas):
        assert "(!)" in texto


def test_memoria_dimensionamento_formato():
    from pystruct.export import memoria
    texto = memoria.memoria_dimensionamento(
        "Teste", [("Grupo", ""), ("a", "1 cm")], [("Res", "", False), ("b", "2", True)], ["Ref"])
    assert texto.splitlines()[:3] == ["PYSTRUCT - MEMÓRIA DE CÁLCULO", "TESTE", "=" * memoria.LARGURA]
    assert "Grupo:" in texto and "  b " in texto and texto.count("(!)") == 2 and "- Ref" in texto


# pavimento

def test_pavimento_exemplo_de_bastos():
    tela = TelaPavimento()
    tela.carregar_exemplo()
    assert len(tela.lajes) == 10 and not tela.botao_remover.disabled
    tela.calcular()
    assert tela.resultado.erro is None
    assert linha(tela, "L2/L3: X compatibilizado").valor == pytest.approx(-15.55, abs=0.01)
    assert linha(tela, "L1/L2: X da laje engastada (vizinha não engastada)").valor == pytest.approx(-11.44, abs=0.01)
    assert linha(tela, "L4/L5 (com parede): X compatibilizado").valor < linha(tela, "L4/L5: X compatibilizado").valor
    assert linha(tela, "L5: positivo horizontal: Mk").valor == pytest.approx(4.84, rel=0.01)
    assert linha(tela, "L2: positivo vertical: Mk").valor == pytest.approx(7.24, abs=0.01)
    assert linha(tela, "L4: positivo com parede: Mk")
    assert linha(tela, "L3/L6: x/d").alerta  # L6 com h = 8 cm: a menor altura útil não basta
    textos = textos_planta(tela)
    assert {"L1", "L10", "15,55", "11,44", "4,85 / 4,13"} <= set(textos)
    assert not any("0,00" in t for t in textos)  # positivos nulos (balanço) não aparecem
    assert "Negativos nas bordas comuns" in tela.resultado.texto_memoria()


def test_pavimento_trocar_dado_limpa_e_remover_laje():
    tela = TelaPavimento()
    tela.carregar_exemplo()
    tela.calcular()
    tela.remover_laje()
    assert tela.res is None and not tela.resultado.linhas and len(tela.lajes) == 9


def test_pavimento_campo_vazio_e_erro_da_laje():
    tela = TelaPavimento()
    tela.calcular()
    assert tela.resultado.erro == "Corrija os campos marcados."
    tela.carregar_exemplo()
    tela.lajes[0].vinculos["inferior"].value = laje.Vinculo.LIVRE.value  # balanço sem apoio
    tela.calcular()
    assert tela.resultado.erro.startswith("L1: ")
