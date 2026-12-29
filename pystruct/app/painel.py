"""Página "Minha conta": dados da conta, plano, projetos salvos, exportação e exclusão. Só a tela."""
from __future__ import annotations

import unicodedata
from datetime import datetime
from typing import Protocol

import flet as ft

from ..conta.autenticacao import Sessao
from ..conta.projetos import Plano, Projeto

NOMES_PLANO = {"gratis": "grátis", "pago": "pago"}


def texto_uso(usados: int, plano: Plano) -> str:
    if plano.limite is None:
        return f"{usados} projeto{'s' if usados != 1 else ''}, sem limite"
    return f"{usados} de {plano.limite} projetos"


def data_curta(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso[:19] + "+00:00").astimezone().strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return ""


def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


class Acoes(Protocol):
    """O que a página pede para fazer; implementado por `PainelProjetos`."""
    async def abrir(self, projeto: Projeto) -> None: ...
    def pedir_nome(self, projeto: Projeto) -> None: ...
    def pedir_exclusao(self, projeto: Projeto) -> None: ...
    async def exportar_dados(self, _=None) -> None: ...
    def pedir_exclusao_da_conta(self, _=None) -> None: ...
    def fechar_painel(self, _=None) -> None: ...


def _cartao(titulo: str, controles: list[ft.Control]) -> ft.Control:
    return ft.Card(ft.Container(
        ft.Column([ft.Text(titulo, theme_style=ft.TextThemeStyle.TITLE_MEDIUM), *controles], spacing=12,
                  horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        padding=16,
    ))


class PaginaConta:
    def __init__(self, sessao: Sessao, plano: Plano, projetos: list[Projeto], titulos: dict[str, str], acoes: Acoes):
        self.projetos, self.titulos, self.acoes = projetos, titulos, acoes
        discreto = ft.Colors.ON_SURFACE_VARIANT
        self.uso = ft.Text(texto_uso(len(projetos), plano))
        self.barra = ft.ProgressBar(value=min(len(projetos) / plano.limite, 1) if plano.limite else 0,
                                    visible=plano.limite is not None)
        self.busca = ft.TextField(label="Buscar projeto", prefix_icon=ft.Icons.SEARCH, on_change=self.filtrar,
                                  visible=bool(projetos))
        self.lista = ft.Column(spacing=0)
        self.filtrar()
        conta = [ft.Text(sessao.nome, weight=ft.FontWeight.BOLD)] if sessao.nome else []
        self.raiz = ft.Column(
            [
                ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Voltar ao cálculo", on_click=acoes.fechar_painel),
                        ft.Text("Minha conta", theme_style=ft.TextThemeStyle.HEADLINE_SMALL)]),
                ft.ResponsiveRow(
                    [
                        ft.Container(_cartao("Meus projetos", [self.busca, self.lista]), col={"xs": 12, "md": 7}),
                        ft.Container(ft.Column([
                            _cartao("Conta", [*conta, ft.Text(sessao.email, selectable=True)]),
                            _cartao(f"Plano {NOMES_PLANO.get(plano.nome, plano.nome)}", [
                                self.uso, self.barra, ft.Text("Os cálculos não têm limite.", color=discreto)]),
                            _cartao("Seus dados", [
                                ft.Text("Baixe uma cópia dos seus projetos ou exclua a conta com tudo o que ela guarda.",
                                        color=discreto),
                                ft.Row([
                                    ft.OutlinedButton("Exportar dados", icon=ft.Icons.DOWNLOAD,
                                                      on_click=acoes.exportar_dados),
                                    ft.TextButton("Excluir conta", icon=ft.Icons.DELETE_FOREVER,
                                                  style=ft.ButtonStyle(color=ft.Colors.ERROR),
                                                  on_click=acoes.pedir_exclusao_da_conta),
                                ], wrap=True)]),
                        ], spacing=16, horizontal_alignment=ft.CrossAxisAlignment.STRETCH), col={"xs": 12, "md": 5}),
                    ],
                    spacing=24,
                    run_spacing=24,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def filtrar(self, _=None) -> None:
        procurado = sem_acento((self.busca.value or "").strip())
        achados = [p for p in self.projetos
                   if procurado in sem_acento(f"{p.nome} {self.titulos.get(p.tela, p.tela)}")]
        vazio = "Nenhum projeto com esse nome." if self.projetos else \
            "Nenhum projeto salvo ainda. Abra um cálculo e use o botão Salvar projeto."
        self.lista.controls = [self._linha(p) for p in achados] or [ft.Text(vazio)]

    def _linha(self, projeto: Projeto) -> ft.Control:
        async def abrir(_):
            await self.acoes.abrir(projeto)

        return ft.ListTile(
            title=projeto.nome,
            subtitle=f"{self.titulos.get(projeto.tela, projeto.tela)} · {data_curta(projeto.atualizado_em)}",
            on_click=abrir,
            trailing=ft.Row([
                ft.IconButton(ft.Icons.EDIT_OUTLINED, tooltip="Renomear",
                              on_click=lambda _: self.acoes.pedir_nome(projeto)),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Excluir",
                              on_click=lambda _: self.acoes.pedir_exclusao(projeto)),
            ], tight=True, spacing=0),
        )
