"""Botão de entrar e menu da conta, na barra superior. Só no navegador, por enquanto."""
from __future__ import annotations

from urllib.parse import urljoin

import flet as ft

from ..conta import config
from ..conta.autenticacao import Autenticacao, ErroLogin, Sessao, endereco_limpo
from ..conta.projetos import Projetos
from .abas import Abas
from .projetos import PainelProjetos


class BotaoConta(ft.Container):
    projetos: PainelProjetos  # definido por `instalar`: os dois se usam

    def __init__(self, autenticacao: Autenticacao):
        super().__init__(padding=ft.Padding.only(right=12))
        self.autenticacao = autenticacao
        self.mostrar(None)

    def mostrar(self, sessao: Sessao | None) -> None:
        if sessao is None:
            self.content = ft.TextButton("Entrar com Google", icon=ft.Icons.LOGIN, on_click=self.entrar)
            return
        self.content = ft.PopupMenuButton(
            icon=ft.Icons.ACCOUNT_CIRCLE,
            tooltip=sessao.nome or sessao.email,
            items=[
                ft.PopupMenuItem(content=sessao.email or sessao.nome, disabled=True),
                ft.PopupMenuItem(content="Minha conta", icon=ft.Icons.MANAGE_ACCOUNTS,
                                 on_click=self.abrir_painel),
                ft.PopupMenuItem(content="Sair", icon=ft.Icons.LOGOUT, on_click=self.sair),
            ],
        )

    async def iniciar(self) -> None:
        """Conclui o login que voltou na URL ou recupera a sessão guardada."""
        try:
            self.mostrar(await self.autenticacao.retomar(self.page.url or ""))
        except ErroLogin as erro:
            self.page.show_dialog(ft.SnackBar(str(erro)))
        self.update()
        await self.projetos.recuperar_rascunho()

    async def entrar(self, _=None) -> None:
        await self.projetos.guardar_rascunho()
        endereco = await self.autenticacao.comecar(self.page.url or "")
        # na mesma aba: não depende de pop-up e o retorno recarrega o app já com o código
        await ft.UrlLauncher().launch_url(endereco, web_only_window_name="_self")

    async def abrir_painel(self, _=None) -> None:
        await self.projetos.abrir_painel()

    async def sair(self, _=None) -> None:
        await self.autenticacao.sair()
        self.projetos.esquecer()
        self.mostrar(None)
        self.page.update()  # quem chamou (menu ou janela) já saiu da tela


def instalar(page: ft.Page, abas: Abas) -> None:
    """Põe a conta e os projetos na barra superior, se o login estiver configurado."""
    dados = config.carregar()
    if dados is None or not page.web:
        return
    aparelho = ft.SharedPreferences()
    autenticacao = Autenticacao(dados, aparelho)
    botao = BotaoConta(autenticacao)
    botao.projetos = PainelProjetos(page, abas, Projetos(autenticacao), aparelho, botao.entrar, botao.sair)
    # páginas estáticas que o `publicar_web.py` põe ao lado do app
    site = endereco_limpo(page.url or "")
    termos = ft.TextButton("Termos", url=urljoin(site, "termos.html"))
    privacidade = ft.TextButton("Privacidade", url=urljoin(site, "privacidade.html"))
    page.appbar = ft.AppBar(title=ft.Text("Pystruct"), actions=[termos, privacidade, *botao.projetos.botoes, botao])
    page.update()  # `iniciar` usa `botao.page`, que só existe depois que a barra entra na página
    page.run_task(botao.iniciar)
