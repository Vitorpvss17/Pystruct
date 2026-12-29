"""Projetos salvos: ida e volta das telas, cliente da API (servidor simulado) e janelas."""
import asyncio
import json
import time

import flet as ft
import pytest

from pystruct.app.abas import Abas
from pystruct.app import projetos as modulo_projetos
from pystruct.app.painel import data_curta, texto_uso
from pystruct.app.projetos import CHAVE_RASCUNHO, PainelProjetos, preencher_nova
from pystruct.app.tela_laje import TelaLaje
from pystruct.app.tela_laje_inclinada import TelaEscada, TelaRampa
from pystruct.app.tela_pavimento import TelaPavimento
from pystruct.app.tela_referencias import TelaReferencias
from pystruct.app.tela_viga import TelaViga
from pystruct.conta import config, http
from pystruct.conta.autenticacao import CHAVE_SESSAO, Autenticacao, Sessao
from pystruct.conta.projetos import FORMATO, ErroProjeto, LimiteAtingido, Plano, Projetos, SemLogin
from test_app import ESCADA, LAJE, RAMPA, SECAO, preencher, preencher_vao
from test_conta import Aparelho, Servidor, guardada


def pelo_banco(entradas):
    return json.loads(json.dumps(entradas))


def rampa_calculada():
    tela = TelaRampa()
    preencher(tela, RAMPA)
    tela.calcular()
    return tela


# ida e volta das telas


def escada():
    tela = TelaEscada()
    preencher(tela, ESCADA)
    tela.acesso.value = False
    return tela


def laje():
    tela = TelaLaje()
    preencher(tela, LAJE)
    tela.vinculos["esquerda"].value = "engastada"
    tela.agregado.value = "basalto"
    return tela


def pavimento():
    tela = TelaPavimento()
    tela.carregar_exemplo()
    return tela


@pytest.mark.parametrize("montar", [rampa_calculada, escada, laje, pavimento])
def test_projeto_reaberto_da_os_mesmos_resultados(montar):
    tela = montar()
    tela.calcular()
    assert tela.resultado.linhas
    nova = preencher_nova(tela, pelo_banco(tela.exportar()))
    assert nova.exportar() == tela.exportar()
    assert nova.resultado.linhas == tela.resultado.linhas


def viga():
    tela = TelaViga()
    a = tela.analise
    a.adicionar_vao()
    preencher_vao(a, 0, "20", "5")
    preencher_vao(a, 1, "15", "4")
    a.bal_dir.chave.value = True
    a.bal_dir._alternar()
    a.bal_dir.campos["q"].value, a.bal_dir.campos["L"].value = "10", "1"
    a.calcular()
    a.escolha_momento.value = "Vão 1 (positivo)"
    a.enviar_esforcos()
    preencher(tela.dimensionamento, {k: v for k, v in SECAO.items() if k != "mk"})
    tela.dimensionamento.modelo.value = "2"
    tela.dimensionamento._modelo_alterado()
    tela.dimensionamento.calcular()
    assert tela.dimensionamento.resultado.erro is None
    return tela


def test_viga_reaberta_mantem_a_ligacao_com_a_analise():
    tela = viga()
    nova = preencher_nova(tela, pelo_banco(tela.exportar()))
    assert nova.exportar() == tela.exportar()
    assert nova.dimensionamento.resultado.linhas == tela.dimensionamento.resultado.linhas
    assert any(l.rotulo == "Flecha do vão 1" for l in nova.dimensionamento.resultado.linhas)
    assert nova.dimensionamento.vk.helper == tela.dimensionamento.vk.helper
    assert not nova.dimensionamento.theta.disabled and not nova.analise.bal_dir.campos["q"].disabled


def test_viga_com_analise_mudada_depois_do_envio_nao_verifica_a_flecha_com_outra_carga():
    tela = viga()
    tela.analise.vaos[0]["q"].value = "40"
    nova = preencher_nova(tela, pelo_banco(tela.exportar()))
    assert nova.dimensionamento.analise_flecha is None and nova.dimensionamento.mk.helper is None
    assert nova.dimensionamento.mk.value == tela.dimensionamento.mk.value


def test_formulario_incompleto_volta_sem_erros():
    tela = TelaRampa()
    tela.campos["v"].value = "0,3"
    nova = preencher_nova(tela, tela.exportar())
    assert nova.campos["v"].value == "0,3" and nova.resultado.erro is None and nova.campos["h"].error is None


@pytest.mark.parametrize("entradas", [
    {}, {"campos": None}, {"campos": {"fck": 25}}, {"campos": {"com_acesso": "sim"}}, {"campos": []}])
def test_entradas_invalidas_sao_recusadas(entradas):
    if entradas == {"campos": []}:
        assert preencher_nova(TelaEscada(), entradas)  # nada para preencher: fica o padrão
        return
    with pytest.raises(ErroProjeto):
        preencher_nova(TelaEscada(), entradas)


def test_opcao_desconhecida_e_recusada():
    entradas = TelaLaje().exportar()
    entradas["campos"]["agregado"] = "isopor"
    with pytest.raises(ErroProjeto):
        preencher_nova(TelaLaje(), entradas)


# cliente


class Banco:
    """Imita as respostas da API REST."""

    def __init__(self, limite=5):
        self.linhas, self.pedidos, self.limite, self.erro = [], [], limite, None

    async def __call__(self, metodo, url, corpo, cabecalhos):
        rota = url.split("/rest/v1/")[1]
        self.pedidos.append((metodo, rota, corpo, cabecalhos))
        if self.erro is http.SemConexao:
            raise http.SemConexao("fora do ar")
        if self.erro:
            return self.erro
        if rota == "rpc/meu_plano":
            return 200, {"plano": "gratis", "limite": self.limite}
        if rota == "rpc/excluir_minha_conta":
            self.linhas = []
            return 204, None
        if metodo == "POST":
            if len(self.linhas) >= self.limite:
                return 400, {"code": "P0001", "message": "limite_de_projetos"}
            nova = {**corpo, "id": f"p{len(self.pedidos)}", "atualizado_em": "2026-12-29T15:00:00.12345+00:00"}
            self.linhas.append(nova)
            return 201, [nova]
        alvo = [l for l in self.linhas if f"id=eq.{l['id']}" in rota] if "id=eq." in rota else self.linhas
        if metodo == "PATCH":
            for l in alvo:
                l.update(corpo)
        if metodo == "DELETE":
            self.linhas = [l for l in self.linhas if l not in alvo]
        return 200, pelo_banco(alvo)


def logado(aparelho=None):
    auth = Autenticacao(config.Config("https://x.supabase.co", "publica"),
                        aparelho if aparelho is not None else Aparelho(), Servidor())
    auth.sessao = Sessao("tok", "ren", time.time() + 3600, "u1", "ana@exemplo.com")
    return auth


def test_cliente_cria_abre_altera_e_exclui():
    async def roteiro():
        banco = Banco()
        projetos = Projetos(logado(), banco)
        p = await projetos.criar("Casa", "rampa", {"campos": {}})
        _, _, corpo, cabecalhos = banco.pedidos[0]
        assert corpo == {"nome": "Casa", "tela": "rampa", "formato": FORMATO, "entradas": {"campos": {}}}
        assert cabecalhos["Authorization"] == "Bearer tok" and cabecalhos["apikey"] == "publica"
        assert (await projetos.abrir(p.id)).entradas == {"campos": {}}
        assert (await projetos.atualizar(p.id, "Casa 2", {})).nome == "Casa 2"
        await projetos.excluir(p.id)
        assert await projetos.listar() == []
        with pytest.raises(ErroProjeto, match="não existe mais"):
            await projetos.atualizar(p.id, "Casa 3", {})
    asyncio.run(roteiro())


@pytest.mark.parametrize("erro, tipo, mensagem", [
    ((401, {}), SemLogin, "Entre"), (http.SemConexao, ErroProjeto, "Sem conexão"),
    ((503, None), ErroProjeto, "Tente de novo"), ((400, {"message": "limite_de_projetos"}), LimiteAtingido, "limite")])
def test_erros_do_servidor_viram_mensagens(erro, tipo, mensagem):
    banco = Banco()
    banco.erro = erro
    with pytest.raises(tipo, match=mensagem):
        asyncio.run(Projetos(logado(), banco).criar("Casa", "rampa", {}))


def test_projeto_de_versao_mais_nova_nao_abre():
    banco = Banco()
    banco.linhas = [dict(id="p", nome="N", tela="rampa", atualizado_em="", formato=FORMATO + 1, entradas={})]
    with pytest.raises(ErroProjeto, match="versão mais nova"):
        asyncio.run(Projetos(logado(), banco).abrir("p"))


def test_sem_login_nao_chama_o_servidor():
    auth, banco = logado(), Banco()
    auth.sessao = None
    with pytest.raises(SemLogin):
        asyncio.run(Projetos(auth, banco).listar())
    assert banco.pedidos == []


def test_sessao_vencida_usa_a_que_outra_aba_ja_renovou():
    auth = logado(guardada(time.time() + 3000))
    auth.sessao = Sessao("vencido", "usado", time.time() - 1, "u1", "ana@exemplo.com")
    assert asyncio.run(auth.sessao_valida()).token == "velho"
    assert auth._post.pedidos == []  # não gastou outra renovação

    auth = logado(guardada(0))
    auth.sessao = Sessao("vencido", "ren0", time.time() - 1, "u1", "ana@exemplo.com")
    assert asyncio.run(auth.sessao_valida()).token == "tok"
    assert CHAVE_SESSAO in auth.armazenamento


# janelas


class Pagina:
    def __init__(self):
        self.janelas, self.desenhos, self.abas = [], [], None

    def show_dialog(self, janela):
        janela.update = lambda: None  # fora de uma página de verdade
        self.janelas.append(janela)

    def update(self):
        self.desenhos.append(self.abas.conteudo.content)


def painel(banco=None, aparelho=None):
    abas = Abas([TelaRampa, TelaLaje, TelaReferencias])
    aparelho = Aparelho() if aparelho is None else aparelho
    auth = logado(aparelho)

    async def sair():
        await auth.sair()
        p.esquecer()

    p = PainelProjetos(Pagina(), abas, Projetos(auth, banco or Banco()), aparelho, None, sair)
    p.page.abas = abas
    return p


def ultima(p):
    return p.page.janelas[-1]


def clicar(janela, texto):
    botao = next(b for b in janela.actions if b.content == texto)
    resposta = botao.on_click(None)
    return asyncio.run(resposta) if asyncio.iscoroutine(resposta) else resposta


def salvar_como(p, nome, botao="Salvar"):
    asyncio.run(p.salvar())
    janela = ultima(p)
    campo = janela.content.content.controls[0]
    campo.value = nome
    clicar(janela, botao)
    return campo


def test_salvar_alterar_e_salvar_como_novo():
    banco = Banco()
    p = painel(banco)
    preencher(p.abas.atual, RAMPA)
    assert p.alterada("rampa")
    assert salvar_como(p, "  ").error and banco.linhas == []
    salvar_como(p, " Casa ")
    assert [l["nome"] for l in banco.linhas] == ["Casa"] and not p.alterada("rampa")
    p.abas.atual.campos["fck"].value = "30"
    salvar_como(p, "Casa", "Salvar alterações")
    assert len(banco.linhas) == 1 and banco.linhas[0]["entradas"]["campos"]["fck"] == "30"
    salvar_como(p, "Casa B", "Salvar como novo")
    assert len(banco.linhas) == 2 and p.abertos["rampa"].nome == "Casa B"


def test_limite_aparece_na_janela_e_deixa_tentar_de_novo():
    p = painel(Banco(limite=0))
    assert "limite" in salvar_como(p, "Casa").error
    assert not ultima(p).actions[-1].disabled


def test_abrir_pede_confirmacao_se_houver_dados_nao_salvos():
    banco = Banco()
    p = painel(banco)
    preencher(p.abas.atual, RAMPA)
    salvar_como(p, "Casa")
    projeto = p.abertos["rampa"]
    p.abas.atual.campos["fck"].value = "40"
    p.abas.mostrar(1)
    asyncio.run(p._abrir(projeto))
    assert p.abas.telas[0].campos["fck"].value == "40"
    clicar(ultima(p), "Descartar e abrir")
    assert p.abas.indice == 0 and p.abas.atual.campos["fck"].value == "25"
    assert p.abas.conteudo.content is p.abas.atual.raiz


def com_painel(*nomes):
    p = painel(Banco())
    for i, nome in enumerate(nomes):
        salvar_como(p, nome, "Salvar como novo" if i else "Salvar")
    asyncio.run(p.abrir_painel())
    return p, p.projetos._pedir


def nomes_na_lista(p):
    return [c.title for c in p.painel.lista.controls if isinstance(c, ft.ListTile)]


def test_painel_mostra_o_uso_busca_sem_acento_e_volta():
    p, _ = com_painel("Edifício", "Casa")
    assert p.painel.uso.value == "2 de 5 projetos" and p.painel.barra.value == pytest.approx(0.4)
    p.painel.busca.value = "edificio"
    p.painel.filtrar()
    assert nomes_na_lista(p) == ["Edifício"]
    p.painel.busca.value = "rampa"  # também pela estrutura
    p.painel.filtrar()
    assert len(nomes_na_lista(p)) == 2
    p.fechar_painel()
    assert p.abas.pagina is None and p.page.desenhos[-1] is p.abas.atual.raiz


def test_salvar_com_o_painel_aberto_nao_salva_a_aba_escondida():
    p, _ = com_painel("Casa")
    asyncio.run(p.salvar())
    assert isinstance(ultima(p), ft.SnackBar)


def test_renomear_pelo_painel():
    p, banco = com_painel("Casa")
    p.painel.lista.controls[0].trailing.controls[0].on_click(None)
    campo = ultima(p).content.content.controls[0]
    campo.value = " "
    clicar(ultima(p), "Renomear")
    assert campo.error and banco.linhas[0]["nome"] == "Casa"
    campo.value = "Casa nova"
    clicar(ultima(p), "Renomear")
    assert nomes_na_lista(p) == ["Casa nova"] and p.abertos["rampa"].nome == "Casa nova"
    assert banco.linhas[0]["entradas"]  # só o nome muda


def test_excluir_projeto_pelo_painel():
    p, banco = com_painel("Casa")
    p.painel.lista.controls[0].trailing.controls[1].on_click(None)
    clicar(ultima(p), "Excluir")
    assert banco.linhas == [] and p.abertos == {} and nomes_na_lista(p) == []


def test_exportar_dados(monkeypatch):
    p, _ = com_painel("Edifício")
    salvos = {}

    async def salvar(nome, texto):
        salvos[nome] = json.loads(texto)

    monkeypatch.setattr(modulo_projetos, "salvar_texto", salvar)
    asyncio.run(p.exportar_dados())
    dados = salvos["pystruct_meus_dados.json"]
    assert dados["conta"] == {"nome": "", "email": "ana@exemplo.com", "plano": "gratis"}
    assert dados["projetos"][0]["nome"] == "Edifício" and "campos" in dados["projetos"][0]["entradas"]


def test_excluir_conta_exige_a_palavra_e_sai():
    p, banco = com_painel("Casa")
    p.pedir_exclusao_da_conta()
    janela = ultima(p)
    clicar(janela, "Excluir conta")
    assert janela.content.content.controls[1].error and len(banco.linhas) == 1
    janela.content.content.controls[1].value = "excluir"
    clicar(janela, "Excluir conta")
    assert banco.linhas == [] and p.projetos.autenticacao.sessao is None
    assert p.abas.pagina is None and p.abertos == {}
    assert p.page.desenhos[-1] is p.abas.atual.raiz  # a conta excluída some da tela


def test_falha_ao_excluir_a_conta_nao_sai():
    p, banco = com_painel("Casa")
    p.pedir_exclusao_da_conta()
    janela = ultima(p)
    janela.content.content.controls[1].value = "EXCLUIR"
    banco.erro = http.SemConexao
    clicar(janela, "Excluir conta")
    assert "Sem conexão" in janela.content.content.controls[1].error
    assert p.projetos.autenticacao.sessao and p.abas.pagina is not None and not janela.actions[-1].disabled


def test_depois_de_sair_o_projeto_na_tela_conta_como_nao_salvo():
    p = painel()
    preencher(p.abas.atual, RAMPA)
    salvar_como(p, "Casa")
    p.esquecer()
    assert p.abertos == {} and p.alterada("rampa") and not p.alterada("laje")


def test_sem_login_oferece_entrar():
    p = painel()
    p.projetos.autenticacao.sessao = None
    asyncio.run(p.salvar())
    assert ultima(p).title == "Entre para salvar projetos"


def test_referencias_nao_viram_projeto():
    p = painel()
    p.abas.mostrar(2)
    asyncio.run(p.salvar())
    assert isinstance(ultima(p), ft.SnackBar)


def test_o_que_foi_digitado_volta_depois_do_login():
    aparelho = Aparelho()
    antes = painel(aparelho=aparelho)
    antes.abas.mostrar(1)
    preencher(antes.abas.atual, LAJE)
    antes.abas.atual.calcular()
    asyncio.run(antes.guardar_rascunho())

    depois = painel(aparelho=aparelho)
    asyncio.run(depois.recuperar_rascunho())
    assert depois.abas.indice == 1 and depois.abas.atual.resultado.linhas
    assert depois.abas.atual.exportar() == antes.abas.atual.exportar()
    assert depois.alterada("laje") and not depois.alterada("rampa")
    assert CHAVE_RASCUNHO not in aparelho


def test_rascunho_estragado_nao_impede_o_app_de_abrir():
    p = painel(aparelho=Aparelho({CHAVE_RASCUNHO: "[quebrado"}))
    asyncio.run(p.recuperar_rascunho())
    assert isinstance(ultima(p), ft.SnackBar)


def test_textos():
    assert texto_uso(1, Plano("pago", None)) == "1 projeto, sem limite"
    assert data_curta("2026-12-29T15:00:00.12345+00:00").startswith("29/12/2026")
    assert data_curta("") == ""
