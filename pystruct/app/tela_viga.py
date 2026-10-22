"""Tela da viga: análise da viga contínua e dimensionamento da seção."""
from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ..calculo import viga, viga_continua
from ..export import autocad, memoria
from ..formatacao import formatar
from . import desenho_viga
from .componentes import (CampoNumero, CartaoResultado, Entrada, Linha, ler_campos, linha_erro, salvar_texto,
                          secao)
from .desenho import Desenho

# q e L lado a lado em qualquer largura de tela
COLUNAS_PAR = {"xs": 6}
COLUNAS_TABELA = ("Apoio", "M apoio (kN·m)", "Reação (kN)", "Vão", "M+ máx (kN·m)")


def _campos_carga(prefixo: str) -> dict[str, CampoNumero]:
    campos = {
        "q": CampoNumero(Entrada("q", f"{prefixo} - q", "kN/m")),
        "L": CampoNumero(Entrada("L", f"{prefixo} - L", "m")),
    }
    for campo in campos.values():
        campo.col = COLUNAS_PAR
    return campos


def _titulo(texto: str) -> ft.Text:
    return ft.Text(texto, theme_style=ft.TextThemeStyle.TITLE_MEDIUM)


def _pagina(controles: list[ft.Control]) -> ft.Control:
    return ft.Container(
        ft.Column(controles, scroll=ft.ScrollMode.AUTO, expand=True),
        padding=ft.Padding.only(top=16),
    )


class CamposBalanco:
    """Chave liga/desliga do balanço com os campos de carga e comprimento."""

    def __init__(self, lado: str, ao_mudar: Callable[[], None]):
        self.ao_mudar = ao_mudar
        self.chave = ft.Switch(label=f"Balanço {lado}", value=False, on_change=self._alternar, col=12)
        self.campos = _campos_carga(f"Balanço {lado}")
        self.raiz = ft.ResponsiveRow([self.chave, *self.campos.values()])
        self._habilitar()

    @property
    def ativo(self) -> bool:
        return bool(self.chave.value)

    def _alternar(self, _=None) -> None:
        self._habilitar()
        self.ao_mudar()

    def _habilitar(self) -> None:
        for campo in self.campos.values():
            campo.disabled = not self.ativo
            campo.error = None

    def campos_ativos(self) -> dict[str, CampoNumero]:
        return self.campos if self.ativo else {}

    @staticmethod
    def balanco(valores: dict[str, float]) -> viga_continua.Balanco | None:
        return viga_continua.Balanco(valores["q"], valores["L"]) if valores else None


class PaginaAnalise:
    """Análise da viga contínua: vãos, cargas, esforços e diagrama."""

    def __init__(self, ao_escolher_momento: Callable[[str, float], None]):
        self.ao_escolher_momento = ao_escolher_momento
        self.vaos: list[dict[str, CampoNumero]] = []
        self.resultado: viga_continua.ResultadoViga | None = None
        self.erro: str | None = None
        self.momentos: dict[str, float] = {}

        self.bal_esq = CamposBalanco("esquerdo", self.atualizar_esquema)
        self.bal_dir = CamposBalanco("direito", self.atualizar_esquema)
        self.linhas_vaos = ft.Column(spacing=12)
        self.botao_remover = ft.IconButton(ft.Icons.REMOVE, tooltip="Remover o último vão", on_click=self.remover_vao)
        self.esquema = Desenho(130, lambda largura, altura: desenho_viga.esquema(
            len(self.vaos), self.bal_esq.ativo, self.bal_dir.ativo, largura, altura))
        self.secao = {
            "E": CampoNumero(Entrada("E", "Módulo de elasticidade E", padrao="30e6")),
            "I": CampoNumero(Entrada("I", "Momento de inércia I", padrao="26785")),
        }
        for campo in self.secao.values():
            campo.col = COLUNAS_PAR

        self.botao_memoria = ft.OutlinedButton(
            "Salvar memória de cálculo", icon=ft.Icons.SAVE_ALT, on_click=self.salvar_memoria, disabled=True,
        )
        formulario = ft.Column(
            [
                ft.Row(
                    [_titulo("Vãos"),
                     ft.Row([self.botao_remover,
                             ft.IconButton(ft.Icons.ADD, tooltip="Adicionar vão", on_click=self.adicionar_vao)])],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                self.linhas_vaos,
                self.esquema,
                _titulo("Balanços"),
                self.bal_esq.raiz,
                self.bal_dir.raiz,
                secao("Seção", list(self.secao.values())),
                ft.Row(
                    [ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular),
                     self.botao_memoria],
                    wrap=True,
                ),
            ],
            spacing=20,
        )

        self.tabela = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(t), numeric=True) for t in COLUNAS_TABELA],
            column_spacing=20,
            horizontal_margin=8,
        )
        self.diagrama = Desenho(240, self._desenhar_diagrama)
        self.escolha_momento = ft.Dropdown(label="Momento para dimensionar", expand=True)
        self.saida = ft.Column(spacing=16)
        self.raiz = _pagina([
            ft.ResponsiveRow(
                [
                    ft.Container(formulario, col={"xs": 12, "md": 5}),
                    ft.Container(
                        ft.Card(ft.Container(ft.Column([_titulo("Resultados"), self.saida]), padding=16)),
                        col={"xs": 12, "md": 7},
                    ),
                ],
                spacing=24,
                run_spacing=24,
            ),
        ])

        self.limpar_resultado()
        self.adicionar_vao()

    # vãos

    def adicionar_vao(self, _=None) -> None:
        campos = _campos_carga(f"Vão {len(self.vaos) + 1}")
        self.vaos.append(campos)
        self.linhas_vaos.controls.append(ft.ResponsiveRow(list(campos.values())))
        self.atualizar_esquema()

    def remover_vao(self, _=None) -> None:
        if len(self.vaos) > 1:
            self.vaos.pop()
            self.linhas_vaos.controls.pop()
            self.atualizar_esquema()

    def atualizar_esquema(self) -> None:
        self.botao_remover.disabled = len(self.vaos) <= 1
        self.esquema.atualizar()

    # resultados

    def limpar_resultado(self) -> None:
        self.resultado, self.momentos = None, {}
        self.botao_memoria.disabled = True
        self.saida.controls = [ft.Text("Preencha os dados e clique em Calcular.", color=ft.Colors.ON_SURFACE_VARIANT)]

    def mostrar_erro(self, mensagem: str) -> None:
        self.limpar_resultado()
        self.erro = mensagem
        self.saida.controls = [linha_erro(mensagem)]

    def _desenhar_diagrama(self, largura: float, altura: float) -> list:
        if self.resultado is None:
            return []
        return desenho_viga.diagrama_momentos(self.resultado, largura, altura)

    def _linhas_tabela(self, res: viga_continua.ResultadoViga) -> list[ft.DataRow]:
        linhas = []
        for k in range(res.n_vaos + 1):
            tem_vao = k < res.n_vaos
            valores = (
                str(k + 1),
                formatar(res.momentos_apoio[k]),
                formatar(res.reacoes[k]),
                str(k + 1) if tem_vao else "",
                formatar(res.momentos_positivos[k]) if tem_vao else "",
            )
            linhas.append(ft.DataRow([ft.DataCell(ft.Text(v)) for v in valores]))
        return linhas

    # cálculo

    def calcular(self, _=None) -> None:
        grupos = [*self.vaos, self.bal_esq.campos_ativos(), self.bal_dir.campos_ativos(), self.secao]
        lidos = [ler_campos(campos) for campos in grupos]
        if any(valores is None for valores in lidos):
            self.mostrar_erro("Corrija os campos marcados.")
            return
        *vaos, esq, dir_, secao_ = lidos
        try:
            res = viga_continua.analisar(
                [v["q"] for v in vaos], [v["L"] for v in vaos], secao_["E"], secao_["I"],
                balanco_esq=CamposBalanco.balanco(esq), balanco_dir=CamposBalanco.balanco(dir_),
            )
        except (ValueError, ArithmeticError) as erro:
            self.mostrar_erro(str(erro))
            return

        self.resultado, self.erro = res, None
        self.botao_memoria.disabled = False
        self.tabela.rows = self._linhas_tabela(res)
        self.diagrama.atualizar()

        self.momentos = {}
        for k, m in enumerate(res.momentos_apoio):
            if m != 0:
                self.momentos[f"Apoio {k + 1} (negativo)"] = m
        for k, m in enumerate(res.momentos_positivos):
            self.momentos[f"Vão {k + 1} (positivo)"] = m
        self.escolha_momento.options = [
            ft.DropdownOption(key=rotulo, text=f"{rotulo}: {formatar(m)} kN·m") for rotulo, m in self.momentos.items()
        ]
        self.escolha_momento.value = max(self.momentos, key=lambda rotulo: abs(self.momentos[rotulo]))

        self.saida.controls = [
            ft.Row([self.tabela], scroll=ft.ScrollMode.AUTO),
            ft.Text("Diagrama de momentos fletores (kN·m)", theme_style=ft.TextThemeStyle.TITLE_SMALL),
            self.diagrama,
            ft.Row(
                [self.escolha_momento,
                 ft.FilledTonalButton("Dimensionar", icon=ft.Icons.ARROW_FORWARD, on_click=self.enviar_momento)],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        ]

    def enviar_momento(self, _=None) -> None:
        rotulo = self.escolha_momento.value
        if rotulo in self.momentos:
            self.ao_escolher_momento(rotulo, self.momentos[rotulo])

    async def salvar_memoria(self, _=None) -> None:
        if self.resultado is not None:
            await salvar_texto("memoria_viga.txt", memoria.memoria_viga_continua(self.resultado))


DADOS_SECAO = [
    Entrada("altura", "Altura", "cm"),
    Entrada("base", "Base", "cm"),
    Entrada("c", "Cobrimento c", "cm"),
]
MATERIAIS = [
    Entrada("fck", "fck", "MPa"),
    Entrada("ca", "Aço CA", "kgf/mm²", "50"),
]
ARMADURA = [
    Entrada("fil", "φl - diâmetro longitudinal", "cm"),
    Entrada("fit", "φt - diâmetro do estribo", "cm"),
    Entrada("bitola", "Bitola das barras", "mm"),
]


class PaginaDimensionamento:
    """Dimensionamento da seção à flexão e detalhamento das barras."""

    def __init__(self):
        self.campos: dict[str, CampoNumero] = {}
        self.ultimo: tuple[viga.DadosSecaoViga, viga.ResultadoSecaoViga] | None = None
        self.resultado = CartaoResultado()

        self.mk = CampoNumero(Entrada("mk", "Mk - em módulo", "kN·m"))
        self.mk.on_change = self._mk_alterado
        self.campos["mk"] = self.mk
        self.botao_autocad = ft.OutlinedButton(
            "Script do AutoCAD", icon=ft.Icons.ARCHITECTURE, on_click=self.gerar_autocad, disabled=True,
        )
        formulario = ft.Column(
            [
                secao("Esforço", [self.mk]),
                secao("Seção", self._criar_campos(DADOS_SECAO)),
                secao("Materiais", self._criar_campos(MATERIAIS)),
                secao("Armadura", self._criar_campos(ARMADURA)),
                ft.Row(
                    [ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular), self.botao_autocad],
                    wrap=True,
                ),
            ],
            spacing=20,
        )
        self.raiz = _pagina([
            ft.ResponsiveRow(
                [
                    ft.Container(formulario, col={"xs": 12, "md": 7}),
                    ft.Container(self.resultado, col={"xs": 12, "md": 5}),
                ],
                spacing=24,
                run_spacing=24,
            ),
        ])

    def _criar_campos(self, entradas: list[Entrada]) -> list[ft.Control]:
        novos = {e.nome: CampoNumero(e) for e in entradas}
        self.campos.update(novos)
        return list(novos.values())

    def _mk_alterado(self, _=None) -> None:
        self.mk.error = None
        self.mk.helper = None

    def usar_momento(self, origem: str, momento: float) -> None:
        """Preenche Mk com um momento vindo da análise da viga."""
        self.mk.value = formatar(abs(momento))
        self.mk.error = None
        self.mk.helper = f"da análise: {origem.split(' (')[0]}"

    def calcular(self, _=None) -> None:
        valores = ler_campos(self.campos)
        if valores is None:
            self._falhou("Corrija os campos marcados.")
            return
        try:
            dados = viga.DadosSecaoViga(**valores)
            res = viga.dimensionar(dados)
        except (ValueError, ZeroDivisionError) as erro:
            self._falhou(str(erro))
            return

        self.ultimo = (dados, res)
        self.botao_autocad.disabled = False
        fl, dist = res.flexao, res.distribuicao
        self.resultado.mostrar([
            Linha("Md", res.md, "kN·m"),
            Linha("Altura útil d", res.d, "cm"),
            Linha("Linha neutra x", fl.x, "cm"),
            Linha("x/d", f"{formatar(fl.x_d)} - " + ("permitida" if fl.ductil else "não permitida"), alerta=not fl.ductil),
            Linha("Área de aço calculada", fl.as_calc, "cm²"),
            Linha("Área de aço mínima", fl.as_min, "cm²"),
            Linha("Número de barras", f"{dist.n_barras} φ {formatar(dados.bitola, 1)} mm"),
            Linha("ah - espaçamento horizontal", dist.ah, "cm", casas=2),
            Linha("av - espaçamento vertical", dist.av, "cm", casas=2),
            Linha("Barras em cada camada", str(dist.barras_por_camada)),
            Linha("Nº de camadas", str(dist.n_camadas)),
            Linha("Barras na última camada", str(dist.barras_ultima_camada)),
        ])

    def _falhou(self, mensagem: str) -> None:
        self.ultimo = None
        self.botao_autocad.disabled = True
        self.resultado.mostrar_erro(mensagem)

    async def gerar_autocad(self, _=None) -> None:
        if self.ultimo is None:
            return
        dados, res = self.ultimo
        script = autocad.script_secao_viga(dados.base, dados.altura, dados.c, dados.fit, dados.bitola, res.distribuicao)
        await salvar_texto("Viga.scr", script)


class TelaViga:
    titulo = "Viga"

    def __init__(self):
        self.dimensionamento = PaginaDimensionamento()
        self.analise = PaginaAnalise(self.dimensionar_momento)
        self.abas = ft.Tabs(
            length=2,
            expand=True,
            content=ft.Column(
                [
                    ft.TabBar(tabs=[ft.Tab(label="Análise", icon=ft.Icons.SHOW_CHART),
                                    ft.Tab(label="Dimensionamento", icon=ft.Icons.GRID_ON)]),
                    ft.TabBarView([self.analise.raiz, self.dimensionamento.raiz], expand=True),
                ],
                expand=True,
            ),
        )
        self.raiz = ft.Column(
            [ft.Text(self.titulo, theme_style=ft.TextThemeStyle.HEADLINE_SMALL), self.abas],
            expand=True,
        )

    def dimensionar_momento(self, origem: str, momento: float) -> None:
        self.dimensionamento.usar_momento(origem, momento)
        self.abas.selected_index = 1

