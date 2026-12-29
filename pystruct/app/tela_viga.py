"""Tela da viga: análise da viga contínua e dimensionamento da seção."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import fields

import flet as ft

from .. import referencias as refs
from ..calculo import armadura, cisalhamento, flecha, flecha_viga, viga, viga_continua
from ..export import autocad, memoria
from ..formatacao import formatar
from ..historico.viga import historico_analise, historico_secao
from . import desenho_viga
from .componentes import (COLUNAS_CAMPO, CampoNumero, CartaoResultado, Entrada, Linha, Memoria, PainelHistorico,
                          ler_campos, ler_controles, linha_erro, preencher_controles, salvar_texto, secao)
from .desenho import Desenho
from .tela_laje import NOMES_AGREGADO

# q e L lado a lado em qualquer largura de tela
COLUNAS_PAR = {"xs": 6}
COLUNAS_TABELA = ("Apoio", "M apoio (kN·m)", "V esq. (kN)", "V dir. (kN)", "Reação (kN)", "Vão", "M+ máx (kN·m)")

# esforço escolhido na análise: (rótulo, valor)
Esforco = tuple[str, float]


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

    def controles_salvos(self) -> dict[str, ft.Control]:
        return {"ativo": self.chave, **self.campos}

    def importar(self, valores: dict) -> None:
        preencher_controles(self.controles_salvos(), valores)
        self._habilitar()

    def campos_ativos(self) -> dict[str, CampoNumero]:
        return self.campos if self.ativo else {}

    @staticmethod
    def balanco(valores: dict[str, float]) -> viga_continua.Balanco | None:
        return viga_continua.Balanco(valores["q"], valores["L"]) if valores else None


class PaginaAnalise:
    """Análise da viga contínua: vãos, cargas, esforços e diagrama."""

    def __init__(self, ao_escolher: Callable[[Esforco, Esforco | None, float | None], None]):
        self.ao_escolher = ao_escolher
        self.vaos: list[dict[str, CampoNumero]] = []
        self.resultado: viga_continua.ResultadoViga | None = None
        self.erro: str | None = None
        self.momentos: dict[str, float] = {}
        self.cortantes: dict[str, float] = {}
        self.cargas_cortantes: dict[str, float] = {}  # q do trecho de cada cortante, para a redução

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
        self.diagrama_v = Desenho(240, self._desenhar_cortantes)
        self.escolha_momento = ft.Dropdown(label="Momento para dimensionar", expand=True)
        self.escolha_cortante = ft.Dropdown(label="Cortante para os estribos", expand=True)
        self.saida = ft.Column(spacing=16)
        self.historico = PainelHistorico()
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

    # projeto salvo

    def exportar(self) -> dict:
        return {
            "vaos": [ler_controles(campos) for campos in self.vaos],
            "balanco_esq": ler_controles(self.bal_esq.controles_salvos()),
            "balanco_dir": ler_controles(self.bal_dir.controles_salvos()),
            "secao": ler_controles(self.secao),
        }

    def importar(self, entradas: dict) -> None:
        for i, valores in enumerate(entradas["vaos"]):
            if i:  # a tela nova já vem com o primeiro
                self.adicionar_vao()
            preencher_controles(self.vaos[i], valores)
        self.bal_esq.importar(entradas["balanco_esq"])
        self.bal_dir.importar(entradas["balanco_dir"])
        preencher_controles(self.secao, entradas["secao"])
        self.atualizar_esquema()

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
        self.resultado, self.momentos, self.cortantes = None, {}, {}
        self.botao_memoria.disabled = True
        self.historico.mostrar(None)
        self.saida.controls = [ft.Text("Preencha os dados e clique em Calcular.", color=ft.Colors.ON_SURFACE_VARIANT)]

    def mostrar_erro(self, mensagem: str) -> None:
        self.limpar_resultado()
        self.erro = mensagem
        self.saida.controls = [linha_erro(mensagem)]

    def _desenhar_diagrama(self, largura: float, altura: float) -> list:
        if self.resultado is None:
            return []
        return desenho_viga.diagrama_momentos(self.resultado, largura, altura)

    def _desenhar_cortantes(self, largura: float, altura: float) -> list:
        if self.resultado is None:
            return []
        return desenho_viga.diagrama_cortantes(self.resultado, largura, altura)

    def _linhas_tabela(self, res: viga_continua.ResultadoViga) -> list[ft.DataRow]:
        linhas = []
        for k, (v_esq, v_dir) in enumerate(res.cortantes_apoios):
            tem_vao = k < res.n_vaos
            valores = (
                str(k + 1),
                formatar(res.momentos_apoio[k]),
                "" if v_esq is None else formatar(v_esq),
                "" if v_dir is None else formatar(v_dir),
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
        self.historico.mostrar(historico_analise(res, secao_["E"], secao_["I"]))
        self.tabela.rows = self._linhas_tabela(res)
        self.diagrama.atualizar()
        self.diagrama_v.atualizar()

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

        self.cortantes, self.cargas_cortantes = {}, {}
        q_trechos = [res.balanco_esq.q if res.balanco_esq else 0.0, *res.q,
                     res.balanco_dir.q if res.balanco_dir else 0.0]
        for k, (v_esq, v_dir) in enumerate(res.cortantes_apoios):
            for lado, v, q in (("à esquerda", v_esq, q_trechos[k]), ("à direita", v_dir, q_trechos[k + 1])):
                if v is not None:
                    self.cortantes[f"Apoio {k + 1}, {lado}"] = v
                    self.cargas_cortantes[f"Apoio {k + 1}, {lado}"] = q
        self.escolha_cortante.options = [
            ft.DropdownOption(key=rotulo, text=f"{rotulo}: {formatar(abs(v))} kN") for rotulo, v in self.cortantes.items()
        ]
        self.escolha_cortante.value = max(self.cortantes, key=lambda rotulo: abs(self.cortantes[rotulo]))

        self.saida.controls = [
            ft.Row([self.tabela], scroll=ft.ScrollMode.AUTO),
            ft.Text("Diagrama de momentos fletores (kN·m)", theme_style=ft.TextThemeStyle.TITLE_SMALL),
            self.diagrama,
            ft.Text("Diagrama de forças cortantes (kN)", theme_style=ft.TextThemeStyle.TITLE_SMALL),
            self.diagrama_v,
            ft.Text("Esforços para o dimensionamento", theme_style=ft.TextThemeStyle.TITLE_SMALL),
            ft.Row([self.escolha_momento]),
            ft.Row(
                [self.escolha_cortante,
                 ft.FilledTonalButton("Dimensionar", icon=ft.Icons.ARROW_FORWARD, on_click=self.enviar_esforcos)],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            self.historico,
        ]

    def enviar_esforcos(self, _=None) -> None:
        """Leva o momento e o cortante escolhidos para a aba de dimensionamento."""
        rotulo_m, rotulo_v = self.escolha_momento.value, self.escolha_cortante.value
        if rotulo_m in self.momentos:
            if rotulo_v in self.cortantes:
                cortante, q = (rotulo_v, self.cortantes[rotulo_v]), self.cargas_cortantes[rotulo_v]
            else:
                cortante, q = None, None
            self.ao_escolher((rotulo_m, self.momentos[rotulo_m]), cortante, q)

    async def salvar_memoria(self, _=None) -> None:
        if self.resultado is not None:
            await salvar_texto("memoria_viga.txt",
                               memoria.memoria_viga_continua(self.resultado, self.historico.etapas))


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
    Entrada("fit", "φt - diâmetro do estribo", "cm"),
    Entrada("bitola", "Bitola das barras", "mm"),
]
ESTRIBOS = [
    Entrada("ca_estribo", "Aço do estribo CA", "kgf/mm²", "50"),
    Entrada("ramos", "Ramos do estribo", padrao="2"),
]
NOMES_MODELO = {"1": "Modelo I (45°)", "2": "Modelo II (30° a 45°)"}
FLECHA = [
    Entrada("psi2", "ψ2 (quase permanente)", "", "0,3"),
    Entrada("variavel", "Parcela variável da carga", "%", "0"),
    Entrada("idade_carga", "Idade ao receber a carga", "meses", "1"),
    Entrada("limite_flecha", "Flecha máxima: vão /", "", "250"),
    Entrada("porta_estribo", "A's porta-estribo (sem armadura dupla)", "cm²", "0"),
]
CAMPOS_FLEXAO = {campo.name for campo in fields(viga.DadosSecaoViga)}


class PaginaDimensionamento:
    """Dimensionamento da seção à flexão e à força cortante, com o detalhamento das barras e dos estribos."""

    def __init__(self):
        self.campos: dict[str, CampoNumero] = {}
        self.ultimo: tuple[viga.DadosSecaoViga, viga.ResultadoSecaoViga] | None = None
        # vão da análise cujo momento positivo está em Mk: só então a flecha é verificada
        self.analise_flecha: tuple[viga_continua.ResultadoViga, int] | None = None
        # rótulos dos esforços vindos da análise; None quando digitados à mão
        self.origem_mk: str | None = None
        self.origem_vk: str | None = None
        self.resultado = CartaoResultado(Memoria("Viga - dimensionamento da seção", "memoria_secao_viga.txt", refs.textos("nbr6118", "cortante", "vigas")))

        self.mk = CampoNumero(Entrada("mk", "Mk - em módulo", "kN·m"))
        self.mk.on_change = self._mk_alterado
        self.campos["mk"] = self.mk
        # Vk é opcional: vazio, os estribos não são dimensionados
        self.vk = CampoNumero(Entrada("vk", "Vk - em módulo (opcional)", "kN"))
        self.vk.on_change = self._vk_alterado
        self.modelo = ft.Dropdown(
            label="Modelo de cálculo", value="1", col=COLUNAS_CAMPO, on_select=self._modelo_alterado,
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_MODELO.items()],
        )
        self.theta = CampoNumero(Entrada("theta", "θ - inclinação das bielas", "°", "30"))
        self.chave_reducao = ft.Switch(
            label="Reduzir o cortante a d/2 da face do apoio (carga distribuída, apoio direto)",
            value=False, on_change=self._reducao_alterada, col=12,
        )
        self.reducao = {
            "largura": CampoNumero(Entrada("largura", "t - largura do apoio", "cm")),
            "q": CampoNumero(Entrada("q", "q junto ao apoio", "kN/m")),
        }
        self._modelo_alterado()
        self._reducao_alterada()
        self.campos_flecha = {e.nome: CampoNumero(e) for e in FLECHA}
        self.agregado = ft.Dropdown(
            label="Agregado graúdo", value="granito", col=COLUNAS_CAMPO,
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_AGREGADO.items()],
        )
        self.botao_autocad = ft.OutlinedButton(
            "Script do AutoCAD", icon=ft.Icons.ARCHITECTURE, on_click=self.gerar_autocad, disabled=True,
        )
        formulario = ft.Column(
            [
                secao("Esforços", [self.mk, self.vk]),
                secao("Seção", self._criar_campos(DADOS_SECAO)),
                secao("Materiais", self._criar_campos(MATERIAIS)),
                secao("Armadura", self._criar_campos(ARMADURA)),
                secao("Força cortante", [*self._criar_campos(ESTRIBOS), self.modelo, self.theta,
                                         self.chave_reducao, *self.reducao.values()]),
                secao("Flecha (momento positivo de um vão da análise)",
                      [*self.campos_flecha.values(), self.agregado]),
                ft.Row(
                    [ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular), self.botao_autocad],
                    wrap=True,
                ),
            ],
            spacing=20,
        )
        self.resultado.formulario = formulario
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

    # projeto salvo

    def _controles_salvos(self) -> dict[str, ft.Control]:
        return {**self.campos, "vk": self.vk, "modelo": self.modelo, "theta": self.theta,
                "reduzir": self.chave_reducao, **{f"reducao_{n}": c for n, c in self.reducao.items()},
                **{f"flecha_{n}": c for n, c in self.campos_flecha.items()}, "agregado": self.agregado}

    def exportar(self) -> dict:
        return {"campos": ler_controles(self._controles_salvos()),
                "origem_mk": self.origem_mk, "origem_vk": self.origem_vk}

    def importar(self, entradas: dict, analise: PaginaAnalise) -> None:
        """Preenche a página e refaz a ligação com a análise recalculada, se os esforços ainda forem os dela."""
        preencher_controles(self._controles_salvos(), entradas["campos"])
        self._modelo_alterado()
        self._reducao_alterada()
        origem = entradas.get("origem_mk")
        if origem in analise.momentos and formatar(abs(analise.momentos[origem])) == self.mk.value:
            self.usar_esforcos((origem, analise.momentos[origem]), analise=analise.resultado)
        origem = entradas.get("origem_vk")
        if origem in analise.cortantes and formatar(abs(analise.cortantes[origem])) == self.vk.value:
            self._usar_cortante(origem, analise.cortantes[origem])

    def _mk_alterado(self, _=None) -> None:
        self.origem_mk = None
        self.mk.error = None
        self.mk.helper = None
        self.analise_flecha = None  # Mk digitado à mão não tem vão para a flecha

    def _vk_alterado(self, _=None) -> None:
        self.origem_vk = None
        self.vk.error = None
        self.vk.helper = None

    def _modelo_alterado(self, _=None) -> None:
        self.theta.disabled = self.modelo.value != "2"
        self.theta.error = None

    def _reducao_alterada(self, _=None) -> None:
        for campo in self.reducao.values():
            campo.disabled = not self.chave_reducao.value
            campo.error = None

    def _usar_cortante(self, origem: str, valor: float) -> None:
        self.origem_vk = origem
        self.vk.value = formatar(abs(valor))
        self.vk.error = None
        self.vk.helper = f"da análise: {origem}"

    def usar_esforcos(
        self, momento: Esforco, cortante: Esforco | None = None, q: float | None = None,
        analise: viga_continua.ResultadoViga | None = None,
    ) -> None:
        """Preenche Mk (e Vk e a carga q da redução) com os esforços vindos da análise da viga.

        Com a análise e um momento positivo de vão ("Vão k (positivo)"), a flecha desse vão é verificada.
        """
        origem, valor = momento
        self.analise_flecha = None
        if analise is not None and origem.startswith("Vão ") and origem.endswith("(positivo)"):
            self.analise_flecha = (analise, int(origem.split()[1]) - 1)
        self.origem_mk = origem
        self.mk.value = formatar(abs(valor))
        self.mk.error = None
        self.mk.helper = f"da análise: {origem.split(' (')[0]}"
        if cortante is not None:
            self._usar_cortante(*cortante)
        if q is not None:
            self.reducao["q"].value = formatar(q)
            self.reducao["q"].error = None

    def calcular(self, _=None) -> None:
        valores = ler_campos(self.campos)
        vk_digitado = bool((self.vk.value or "").strip())
        vk = ler_campos({"vk": self.vk}) if vk_digitado else {}
        modelo = int(self.modelo.value or 1)
        theta = ler_campos({"theta": self.theta}) if vk and modelo == 2 else {}
        reducao = ler_campos(self.reducao) if vk and self.chave_reducao.value else {}
        flecha_lida = ler_campos(self.campos_flecha) if self.analise_flecha else {}
        if valores is None or None in (vk, theta, reducao, flecha_lida):
            self._falhou("Corrija os campos marcados.")
            return
        try:
            dados = viga.DadosSecaoViga(**{k: v for k, v in valores.items() if k in CAMPOS_FLEXAO})
            res = viga.dimensionar(dados)
            estribos = cisalhamento.dimensionar(
                vk["vk"], dados.fck, dados.base, res.d, valores["ca_estribo"], dados.fit, valores["ramos"], dados.c,
                modelo=modelo, theta=theta.get("theta", 45.0),
                reducao=cisalhamento.reducao_apoio(reducao["q"], reducao["largura"], res.d) if reducao else 0.0,
            ) if vk else None
            res_flecha, dados_flecha = self._flecha(dados, res, flecha_lida) if flecha_lida else (None, None)
        except (ValueError, ZeroDivisionError) as erro:
            self._falhou(str(erro))
            return

        self.ultimo = (dados, res)
        self.botao_autocad.disabled = False
        fl, dist = res.flexao, res.distribuicao
        self.resultado.mostrar([
            Linha("Flexão", ""),
            Linha("Md", res.md, "kN·m"),
            Linha("Altura útil d", res.d, "cm"),
            *([Linha("d com uma camada", f"{formatar(res.d_uma_camada)} cm (CG de {dist.n_camadas} camadas acima)")]
              if res.d < res.d_uma_camada else []),
            Linha("Linha neutra x", fl.x, "cm"),
            Linha("x/d", f"{formatar(fl.x_d)} - " + ("permitida" if fl.ductil else "não permitida"), alerta=not fl.ductil),
            *self._linhas_armadura_dupla(dados, res),
            Linha("Área de aço calculada", fl.as_calc, "cm²"),
            Linha("Área de aço mínima", fl.as_min, "cm²"),
            Linha("Área de aço adotada", fl.as_adotada, "cm²"),
            Linha("Número de barras", f"{dist.n_barras} φ {formatar(dados.bitola, 1)} mm"),
            Linha("ah - espaçamento horizontal", dist.ah, "cm", casas=2),
            Linha("av - espaçamento vertical", dist.av, "cm", casas=2),
            Linha("Barras em cada camada", str(dist.barras_por_camada)),
            Linha("Nº de camadas", str(dist.n_camadas)),
            Linha("Barras na última camada", str(dist.barras_ultima_camada)),
            Linha(self._titulo_cortante(estribos), ""),
            *self._linhas_estribos(dados, valores, estribos),
            *self._linhas_flecha(res_flecha),
        ], historico_secao(
            dados, res,
            (vk["vk"], valores["ca_estribo"], int(valores["ramos"]), estribos,
             (reducao["q"], reducao["largura"]) if reducao else None) if estribos else None,
            (res_flecha, dados_flecha, *self.analise_flecha) if res_flecha else None,
        ))

    def _flecha(
        self, dados: viga.DadosSecaoViga, res: viga.ResultadoSecaoViga, lidos: dict[str, float],
    ) -> tuple[flecha_viga.ResultadoFlechaViga, flecha_viga.DadosFlechaViga]:
        analise, vao = self.analise_flecha
        area = armadura.area_barra(dados.bitola)
        as_comp = res.n_barras_comp * area if res.flexao.armadura_dupla else lidos["porta_estribo"]
        dados_flecha = flecha_viga.DadosFlechaViga(
            fck=dados.fck, base=dados.base, altura=dados.altura, d=res.d,
            as_tracao=res.distribuicao.n_barras * area, as_comp=as_comp, d_linha=res.d_linha, ca=dados.ca,
            alfa_agregado=flecha.AGREGADOS[self.agregado.value], psi2=lidos["psi2"],
            fracao_variavel=lidos["variavel"] / 100, idade_carga=lidos["idade_carga"],
            limite_flecha=lidos["limite_flecha"],
        )
        return flecha_viga.verificar(analise, vao, dados_flecha), dados_flecha

    def _linhas_flecha(self, f: flecha_viga.ResultadoFlechaViga | None) -> list[Linha]:
        if f is None:
            return [Linha("Flecha", ""), Linha("Verificação", "dimensione o momento positivo de um vão da análise")]
        vao = self.analise_flecha[1] + 1
        linhas = [
            Linha(f"Flecha do vão {vao}", ""),
            Linha("Ma (quase permanente) / Mr", f"{formatar(f.ma, 2)} / {formatar(f.mr, 2)} kN·m"),
            Linha("Estádio", "II (fissurada, Branson)" if f.fissurada else "I (sem fissuras)"),
            Linha("(EI)eq", f"{f.rigidez:,.0f} kN·cm²".replace(",", ".")),
            Linha("Carga quase permanente", f.p_qp, "kN/m", casas=2),
            Linha("Flecha imediata ai", f.imediata, "cm", casas=2),
            Linha("Posição da flecha máxima", f.posicao, "m", casas=2),
            Linha("αf (flecha diferida)", f.fator_diferida, casas=3),
            Linha("Flecha total at", f.total, "cm", casas=2, alerta=not f.atende),
            Linha("Flecha máxima", f.limite, "cm", casas=2),
        ]
        if not f.atende:
            linhas.append(Linha("Atenção", "flecha acima do limite: aumente a altura ou use contraflecha", alerta=True))
        linhas += [Linha("Aviso", aviso, alerta=True) for aviso in f.avisos]
        return linhas

    @staticmethod
    def _linhas_armadura_dupla(dados: viga.DadosSecaoViga, res: viga.ResultadoSecaoViga) -> list[Linha]:
        fl = res.flexao
        linhas = []
        if fl.armadura_dupla:
            linhas += [
                Linha("Armadura dupla", f"Md > Mlim = {formatar(fl.momento_limite)} kN·m"),
                Linha("d'", res.d_linha, "cm"),
                Linha("σ's", fl.tensao_comp, "kN/cm²"),
                Linha("Área de aço comprimida A's", fl.as_comp, "cm²"),
                Linha("Barras comprimidas", f"{res.n_barras_comp} φ {formatar(dados.bitola, 1)} mm"),
            ]
        if not res.taxa_maxima_ok:
            linhas.append(Linha("As + A's", f"acima de 4% Ac ({formatar(res.as_max)} cm²): aumente a seção",
                                alerta=True))
        return linhas

    @staticmethod
    def _titulo_cortante(est: cisalhamento.ResultadoCisalhamento | None) -> str:
        if est is None or est.modelo == 1:
            return "Força cortante (Modelo I)"
        return f"Força cortante (Modelo II, θ = {formatar(est.theta, 1)}°)"

    @staticmethod
    def _linhas_estribos(
        dados: viga.DadosSecaoViga, valores: dict[str, float], est: cisalhamento.ResultadoCisalhamento | None,
    ) -> list[Linha]:
        if est is None:
            return [Linha("Estribos", "informe Vk para dimensionar")]
        linhas = [
            Linha("VSd", est.vsd, "kN"),
            Linha("VRd2 - bielas", f"{formatar(est.vrd2)} kN - " + ("ok" if est.bielas_ok else "esmagam"),
                  alerta=not est.bielas_ok),
        ]
        if not est.bielas_ok:
            return linhas + [Linha("Estribos", "aumente a seção ou o fck", alerta=True)]
        if est.reduzido:
            linhas.append(Linha("VSd reduzido (armadura)", est.vsd_armadura, "kN"))
        linhas += [
            Linha("Vc0" if est.modelo == 1 else "Vc1", est.vc, "kN"),
            Linha("VSd,mín", est.vsd_min, "kN"),
            Linha("Asw/s calculada", est.asw, "cm²/m"),
            Linha("Asw/s mínima", est.asw_min, "cm²/m"),
            Linha("Estribos", f"{int(valores['ramos'])} ramos φ {formatar(dados.fit * 10, 1)} mm "
                              f"c/ {formatar(est.espacamento, 0)} cm"),
            Linha("s máximo", est.s_max, "cm", casas=1),
            Linha("Distância entre ramos", f"{formatar(est.st, 1)} cm (máx. {formatar(est.st_max, 1)})",
                  alerta=not est.ramos_ok),
        ]
        if not est.diametro_ok:
            linhas.append(Linha("φt", "fora de 5 mm ≤ φt ≤ bw/10", alerta=True))
        return linhas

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
    chave = "viga"

    def __init__(self):
        self.dimensionamento = PaginaDimensionamento()
        self.analise = PaginaAnalise(self.dimensionar_esforcos)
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

    def exportar(self) -> dict:
        return {
            "analise": self.analise.exportar(),
            "dimensionamento": self.dimensionamento.exportar(),
            "calculado": {"analise": self.analise.resultado is not None,
                          "dimensionamento": self.dimensionamento.ultimo is not None},
        }

    def importar(self, entradas: dict) -> None:
        """Preenche uma tela nova com um projeto salvo e recalcula."""
        calculado = entradas.get("calculado") or {}
        self.analise.importar(entradas["analise"])
        if calculado.get("analise"):
            self.analise.calcular()
        self.dimensionamento.importar(entradas["dimensionamento"], self.analise)
        if calculado.get("dimensionamento"):
            self.dimensionamento.calcular()

    def dimensionar_esforcos(self, momento: Esforco, cortante: Esforco | None, q: float | None = None) -> None:
        self.dimensionamento.usar_esforcos(momento, cortante, q, self.analise.resultado)
        self.abas.selected_index = 1

