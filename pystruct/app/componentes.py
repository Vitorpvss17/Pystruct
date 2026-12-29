"""Componentes do app Flet reutilizados pelas telas."""
from __future__ import annotations

from dataclasses import dataclass

import flet as ft

from ..export import memoria
from ..formatacao import formatar, ler_numero
from ..historico import Etapa, Passo

# largura de cada campo na grade de 12 colunas: 1 por linha no celular, 2 no tablet, 3 no desktop
COLUNAS_CAMPO = {"xs": 12, "sm": 6, "lg": 4}
TEXTO_LONGO = 40  # caracteres a partir dos quais o valor de uma linha de resultado quebra


@dataclass(frozen=True)
class Entrada:
    """Descrição de um campo numérico; `nome` é o nome do campo na dataclass `Dados...`."""
    nome: str
    rotulo: str
    unidade: str = ""
    padrao: str = ""


class CampoNumero(ft.TextField):
    def __init__(self, entrada: Entrada):
        super().__init__(
            label=entrada.rotulo,
            suffix=entrada.unidade or None,
            value=entrada.padrao,
            keyboard_type=ft.KeyboardType.NUMBER,
            col=COLUNAS_CAMPO,
            on_change=self._limpar_erro,
        )
        self.rotulo = entrada.rotulo

    def _limpar_erro(self, _=None) -> None:
        self.error = None

    def valor(self) -> float:
        """Lê o número digitado; se for inválido, marca o campo e relança o erro."""
        try:
            return ler_numero(self.value or "", self.rotulo)
        except ValueError:
            self.error = "Digite um número"
            raise


def ler_campos(campos: dict[str, CampoNumero]) -> dict[str, float] | None:
    """Lê todos os campos, marcando cada um inválido. None se algum falhar."""
    valores, ok = {}, True
    for nome, campo in campos.items():
        try:
            valores[nome] = campo.valor()
        except ValueError:
            ok = False
    return valores if ok else None


def ler_controles(controles: dict[str, ft.Control]) -> dict[str, str | bool]:
    """O conteúdo dos campos como está na tela, mesmo incompleto, para salvar o projeto."""
    return {nome: bool(c.value) if isinstance(c, ft.Switch) else c.value or "" for nome, c in controles.items()}


def preencher_controles(controles: dict[str, ft.Control], valores: dict) -> None:
    """Desfaz `ler_controles`. Campo que o projeto não tem fica com o valor padrão; valor inválido é ValueError."""
    for nome, controle in controles.items():
        if nome not in valores:
            continue
        valor = valores[nome]
        if not isinstance(valor, bool if isinstance(controle, ft.Switch) else str):
            raise ValueError(f"valor inválido em {nome}")
        if isinstance(controle, ft.Dropdown) and valor not in [o.key for o in controle.options]:
            raise ValueError(f"opção inválida em {nome}")
        controle.value = valor


async def salvar_texto(nome: str, texto: str) -> None:
    """Salva o texto num arquivo escolhido pelo usuário; no navegador vira um download."""
    extensao = nome.rsplit(".", 1)[-1]
    await ft.FilePicker().save_file(
        file_name=nome,
        file_type=ft.FilePickerFileType.CUSTOM,
        allowed_extensions=[extensao],
        src_bytes=texto.encode("utf-8"),
    )


def secao(titulo: str, controles: list[ft.Control]) -> ft.Control:
    return ft.Column(
        [ft.Text(titulo, theme_style=ft.TextThemeStyle.TITLE_MEDIUM), ft.ResponsiveRow(controles)],
        spacing=8,
    )


def linha_erro(mensagem: str) -> ft.Control:
    return ft.Row(
        [ft.Icon(ft.Icons.ERROR_OUTLINE, color=ft.Colors.ERROR),
         ft.Text(mensagem, color=ft.Colors.ERROR, expand=True)],
    )


@dataclass
class Linha:
    rotulo: str
    valor: float | str
    unidade: str = ""
    casas: int = 3
    alerta: bool = False

    def texto(self) -> str:
        valor = formatar(self.valor, self.casas) if isinstance(self.valor, (int, float)) else self.valor
        return f"{valor} {self.unidade}".strip()


def _descrever(controle: ft.Control) -> tuple[str, str] | None:
    """(rótulo, valor) de um campo do formulário, ou None se não for um campo preenchível."""
    if isinstance(controle, CampoNumero):
        valor = f"{controle.value or '-'} {controle.suffix or ''}".strip()
        return controle.rotulo, f"{valor} ({controle.helper})" if controle.helper else valor
    if isinstance(controle, ft.Dropdown):
        texto = next((o.text for o in controle.options if o.key == controle.value), controle.value)
        return controle.label, texto or "-"
    if isinstance(controle, ft.Switch):
        return controle.label, "sim" if controle.value else "não"
    return None


def entradas_do_formulario(raiz: ft.Control) -> list[tuple[str, str]]:
    """Percorre o formulário na ordem da tela: títulos de seção viram grupos, campos desabilitados ficam de fora."""
    entradas: list[tuple[str, str]] = []

    def visitar(c: ft.Control) -> None:
        if getattr(c, "disabled", False) or getattr(c, "visible", True) is False:
            return
        campo = _descrever(c)
        if campo is not None:
            entradas.append(campo)
        elif isinstance(c, ft.Text) and c.theme_style == ft.TextThemeStyle.TITLE_MEDIUM:
            entradas.append((str(c.value), ""))
        for filho in getattr(c, "controls", None) or []:
            visitar(filho)
        if isinstance(getattr(c, "content", None), ft.Control):
            visitar(c.content)

    visitar(raiz)
    # grupos que ficaram sem campos (só botões, por exemplo) saem
    return [e for i, e in enumerate(entradas)
            if e[1] or (i + 1 < len(entradas) and entradas[i + 1][1])]


def _controle_passo(numero: str, passo: Passo) -> ft.Control:
    cor = ft.Colors.ERROR if passo.alerta else None
    textos: list[ft.Control] = [ft.Text(f"{numero} {passo.titulo}", weight=ft.FontWeight.W_500, color=cor)]
    if passo.formula:
        textos.append(ft.Text(passo.formula, color=ft.Colors.ON_SURFACE_VARIANT, selectable=True))
    if passo.calculo:
        textos.append(ft.Text(passo.calculo, selectable=True))
    if passo.resultado:
        textos.append(ft.Text(passo.resultado, weight=ft.FontWeight.BOLD, color=cor or ft.Colors.PRIMARY,
                              selectable=True))
    if passo.nota:
        textos.append(ft.Text(passo.nota, italic=True, size=12, color=ft.Colors.ON_SURFACE_VARIANT))
    return ft.Container(ft.Column(textos, spacing=2), padding=ft.Padding.only(left=8, bottom=8))


ETAPAS_ABERTAS = 12  # acima disso (pavimento) as etapas começam fechadas


def _aberto(e: ft.Event) -> bool:
    return e.data in (True, "true")


class _TileEtapa(ft.ExpansionTile):
    """Uma etapa do histórico; os passos só viram controles quando ela é aberta."""

    def __init__(self, numero: int, etapa: Etapa, aberta: bool):
        super().__init__(
            title=f"{numero}. {etapa.titulo}",
            expanded=aberta,
            dense=True,
            expanded_cross_axis_alignment=ft.CrossAxisAlignment.START,
            expanded_alignment=ft.Alignment.CENTER_LEFT,
            on_change=self._alternar,
        )
        self.numero, self.etapa = numero, etapa
        if aberta:
            self.montar()

    def montar(self) -> None:
        if not self.controls:
            self.controls = [_controle_passo(f"{self.numero}.{j}", passo)
                             for j, passo in enumerate(self.etapa.passos, 1)]

    def _alternar(self, e: ft.Event) -> None:
        self.expanded = _aberto(e)
        if self.expanded:
            self.montar()


class PainelHistorico(ft.ExpansionTile):
    """Histórico de cálculo expansível: uma seção por etapa, com os passos numerados.

    Os controles são montados só quando o painel (e cada etapa) é aberto: o
    histórico de um pavimento passa de cem etapas.
    """

    def __init__(self):
        super().__init__(
            title="Histórico de cálculo",
            subtitle="Passo a passo, com as fórmulas e os valores",
            leading=ft.Icons.HISTORY_EDU,
            controls_padding=ft.Padding.only(left=8, right=8, bottom=8),
            expanded_cross_axis_alignment=ft.CrossAxisAlignment.START,
            expanded_alignment=ft.Alignment.CENTER_LEFT,
            on_change=self._alternar,
            visible=False,
        )
        self.etapas: list[Etapa] = []

    def mostrar(self, etapas: list[Etapa] | None) -> None:
        self.etapas = etapas or []
        self.visible = bool(self.etapas)
        self.controls = []
        if self.expanded:
            self.montar()

    def montar(self) -> None:
        if not self.controls:
            abertas = len(self.etapas) <= ETAPAS_ABERTAS
            self.controls = [_TileEtapa(i, etapa, abertas) for i, etapa in enumerate(self.etapas, 1)]

    def _alternar(self, e: ft.Event) -> None:
        self.expanded = _aberto(e)
        if self.expanded:
            self.montar()


@dataclass(frozen=True)
class Memoria:
    """O que a memória de cálculo de uma tela precisa além dos campos e resultados."""
    titulo: str
    arquivo: str
    referencias: tuple[str, ...] = ()


class CartaoResultado(ft.Card):
    """Cartão com a lista de resultados, ou a mensagem de erro do cálculo.

    Com `memoria`, ganha o botão "Salvar memória de cálculo", habilitado enquanto
    houver resultado; os dados de entrada vêm de `formulario`, definido pela tela.
    """

    def __init__(self, memoria_calculo: Memoria | None = None):
        self.lista = ft.Column(spacing=6)
        self.memoria = memoria_calculo
        self.formulario: ft.Control | None = None
        self.botao_memoria = ft.OutlinedButton(
            "Salvar memória de cálculo", icon=ft.Icons.SAVE_ALT, on_click=self.salvar_memoria,
            visible=memoria_calculo is not None,
        )
        self.historico = PainelHistorico()
        super().__init__(
            content=ft.Container(
                ft.Column([ft.Text("Resultados", theme_style=ft.TextThemeStyle.TITLE_MEDIUM), self.lista,
                           self.historico, self.botao_memoria]),
                padding=16,
            ),
        )
        self.limpar()

    def limpar(self) -> None:
        self.lista.controls = [ft.Text("Preencha os dados e clique em Calcular.", color=ft.Colors.ON_SURFACE_VARIANT)]
        self.linhas: list[Linha] = []
        self.erro: str | None = None
        self.botao_memoria.disabled = True
        self.historico.mostrar(None)

    def mostrar(self, linhas: list[Linha], historico: list[Etapa] | None = None) -> None:
        """Mostra os resultados e, se houver, o histórico de cálculo (passo a passo)."""
        self.linhas, self.erro = linhas, None
        self.lista.controls = [self._linha(linha) for linha in linhas]
        self.botao_memoria.disabled = False
        self.historico.mostrar(historico)

    def mostrar_erro(self, mensagem: str) -> None:
        self.linhas, self.erro = [], mensagem
        self.lista.controls = [linha_erro(mensagem)]
        self.botao_memoria.disabled = True
        self.historico.mostrar(None)

    def texto_memoria(self) -> str:
        if self.memoria is None or not self.linhas:
            raise ValueError("Calcule antes de salvar a memória")
        entradas = entradas_do_formulario(self.formulario) if self.formulario is not None else []
        resultados = [(l.rotulo, "" if l.valor == "" and not l.unidade else l.texto(), l.alerta)
                      for l in self.linhas]
        return memoria.memoria_dimensionamento(self.memoria.titulo, entradas, resultados,
                                               list(self.memoria.referencias), self.historico.etapas)

    async def salvar_memoria(self, _=None) -> None:
        if self.linhas:
            await salvar_texto(self.memoria.arquivo, self.texto_memoria())

    @staticmethod
    def _linha(linha: Linha) -> ft.Control:
        if linha.valor == "" and not linha.unidade:  # subtítulo dentro do cartão
            return ft.Text(linha.rotulo, theme_style=ft.TextThemeStyle.TITLE_SMALL, color=ft.Colors.PRIMARY)
        cor = ft.Colors.ERROR if linha.alerta else None
        texto = linha.texto()
        # valores longos (avisos) dividem a largura e quebram a linha, sem espremer o rótulo
        longo = len(texto) > TEXTO_LONGO
        return ft.Row(
            [
                ft.Text(linha.rotulo, expand=1 if longo else True),
                ft.Text(texto, weight=ft.FontWeight.BOLD, color=cor, selectable=True,
                        expand=3 if longo else None, text_align=ft.TextAlign.RIGHT),
            ],
            vertical_alignment=ft.CrossAxisAlignment.START,
        )
