"""Tela do pavimento: várias lajes na planta e compatibilização dos momentos negativos."""
from __future__ import annotations

from collections.abc import Callable

import flet as ft

from .. import referencias as refs
from ..calculo import detalhamento_pavimento, flecha, laje, pavimento
from ..calculo.laje import Vinculo
from ..export import autocad
from ..formatacao import formatar
from ..historico.laje import historico_pavimento
from . import desenho_laje
from .componentes import (COLUNAS_CAMPO, CampoNumero, CartaoResultado, Entrada, Linha, Memoria, ler_campos,
                          ler_controles, preencher_controles, salvar_texto, secao)
from .desenho import Desenho
from .tela_laje import FLECHA, NOMES_AGREGADO, NOMES_DIRECAO_PAREDE, NOMES_VINCULO, TelaLaje

CAMPOS_LAJE = [
    Entrada("x", "x do canto inferior esquerdo", "m", "0"),
    Entrada("y", "y do canto inferior esquerdo", "m", "0"),
    Entrada("horizontal", "Vão horizontal", "m"),
    Entrada("vertical", "Vão vertical", "m"),
    Entrada("espessura", "Espessura h", "cm"),
    Entrada("revestimento", "Revestimento e piso", "kN/m²"),
    Entrada("acidental", "Carga acidental", "kN/m²"),
    Entrada("carga_borda_livre", "Carga na borda livre (balanço)", "kN/m", "0"),
    Entrada("parede_comprimento", "Comprimento de parede", "m", "0"),
]
MATERIAIS = [
    Entrada("c", "Cobrimento c", "cm"),
    Entrada("ca", "Aço CA", "kgf/mm²", "50"),
    Entrada("fck", "fck", "MPa"),
    Entrada("bitola", "Bitola principal", "mm"),
    Entrada("bitola_sec", "Bitola de distribuição", "mm"),
]
PAREDE = [
    Entrada("parede_peso_especifico", "Peso específico da parede", "kN/m³", "13"),
    Entrada("parede_espessura", "Espessura da parede", "cm", "13"),
    Entrada("parede_altura", "Altura da parede", "m", "2,8"),
]
COLUNAS_CAMPO_LAJE = {"xs": 6, "sm": 4, "lg": 3}
COLUNAS_BORDA = {"xs": 6, "sm": 3}
BORDAS = desenho_laje.BORDAS
REFERENCIAS = refs.textos("nbr6118", "nbr6120", "lajes")

# Bastos (2005), exemplo 3.18: eixos das vigas de 20 cm com as lajes recuadas 7 cm (vãos efetivos);
# (x, y, horizontal, vertical, h, revestimento, acidental, borda livre, parede, vínculos esq/dir/inf/sup).
# O revestimento completa a carga total da Tabela 17 (já com as paredes); só a L4 tem a parede à parte,
# porque é armada em uma direção e a parede forma uma região (Figura 55)
_A, _E, _L = "apoiada", "engastada", "livre"
EXEMPLO_BASTOS = [
    ("1,87", "14,07", "6", "1,63", "10", "1,66", "2", "2", "0", (_A, _A, _E, _L)),
    ("1,87", "8,07", "6,06", "5,86", "12", "1,37", "1,5", "0", "0", (_A, _E, _E, _A)),
    ("8,07", "8,07", "6,56", "5,86", "13", "1,83", "1,5", "0", "0", (_E, _A, _E, _A)),
    ("0,07", "0,07", "2,86", "7,86", "9", "1,16", "2", "0", "1,9", (_A, _E, _A, _A)),
    ("3,07", "3,07", "4,86", "4,86", "10", "2,9", "1,5", "0", "0", (_E, _E, _E, _E)),
    ("8,07", "3,07", "2,56", "4,86", "8", "2,74", "1,5", "0", "0", (_E, _E, _E, _E)),
    ("10,77", "3,07", "3,86", "4,86", "10", "2,13", "1,5", "0", "0", (_E, _A, _E, _E)),
    ("3,07", "0,07", "4,86", "2,86", "9", "2,13", "1,5", "0", "0", (_E, _E, _A, _E)),
    ("8,07", "0,07", "2,56", "2,86", "7", "4,86", "1,5", "0", "0", (_E, _E, _A, _E)),
    ("10,77", "0,07", "3,86", "2,86", "9", "1,16", "1,5", "0", "0", (_E, _A, _A, _E)),
]
EXEMPLO_COMUNS = dict(c="2", fck="25", bitola="8", bitola_sec="5", psi2="0,3")


class CamposLaje:
    """Cartão com os dados de uma laje do pavimento."""

    def __init__(self, numero: int, ao_mudar: Callable[[], None]):
        self.nome = f"L{numero}"
        self.ao_mudar = ao_mudar
        self.campos = {e.nome: CampoNumero(e) for e in CAMPOS_LAJE}
        for campo in self.campos.values():
            campo.col = COLUNAS_CAMPO_LAJE
            campo.on_change = lambda _, c=campo: (c._limpar_erro(), self.ao_mudar())
        self.vinculos = {
            borda: ft.Dropdown(
                label=f"Borda {borda}", value=Vinculo.APOIADA.value, col=COLUNAS_BORDA,
                options=[ft.DropdownOption(key=v.value, text=nome) for v, nome in NOMES_VINCULO.items()],
                on_select=lambda _: self.ao_mudar(),
            )
            for borda in BORDAS
        }
        self.direcao_parede = ft.Dropdown(
            label="Direção da parede", value="menor", col=COLUNAS_CAMPO_LAJE,
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_DIRECAO_PAREDE.items()],
        )
        self.raiz = ft.Card(ft.Container(
            ft.Column([
                ft.Text(self.nome, theme_style=ft.TextThemeStyle.TITLE_SMALL, color=ft.Colors.PRIMARY),
                ft.ResponsiveRow([*self.campos.values(), self.direcao_parede]),
                ft.ResponsiveRow(list(self.vinculos.values())),
            ]),
            padding=12,
        ))

    def bordas(self) -> dict[str, Vinculo]:
        return {borda: Vinculo(d.value) for borda, d in self.vinculos.items()}

    def controles_salvos(self) -> dict[str, ft.Control]:
        return {**self.campos, **{f"borda_{b}": d for b, d in self.vinculos.items()},
                "direcao_parede": self.direcao_parede}

    def retangulo(self) -> tuple[float, float, float, float]:
        """Retângulo digitado (m) para o desenho; vazio enquanto algum campo for inválido."""
        try:
            x, y, h, v = (float((self.campos[n].value or "").replace(",", "."))
                          for n in ("x", "y", "horizontal", "vertical"))
        except ValueError:
            return 0.0, 0.0, 0.0, 0.0
        return x, y, x + h, y + v

    def preencher(self, valores: tuple) -> None:
        *numeros, vinculos = valores
        for entrada, valor in zip(CAMPOS_LAJE, numeros):
            self.campos[entrada.nome].value = valor
        for borda, valor in zip(BORDAS, vinculos):
            self.vinculos[borda].value = valor


class TelaPavimento:
    titulo = "Pavimento"
    chave = "pavimento"

    def __init__(self):
        self.lajes: list[CamposLaje] = []
        self.res: pavimento.ResultadoPavimento | None = None
        self.entrada: list[pavimento.LajePavimento] = []
        self.armacao: detalhamento_pavimento.ArmacaoPavimento | None = None
        self.resultado = CartaoResultado(Memoria("Pavimento de lajes maciças", "memoria_pavimento.txt", REFERENCIAS))
        self.campos: dict[str, CampoNumero] = {}
        self.lista_lajes = ft.Column(spacing=12)
        self.botao_remover = ft.IconButton(ft.Icons.REMOVE, tooltip="Remover a última laje", on_click=self.remover_laje)
        self.planta = Desenho(460, self._desenhar_planta)
        self.agregado = ft.Dropdown(
            label="Agregado graúdo", value="granito", col=COLUNAS_CAMPO,
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_AGREGADO.items()],
        )
        formulario = ft.Column(
            [
                ft.Text(
                    "Cada laje é posicionada pelo canto inferior esquerdo. Bordas paralelas a até "
                    f"{formatar(pavimento.TOLERANCIA * 100, 0)} cm uma da outra (a viga entre elas) são vizinhas.",
                    color=ft.Colors.ON_SURFACE_VARIANT,
                ),
                ft.Row([
                    ft.Text("Lajes", theme_style=ft.TextThemeStyle.TITLE_MEDIUM, expand=True),
                    ft.TextButton("Exemplo de Bastos (2005)", icon=ft.Icons.MENU_BOOK, on_click=self.carregar_exemplo),
                    self.botao_remover,
                    ft.IconButton(ft.Icons.ADD, tooltip="Adicionar laje", on_click=self.adicionar_laje),
                ]),
                self.planta,
                self.lista_lajes,
                secao("Materiais e armadura", self._criar_campos(MATERIAIS)),
                secao("Parede", self._criar_campos(PAREDE)),
                secao("Flecha", [*self._criar_campos(FLECHA), self.agregado]),
                ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular),
            ],
            spacing=20,
        )
        self.resultado.formulario = formulario
        self.desenho_armacao = Desenho(640, self._desenhar_armacao)
        self.camada = ft.SegmentedButton(
            segments=[ft.Segment("positivas", label="Positivas"), ft.Segment("negativas", label="Negativas")],
            selected=["positivas"], on_change=self._camada_alterada,
        )
        self.botao_autocad = ft.OutlinedButton("Script do AutoCAD (.scr)", icon=ft.Icons.ARCHITECTURE,
                                               on_click=self.gerar_autocad, disabled=True)
        self.cartao_armacao = ft.Card(ft.Container(
            ft.Column([
                ft.Text("Armação do pavimento", theme_style=ft.TextThemeStyle.TITLE_MEDIUM),
                ft.Text("Positivas e negativas em plantas separadas, como nas pranchas (Bastos, 2005, Figuras 62 e 63).",
                        color=ft.Colors.ON_SURFACE_VARIANT),
                self.camada, self.desenho_armacao, self.botao_autocad,
            ]),
            padding=16,
        ), visible=False)
        self.raiz = ft.Column(
            [
                ft.Text(self.titulo, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
                ft.ResponsiveRow(
                    [
                        ft.Container(formulario, col={"xs": 12, "md": 7}),
                        ft.Container(self.resultado, col={"xs": 12, "md": 5}),
                        ft.Container(self.cartao_armacao, col=12),
                    ],
                    spacing=24,
                    run_spacing=24,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )
        self.adicionar_laje()

    def _criar_campos(self, entradas: list[Entrada]) -> list[ft.Control]:
        novos = {e.nome: CampoNumero(e) for e in entradas}
        self.campos.update(novos)
        return list(novos.values())

    # projeto salvo

    def exportar(self) -> dict:
        return {
            "campos": ler_controles({**self.campos, "agregado": self.agregado}),
            "lajes": [ler_controles(c.controles_salvos()) for c in self.lajes],
            "calculado": bool(self.resultado.linhas),
        }

    def importar(self, entradas: dict) -> None:
        """Preenche uma tela nova com um projeto salvo e recalcula."""
        preencher_controles({**self.campos, "agregado": self.agregado}, entradas["campos"])
        for i, valores in enumerate(entradas["lajes"]):
            if i:  # a tela nova já vem com a primeira
                self.adicionar_laje()
            preencher_controles(self.lajes[i].controles_salvos(), valores)
        self._entrada_alterada()
        if entradas.get("calculado"):
            self.calcular()

    # lista de lajes

    def adicionar_laje(self, _=None) -> None:
        nova = CamposLaje(len(self.lajes) + 1, self._entrada_alterada)
        self.lajes.append(nova)
        self.lista_lajes.controls.append(nova.raiz)
        self._entrada_alterada()

    def remover_laje(self, _=None) -> None:
        if len(self.lajes) > 1:
            self.lajes.pop()
            self.lista_lajes.controls.pop()
            self._entrada_alterada()

    def carregar_exemplo(self, _=None) -> None:
        while len(self.lajes) > 1:
            self.remover_laje()
        while len(self.lajes) < len(EXEMPLO_BASTOS):
            self.adicionar_laje()
        for campos, valores in zip(self.lajes, EXEMPLO_BASTOS):
            campos.preencher(valores)
        for nome, valor in EXEMPLO_COMUNS.items():
            self.campos[nome].value = valor
        self._entrada_alterada()

    def _entrada_alterada(self) -> None:
        self.res = None
        self.resultado.limpar()
        self._sem_armacao()
        self.botao_remover.disabled = len(self.lajes) <= 1
        self.planta.atualizar()

    # desenho

    def _desenhar_planta(self, largura: float, altura: float) -> list:
        lajes = [(c.nome, c.retangulo(), c.bordas()) for c in self.lajes]
        rotulos = []
        if self.res is not None:
            for c in self.res.compatibilizacoes:
                rotulos.append((*c.meio, formatar(abs(c.x), 2), 0))
            for campos in self.lajes:
                item = self.res.lajes[campos.nome]
                x0, y0, x1, y1 = campos.retangulo()
                positivos = [formatar(m, 2) for _, m, _ in item.positivos_na_planta() if m]
                if item.mx_parede:
                    positivos.append(f"{formatar(item.mx_parede, 2)} (parede)")
                if positivos:
                    rotulos.append(((x0 + x1) / 2, (y0 + y1) / 2, " / ".join(positivos), 14))
        return desenho_laje.planta_pavimento(lajes, largura, altura, rotulos)

    # cálculo

    def calcular(self, _=None) -> None:
        comuns = ler_campos(self.campos)
        por_laje = [ler_campos(c.campos) for c in self.lajes]
        if comuns is None or any(v is None for v in por_laje):
            self._falhou("Corrija os campos marcados.")
            return
        parede = {k: comuns.pop(k) for k in ("parede_peso_especifico", "parede_espessura", "parede_altura")}
        lajes = []
        for campos, valores in zip(self.lajes, por_laje):
            bordas = campos.bordas()
            dados = laje.DadosLaje(
                lx=valores["horizontal"], ly=valores["vertical"], espessura=valores["espessura"],
                revestimento=valores["revestimento"], acidental=valores["acidental"],
                carga_borda_livre=valores["carga_borda_livre"],
                parede=laje.Parede(
                    parede["parede_peso_especifico"], parede["parede_espessura"] / 100, parede["parede_altura"],
                    valores["parede_comprimento"], paralela_ao_menor_vao=campos.direcao_parede.value == "menor",
                ),
                **comuns, alfa_agregado=flecha.AGREGADOS[self.agregado.value],
                x1=bordas["esquerda"], x2=bordas["direita"], y1=bordas["inferior"], y2=bordas["superior"],
            )
            lajes.append(pavimento.LajePavimento(campos.nome, valores["x"], valores["y"], dados))
        self.entrada = lajes
        try:
            res = pavimento.calcular(lajes)
        except (ValueError, ZeroDivisionError) as erro:
            self._falhou(str(erro))
            return
        self.res = res
        self.planta.atualizar()
        linhas = self._linhas(res)
        try:
            self.armacao = detalhamento_pavimento.detalhar(lajes, res)
        except ValueError as erro:
            self.armacao = None
            linhas.append(Linha("Atenção", f"Armação não detalhada: {erro}", alerta=True))
        linhas += self._linhas_quadro(self.armacao)
        self.botao_autocad.disabled = self.armacao is None
        self.cartao_armacao.visible = self.armacao is not None
        self.desenho_armacao.atualizar()
        self.resultado.mostrar(linhas, historico_pavimento(lajes, res, self.armacao))

    def _sem_armacao(self) -> None:
        self.armacao = None
        self.botao_autocad.disabled = True
        self.cartao_armacao.visible = False
        self.desenho_armacao.atualizar()

    def _falhou(self, mensagem: str) -> None:
        self.res = None
        self._sem_armacao()
        self.planta.atualizar()
        self.resultado.mostrar_erro(mensagem)

    def _retangulos_cm(self) -> list[tuple[float, float, float, float]]:
        return [tuple(v * 100 for v in lp.retangulo) for lp in self.entrada]

    def _camada_alterada(self, e: ft.Event) -> None:
        if isinstance(e.data, list) and e.data:
            self.camada.selected = list(e.data)
        self.desenho_armacao.atualizar()

    def _desenhar_armacao(self, largura: float, altura: float) -> list:
        if self.armacao is None:
            return []
        negativas = "negativas" in (self.camada.selected or [])
        posicoes = [p for p in self.armacao.posicoes if p.negativa == negativas]
        return desenho_laje.armacao_pavimento(self._retangulos_cm(), posicoes, largura, altura)

    async def gerar_autocad(self, _=None) -> None:
        if self.armacao is None:
            return
        script = autocad.script_armacao_pavimento(self._retangulos_cm(), self.armacao.posicoes, self.armacao.massas)
        await salvar_texto("Pavimento.scr", script)

    @staticmethod
    def _linhas_quadro(armacao: detalhamento_pavimento.ArmacaoPavimento | None) -> list[Linha]:
        """Quadro de barras com as posições de mesmo número somadas (Bastos, 2005, Tabela 7)."""
        if armacao is None:
            return []
        linhas = [Linha("Quadro de barras", "")]
        linhas += [Linha(f"N{l.numero}", f"{l.quantidade} ø{formatar(l.bitola, 1)} C={formatar(l.comprimento, 0)} "
                                         f"({formatar(l.total, 2)} m)") for l in armacao.quadro]
        linhas += [Linha(f"Aço ø{formatar(b, 1)} mm", m, "kg", casas=1) for b, m in armacao.massas.items()]
        linhas.append(Linha("Aço total", sum(armacao.massas.values()), "kg", casas=1))
        return linhas

    def _linhas(self, res: pavimento.ResultadoPavimento) -> list[Linha]:
        linhas = [Linha("Negativos nas bordas comuns", "")]
        for c in res.compatibilizacoes:
            nome = f"{c.laje_a}/{c.laje_b}"
            regioes = [r for r in (c.regiao_a, c.regiao_b) if r]
            if regioes:
                nome += f" ({regioes[0]})"
            origem = "compatibilizado" if c.compatibilizado else "da laje engastada (vizinha não engastada)"
            linhas.append(Linha(f"{nome}: X {origem}", c.x, "kN·m/m", casas=2))
            if c.secao is not None:
                linhas += TelaLaje._linhas_secao(nome, c.secao)[1:]  # sem repetir o Mk
        for nome, item in res.lajes.items():
            linhas += self._linhas_laje(nome, item)
        linhas += [Linha("Atenção", aviso, alerta=True) for aviso in res.avisos]
        return linhas

    def _linhas_laje(self, nome: str, item: pavimento.LajeCompatibilizada) -> list[Linha]:
        r = item.resultado
        tipo = "uma direção" if r.uma_direcao else (f"caso {r.tipo}" if r.borda_livre else f"tipo {r.tipo}")
        linhas = [Linha(f"{nome} ({tipo})", "")]
        for direcao, _, s in item.positivos_na_planta():
            if s is not None:
                linhas += TelaLaje._linhas_secao(f"{nome}: positivo {direcao}", s)
        if item.positivo_parede is not None:
            linhas += TelaLaje._linhas_secao(f"{nome}: positivo com parede", item.positivo_parede)
        if r.distribuicao is not None:
            linhas.append(Linha(f"{nome}: distribuição", r.distribuicao.descricao(), alerta=not r.distribuicao.permitido))
        for f, rotulo in ((item.flecha, "flecha total at"), (item.flecha_parede, "flecha com parede")):
            if f is not None:
                linhas.append(Linha(f"{nome}: {rotulo} (máx. {formatar(f.limite, 2)})", f.total, "cm", casas=2,
                                    alerta=not f.atende))
        linhas += [Linha("Atenção", f"{nome}: {aviso}", alerta=True) for aviso in r.avisos]
        return linhas

