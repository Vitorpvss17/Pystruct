"""Botões e janelas dos projetos salvos na conta."""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable

import flet as ft

from ..conta.autenticacao import Armazenamento, ErroLogin
from ..conta.projetos import NOME_MAXIMO, ErroProjeto, Projeto, Projetos, SemLogin
from .abas import Abas
from .componentes import salvar_texto
from .painel import PaginaConta

CHAVE_RASCUNHO = "pystruct.rascunho"
PALAVRA_EXCLUIR = "EXCLUIR"


def preencher_nova(antiga, entradas: dict):
    """Uma tela nova, da mesma estrutura, com as entradas salvas. A antiga não muda se elas forem inválidas."""
    nova = type(antiga)()
    try:
        nova.importar(entradas)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as erro:
        raise ErroProjeto("Não foi possível ler os dados deste projeto.") from erro
    return nova


def digitado(tela) -> dict:
    """O que o usuário preencheu, sem a marca de que já calculou."""
    return {k: v for k, v in tela.exportar().items() if k != "calculado"}


class PainelProjetos:
    def __init__(self, page: ft.Page, abas: Abas, projetos: Projetos, armazenamento: Armazenamento,
                 pedir_entrada: Callable[[], Awaitable[None]], sair: Callable[[], Awaitable[None]]):
        self.page, self.abas, self.projetos = page, abas, projetos
        self.armazenamento, self.pedir_entrada, self.sair = armazenamento, pedir_entrada, sair
        self.abertos: dict[str, Projeto] = {}  # projeto aberto em cada tela
        self.referencia = {chave: digitado(t) for chave, t in abas.salvaveis().items()}
        self.botoes = [
            ft.IconButton(ft.Icons.SAVE, tooltip="Salvar projeto", on_click=self.salvar),
            ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Meus projetos", on_click=self.abrir_painel),
        ]

    def alterada(self, chave: str) -> bool:
        return digitado(self.abas.salvaveis()[chave]) != self.referencia[chave]

    def esquecer(self) -> None:
        """Ao sair da conta: o que está na tela fica, mas deixa de ser um projeto da conta."""
        if self.abas.pagina is not None:
            self.fechar_painel()
        self.abertos.clear()
        self.referencia = {chave: digitado(type(t)()) for chave, t in self.abas.salvaveis().items()}

    # janelas

    def _avisar(self, mensagem: str) -> None:
        self.page.show_dialog(ft.SnackBar(mensagem))

    @staticmethod
    def _fechar(janela: ft.AlertDialog) -> None:
        janela.open = False
        janela.update()

    def _janela(self, titulo: str, conteudo: ft.Control, acoes: list[ft.Control], fechar: str) -> ft.AlertDialog:
        janela = ft.AlertDialog(title=titulo, content=ft.Container(conteudo, width=460))
        janela.actions = [ft.TextButton(fechar, on_click=lambda _: self._fechar(janela)), *acoes]
        self.page.show_dialog(janela)
        return janela

    def _confirmar(self, titulo: str, texto: str, botao: str, acao: Callable[[], Awaitable[None]]) -> None:
        async def confirmar(_):
            self._fechar(janela)
            await self._tentar(acao)

        janela = self._janela(titulo, ft.Text(texto), [ft.FilledButton(botao, on_click=confirmar)], "Cancelar")

    def _pedir_login(self) -> None:
        async def entrar(_):
            self._fechar(janela)
            await self.pedir_entrada()

        janela = self._janela(
            "Entre para salvar projetos",
            ft.Text("Os cálculos não exigem conta. Para guardar projetos, entre com o Google; "
                    "o que você já digitou continua aqui."),
            [ft.FilledButton("Entrar com Google", icon=ft.Icons.LOGIN, on_click=entrar)], "Agora não")

    async def _tentar(self, acao: Callable[[], Awaitable[None]]) -> None:
        try:
            await acao()
        except SemLogin:
            self._pedir_login()
        except (ErroProjeto, ErroLogin) as erro:
            self._avisar(str(erro))

    # salvar

    async def salvar(self, _=None) -> None:
        await self._tentar(self._salvar)

    async def _salvar(self) -> None:
        tela = self.abas.atual
        if self.abas.pagina is not None or not hasattr(tela, "exportar"):
            self._avisar("Abra a aba de um cálculo para salvar.")
            return
        if await self.projetos.autenticacao.sessao_valida() is None:
            raise SemLogin
        aberto = self.abertos.get(tela.chave)
        nome = ft.TextField(label="Nome do projeto", value=aberto.nome if aberto else "",
                            max_length=NOME_MAXIMO, autofocus=True)

        async def gravar(novo: bool) -> None:
            texto = (nome.value or "").strip()
            if not texto:
                nome.error = "Dê um nome ao projeto"
                return
            for botao in botoes:  # um clique duplo não cria dois projetos
                botao.disabled = True
            nome.error = None
            janela.update()
            try:
                entradas = tela.exportar()
                if novo:
                    projeto = await self.projetos.criar(texto, tela.chave, entradas)
                else:
                    projeto = await self.projetos.atualizar(aberto.id, texto, entradas)
            except (ErroProjeto, ErroLogin) as erro:
                nome.error = str(erro)
                for botao in botoes:
                    botao.disabled = False
                return
            self.abertos[tela.chave] = projeto
            self.referencia[tela.chave] = {k: v for k, v in entradas.items() if k != "calculado"}
            self._fechar(janela)
            self._avisar(f'Projeto "{projeto.nome}" salvo.')

        async def criar(_):
            await gravar(True)

        async def atualizar(_):
            await gravar(False)

        botoes = [ft.TextButton("Salvar como novo", on_click=criar),
                  ft.FilledButton("Salvar alterações", on_click=atualizar)] if aberto else [
                  ft.FilledButton("Salvar", on_click=criar)]
        janela = self._janela(f"Salvar projeto: {tela.titulo}", ft.Column([nome], tight=True), botoes, "Cancelar")

    # página "Minha conta"

    async def abrir_painel(self, _=None) -> None:
        await self._tentar(self._abrir_painel)

    async def _abrir_painel(self) -> None:
        plano = await self.projetos.plano()
        projetos = await self.projetos.listar()
        titulos = {chave: t.titulo for chave, t in self.abas.salvaveis().items()}
        sessao = self.projetos.autenticacao.sessao
        if sessao is None:  # saiu da conta enquanto a página carregava
            return
        self.painel = PaginaConta(sessao, plano, projetos, titulos, self)
        self.abas.mostrar_pagina(self.painel.raiz)
        self.page.update()

    def fechar_painel(self, _=None) -> None:
        self.abas.mostrar(self.abas.indice)
        self.page.update()  # o botão clicado saiu da tela: a atualização automática não alcança o resto

    async def exportar_dados(self, _=None) -> None:
        await self._tentar(self._exportar_dados)

    async def _exportar_dados(self) -> None:
        plano, projetos = await self.projetos.plano(), await self.projetos.exportar()
        sessao = self.projetos.autenticacao.sessao
        if sessao is None:
            raise SemLogin
        dados = {"conta": {"nome": sessao.nome, "email": sessao.email, "plano": plano.nome}, "projetos": projetos}
        await salvar_texto("pystruct_meus_dados.json", json.dumps(dados, ensure_ascii=False, indent=2))

    def pedir_exclusao_da_conta(self, _=None) -> None:
        campo = ft.TextField(label=f"Digite {PALAVRA_EXCLUIR} para confirmar", autofocus=True)

        async def excluir(_):
            if (campo.value or "").strip().upper() != PALAVRA_EXCLUIR:
                campo.error = f"Digite {PALAVRA_EXCLUIR}"
                return
            botao.disabled, campo.error = True, None
            janela.update()
            try:
                await self.projetos.excluir_conta()
            except (ErroProjeto, ErroLogin) as erro:
                campo.error, botao.disabled = str(erro), False
                return
            self._fechar(janela)
            await self.sair()
            self._avisar("Sua conta e seus projetos foram excluídos.")

        botao = ft.FilledButton("Excluir conta", on_click=excluir,
                                style=ft.ButtonStyle(bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR))
        janela = self._janela("Excluir a conta?", ft.Column([
            ft.Text("A conta e todos os projetos salvos serão apagados. Não dá para desfazer. "
                    "Se quiser guardar uma cópia, exporte os dados antes."), campo], tight=True), [botao], "Cancelar")

    # abrir, renomear e excluir projetos

    def pedir_exclusao(self, projeto: Projeto) -> None:
        self._confirmar("Excluir projeto", f'Excluir "{projeto.nome}"? Não dá para desfazer.', "Excluir",
                        lambda: self._excluir(projeto))

    def pedir_nome(self, projeto: Projeto) -> None:
        campo = ft.TextField(label="Nome do projeto", value=projeto.nome, max_length=NOME_MAXIMO, autofocus=True)

        async def renomear(_):
            nome = (campo.value or "").strip()
            if not nome:
                campo.error = "Dê um nome ao projeto"
                return
            try:
                novo = await self.projetos.renomear(projeto.id, nome)
            except (ErroProjeto, ErroLogin) as erro:
                campo.error = str(erro)
                return
            self.abertos = {tela: novo if p.id == novo.id else p for tela, p in self.abertos.items()}
            self._fechar(janela)
            await self.abrir_painel()

        janela = self._janela("Renomear projeto", ft.Column([campo], tight=True),
                              [ft.FilledButton("Renomear", on_click=renomear)], "Cancelar")

    async def abrir(self, projeto: Projeto) -> None:
        await self._tentar(lambda: self._abrir(projeto))

    async def _abrir(self, projeto: Projeto) -> None:
        if projeto.tela not in self.referencia:
            raise ErroProjeto("Este projeto foi salvo por uma versão mais nova do Pystruct. Recarregue a página.")
        if self.alterada(projeto.tela):
            titulo = self.abas.salvaveis()[projeto.tela].titulo
            self._confirmar("Descartar o que está na tela?",
                            f'A aba {titulo} tem dados que não foram salvos. Abrir "{projeto.nome}" os substitui.',
                            "Descartar e abrir", lambda: self._carregar(projeto))
            return
        await self._carregar(projeto)

    async def _carregar(self, projeto: Projeto) -> None:
        projeto = await self.projetos.abrir(projeto.id)
        antiga = self.abas.salvaveis()[projeto.tela]
        nova = preencher_nova(antiga, projeto.entradas)
        self.abas.trocar(antiga, nova)
        self.abas.mostrar(self.abas.telas.index(nova))
        self.abertos[projeto.tela] = projeto
        self.referencia[projeto.tela] = digitado(nova)
        self.page.update()

    async def _excluir(self, projeto: Projeto) -> None:
        await self.projetos.excluir(projeto.id)
        self.abertos = {tela: p for tela, p in self.abertos.items() if p.id != projeto.id}
        await self._abrir_painel()

    # o login recarrega a página: o que foi digitado fica guardado no aparelho e volta depois

    async def guardar_rascunho(self) -> None:
        telas = {chave: t.exportar() for chave, t in self.abas.salvaveis().items() if self.alterada(chave)}
        if telas:
            await self.armazenamento.set(CHAVE_RASCUNHO, json.dumps({"aba": self.abas.indice, "telas": telas}))

    async def recuperar_rascunho(self) -> None:
        guardado = await self.armazenamento.get(CHAVE_RASCUNHO)
        if not guardado:
            return
        await self.armazenamento.remove(CHAVE_RASCUNHO)
        try:
            rascunho = json.loads(guardado)
            for chave, antiga in self.abas.salvaveis().items():
                if chave in rascunho["telas"] and not self.alterada(chave):
                    self.abas.trocar(antiga, preencher_nova(antiga, rascunho["telas"][chave]))
            if rascunho["aba"] in range(len(self.abas.telas)):
                self.abas.mostrar(rascunho["aba"])
        except (ValueError, KeyError, TypeError, ErroProjeto):
            self._avisar("Não foi possível recuperar o que estava digitado antes do login.")
        self.page.update()
