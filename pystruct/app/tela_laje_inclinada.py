"""Telas de rampa e escada: formulário e resultados em comum."""
from __future__ import annotations

import flet as ft

from .. import referencias as refs
from ..calculo import escada, rampa
from ..calculo.laje_inclinada import SecaoLaje
from ..formatacao import formatar
from ..historico import Etapa
from ..historico.inclinada import historico_escada, historico_rampa
from .componentes import (CampoNumero, CartaoResultado, Entrada, Linha, Memoria, ler_campos, ler_controles,
                          preencher_controles, secao)

ESPESSURA = [Entrada("espessura", "Espessura da laje", "cm")]
MATERIAIS = [
    Entrada("c", "Cobrimento c", "cm"),
    Entrada("ca", "Aço CA", "kgf/mm²", "50"),
    Entrada("fck", "fck", "MPa"),
    Entrada("rev", "Revestimento", "kN/m²"),
]
ARMADURA = [
    Entrada("bitola", "Bitola principal", "mm"),
    Entrada("bitola_sec", "Bitola secundária", "mm"),
]


class TelaLajeInclinada:
    """Monta a tela a partir das entradas; as subclasses definem geometria e cálculo."""

    titulo = ""
    chave = ""  # identifica a tela nos projetos salvos: não mude
    geometria: list[Entrada] = []
    referencias: tuple[str, ...] = refs.textos("nbr6118", "flexao2015")

    def __init__(self):
        self.campos: dict[str, CampoNumero] = {}
        self.resultado = CartaoResultado(
            Memoria(self.titulo, f"memoria_{self.titulo.lower()}.txt", self.referencias)
        )

        formulario = ft.Column(
            [
                secao("Geometria", self._criar_campos(self.geometria + ESPESSURA)),
                secao("Materiais e cargas", self._criar_campos(MATERIAIS) + self.controles_extras()),
                secao("Armadura", self._criar_campos(ARMADURA)),
                ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular),
            ],
            spacing=20,
        )
        self.resultado.formulario = formulario
        self.raiz = ft.Column(
            [
                ft.Text(self.titulo, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
                ft.ResponsiveRow(
                    [
                        ft.Container(formulario, col={"xs": 12, "md": 7}),
                        ft.Container(self.resultado, col={"xs": 12, "md": 5}),
                    ],
                    spacing=24,
                    run_spacing=24,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def _criar_campos(self, entradas: list[Entrada]) -> list[ft.Control]:
        novos = {e.nome: CampoNumero(e) for e in entradas}
        self.campos.update(novos)
        return list(novos.values())

    # projeto salvo

    def exportar(self) -> dict:
        return {"campos": ler_controles(self.controles_salvos()), "calculado": bool(self.resultado.linhas)}

    def importar(self, entradas: dict) -> None:
        """Preenche uma tela nova com um projeto salvo e recalcula."""
        preencher_controles(self.controles_salvos(), entradas["campos"])
        if entradas.get("calculado"):
            self.calcular()

    # pontos de extensão

    def controles_salvos(self) -> dict[str, ft.Control]:
        return dict(self.campos)

    def controles_extras(self) -> list[ft.Control]:
        """Controles de carga além do revestimento."""
        return []

    def valores_extras(self) -> dict:
        return {}

    def dimensionar(self, valores: dict) -> SecaoLaje:
        raise NotImplementedError

    def linhas_geometria(self, res: SecaoLaje) -> list[Linha]:
        return []

    def passo_a_passo(self, valores: dict, res: SecaoLaje) -> list[Etapa]:
        return []

    @staticmethod
    def linha_area_aco(res: SecaoLaje) -> Linha:
        fl = res.flexao
        governa = " (As,mín)" if fl.as_min > fl.as_calc else ""
        return Linha("Área de aço", f"{formatar(fl.as_adotada)} cm²/m{governa}")

    # cálculo

    def calcular(self, _=None) -> None:
        valores = ler_campos(self.campos)
        if valores is None:
            self.resultado.mostrar_erro("Corrija os campos marcados.")
            return
        valores = {**valores, **self.valores_extras()}
        try:
            res = self.dimensionar(valores)
        except (ValueError, ZeroDivisionError) as erro:
            self.resultado.mostrar_erro(str(erro))
            return

        fl = res.flexao
        self.resultado.mostrar([
            Linha("Inclinação α", res.alfa, "°", casas=2),
            *self.linhas_geometria(res),
            Linha("Md", res.md, "kN·m/m"),
            Linha("Altura útil d", res.d, "cm"),
            Linha("Linha neutra x", fl.x, "cm"),
            Linha("x/d", f"{formatar(fl.x_d)} - " + ("permitida" if fl.ductil else "não permitida"), alerta=not fl.ductil),
            self.linha_area_aco(res),
            Linha("Armadura principal", res.principal.descricao(), alerta=not res.principal.permitido),
            Linha("Armadura secundária", res.secundaria.descricao(), alerta=not res.secundaria.permitido),
        ], self.passo_a_passo(valores, res))


class TelaRampa(TelaLajeInclinada):
    titulo = "Rampa"
    chave = "rampa"
    geometria = [
        Entrada("v", "V - distância vertical", "m"),
        Entrada("h", "H - distância horizontal", "m"),
    ]

    def dimensionar(self, valores: dict) -> rampa.ResultadoRampa:
        return rampa.dimensionar(rampa.DadosRampa(**valores))

    def linhas_geometria(self, res: rampa.ResultadoRampa) -> list[Linha]:
        return [Linha("Espessura na vertical", res.altura_vertical, "cm")]

    def passo_a_passo(self, valores: dict, res: rampa.ResultadoRampa) -> list[Etapa]:
        return historico_rampa(rampa.DadosRampa(**valores), res)


class TelaEscada(TelaLajeInclinada):
    titulo = "Escada"
    chave = "escada"
    referencias = TelaLajeInclinada.referencias + refs.textos("melges")
    geometria = [
        Entrada("h", "H - vão horizontal", "m"),
        Entrada("espelho", "e - espelho", "cm"),
        Entrada("piso", "s - piso", "cm"),
    ]

    def controles_extras(self) -> list[ft.Control]:
        self.acesso = ft.Switch(label="Escada com acesso", value=True, col=12)
        return [self.acesso]

    def controles_salvos(self) -> dict[str, ft.Control]:
        return {**self.campos, "com_acesso": self.acesso}

    def valores_extras(self) -> dict:
        return {"com_acesso": bool(self.acesso.value)}

    def dimensionar(self, valores: dict) -> escada.ResultadoEscada:
        return escada.dimensionar(escada.DadosEscada(**valores))

    def linhas_geometria(self, res: escada.ResultadoEscada) -> list[Linha]:
        return [
            Linha("h1 - espessura na vertical", res.h1, "cm"),
            Linha("hm - espessura média", res.hm, "cm"),
        ]

    def passo_a_passo(self, valores: dict, res: escada.ResultadoEscada) -> list[Etapa]:
        return historico_escada(escada.DadosEscada(**valores), res)
