"""Botões e janelas dos projetos salvos na conta."""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import datetime

import flet as ft

from ..conta.autenticacao import Armazenamento, ErroLogin
from ..conta.projetos import NOME_MAXIMO, ErroProjeto, Plano, Projeto, Projetos, SemLogin
from .abas import Abas

CHAVE_RASCUNHO = "pystruct.rascunho"
NOMES_PLANO = {"gratis": "grátis", "pago": "pago"}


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


def texto_uso(usados: int, plano: Plano) -> str:
    nome = NOMES_PLANO.get(plano.nome, plano.nome)
    if plano.limite is None:
        return f"{usados} projeto{'s' if usados != 1 else ''} (plano {nome}, sem limite)"
    return f"{usados} de {plano.limite} projetos (plano {nome})"


def data_curta(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso[:19] + "+00:00").astimezone().strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return ""


class PainelProjetos:
    def __init__(self, page: ft.Page, abas: Abas, projetos: Projetos, armazenamento: Armazenamento,
                 pedir_entrada: Callable[[], Awaitable[None]]):
        self.page, self.abas, self.projetos = page, abas, projetos
        self.armazenamento, self.pedir_entrada = armazenamento, pedir_entrada
        self.abertos: dict[str, Projeto] = {}  # projeto aberto em cada tela
        self.referencia = {chave: digitado(t) for chave, t in abas.salvaveis().items()}
        self.botoes = [
            ft.IconButton(ft.Icons.SAVE, tooltip="Salvar projeto", on_click=self.salvar),
            ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Meus projetos", on_click=self.listar),
        ]

    def alterada(self, chave: str) -> bool:
        return digitado(self.abas.salvaveis()[chave]) != self.referencia[chave]

    def esquecer(self) -> None:
        """Ao sair da conta: o que está na tela fica, mas deixa de ser um projeto da conta."""
        self.abertos.clear()
        self.referencia = {chave: digitado(type(t)()) for chave, t in self.abas.salvaveis().items()}

    # janelas

    def _avisar(self, mensagem: str) -> None:
        self.page.show_dialog(ft.SnackBar(mensagem))

    @staticmethod
    def _fechar(janela: ft.AlertDialog) -> None:
        janela.open = False
        janela.update()

    def _janela(self, titulo: str, conteudo: ft.Control, acoes: list[ft.Control], fechar: str,
                altura: float | None = None) -> ft.AlertDialog:
        janela = ft.AlertDialog(title=titulo, content=ft.Container(conteudo, width=460, height=altura))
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
        if not hasattr(tela, "exportar"):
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

    # abrir e excluir

    async def listar(self, _=None) -> None:
        await self._tentar(self._listar)

    async def _listar(self) -> None:
        plano = await self.projetos.plano()
        projetos = await self.projetos.listar()
        titulos = {chave: t.titulo for chave, t in self.abas.salvaveis().items()}

        def linha(p: Projeto) -> ft.Control:
            async def abrir(_):
                self._fechar(janela)
                await self._tentar(lambda: self._abrir(p))

            def excluir(_):
                self._fechar(janela)
                self._confirmar("Excluir projeto", f'Excluir "{p.nome}"? Não dá para desfazer.', "Excluir",
                                lambda: self._excluir(p))

            return ft.ListTile(
                title=p.nome, subtitle=f"{titulos.get(p.tela, p.tela)} · {data_curta(p.atualizado_em)}",
                on_click=abrir,
                trailing=ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Excluir", on_click=excluir),
            )

        itens = [linha(p) for p in projetos] or [ft.Text("Nenhum projeto salvo ainda.")]
        janela = self._janela("Meus projetos", ft.Column(
            [ft.Text(texto_uso(len(projetos), plano), color=ft.Colors.ON_SURFACE_VARIANT), *itens],
            scroll=ft.ScrollMode.AUTO), [], "Fechar", altura=min(48 + 82 * len(itens), 420))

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
        await self._listar()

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
