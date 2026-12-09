"""Tela da laje maciça: vãos, vínculos das bordas, planta e resultados."""
from __future__ import annotations

import flet as ft

from ..calculo import flecha, laje
from ..calculo.laje import SecaoArmada, Vinculo
from ..formatacao import formatar, ler_numero
from . import desenho_laje
from .componentes import COLUNAS_CAMPO, CampoNumero, CartaoResultado, Entrada, Linha, Memoria, ler_campos, secao
from .desenho import Desenho

GEOMETRIA = [
    Entrada("horizontal", "Vão horizontal", "m"),
    Entrada("vertical", "Vão vertical", "m"),
    Entrada("espessura", "Espessura h", "cm"),
]
MATERIAIS = [
    Entrada("c", "Cobrimento c", "cm"),
    Entrada("ca", "Aço CA", "kgf/mm²", "50"),
    Entrada("fck", "fck", "MPa"),
    Entrada("revestimento", "Revestimento e paredes", "kN/m²"),
    Entrada("acidental", "Carga acidental", "kN/m²"),
]
ARMADURA = [
    Entrada("bitola", "Bitola principal", "mm"),
    Entrada("bitola_sec", "Bitola de distribuição", "mm"),
]
FLECHA = [
    Entrada("psi2", "ψ2 (quase permanente)", "", "0,3"),
    Entrada("idade_carga", "Idade ao receber a carga", "meses", "1"),
    Entrada("limite_flecha", "Flecha máxima: vão /", "", "250"),
]
NOMES_AGREGADO = {"basalto": "Basalto", "granito": "Granito", "calcário": "Calcário", "arenito": "Arenito"}
NOMES_VINCULO = {Vinculo.APOIADA: "Apoiada", Vinculo.ENGASTADA: "Engastada", Vinculo.LIVRE: "Livre"}
COLUNAS_BORDA = {"xs": 6, "sm": 3}


def bordas_do_resultado(invertida: bool) -> dict[str, str]:
    """Nome da borda do desenho que corresponde a cada borda do cálculo (x1, x2, y1, y2).

    No cálculo lx é sempre o menor vão; quando o vão horizontal é o maior,
    as bordas x passam a ser a inferior e a superior.
    """
    if invertida:
        return {"x1": "inferior", "x2": "superior", "y1": "esquerda", "y2": "direita"}
    return {"x1": "esquerda", "x2": "direita", "y1": "inferior", "y2": "superior"}


class TelaLaje:
    titulo = "Laje"

    def __init__(self):
        self.campos: dict[str, CampoNumero] = {}
        self.resultado = CartaoResultado(Memoria("Laje maciça", "memoria_laje.txt", (
            "ABNT NBR 6118:2014 - Projeto de estruturas de concreto - Procedimento",
            "BASTOS, P. S. S. Lajes de concreto. Bauru: UNESP, 2005 (tabelas de Bares adaptadas por Pinheiro)",
        )))
        self.res: laje.ResultadoLaje | None = None
        self.reacoes_desenho: dict[str, float] | None = None
        self.vinculos = {
            borda: ft.Dropdown(
                label=f"Borda {borda}",
                value=Vinculo.APOIADA.value,
                options=[ft.DropdownOption(key=v.value, text=nome) for v, nome in NOMES_VINCULO.items()],
                on_select=self._entrada_alterada,
                col=COLUNAS_BORDA,
            )
            for borda in desenho_laje.BORDAS
        }
        geometria = self._criar_campos(GEOMETRIA)  # antes da planta, que lê os vãos
        for nome in ("horizontal", "vertical"):
            campo = self.campos[nome]
            campo.on_change = lambda _, c=campo: (c._limpar_erro(), self._entrada_alterada())
        self.planta = Desenho(230, self._desenhar_planta)
        self.agregado = ft.Dropdown(
            label="Agregado graúdo",
            value="granito",
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_AGREGADO.items()],
            col=COLUNAS_CAMPO,
        )

        formulario = ft.Column(
            [
                secao("Geometria", geometria),
                secao("Vínculos das bordas", list(self.vinculos.values())),
                self.planta,
                secao("Materiais e cargas", self._criar_campos(MATERIAIS)),
                secao("Armadura", self._criar_campos(ARMADURA)),
                secao("Flecha", [*self._criar_campos(FLECHA), self.agregado]),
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

    def bordas(self) -> dict[str, Vinculo]:
        return {borda: Vinculo(dropdown.value) for borda, dropdown in self.vinculos.items()}

    def _vao(self, nome: str) -> float:
        """Vão digitado para o desenho; 0 enquanto o campo estiver vazio ou inválido."""
        try:
            return ler_numero(self.campos[nome].value or "", nome)
        except ValueError:
            return 0.0

    def _desenhar_planta(self, largura: float, altura: float) -> list:
        centro = ""
        if self.res:
            if self.res.uma_direcao:
                centro = "uma direção"
            elif self.res.borda_livre is not None:
                centro = f"caso {self.res.tipo}"
            else:
                centro = f"tipo {self.res.tipo}"
        return desenho_laje.planta(
            self._vao("horizontal"), self._vao("vertical"), self.bordas(), largura, altura,
            reacoes=self.reacoes_desenho, centro=centro,
        )

    def _entrada_alterada(self, _=None) -> None:
        # o resultado mostrado deixa de valer para os novos vãos ou vínculos
        self.res, self.reacoes_desenho = None, None
        self.resultado.limpar()
        self.planta.atualizar()

    # cálculo

    def calcular(self, _=None) -> None:
        valores = ler_campos(self.campos)
        if valores is None:
            self._falhou("Corrija os campos marcados.")
            return
        bordas = self.bordas()
        horizontal, vertical = valores.pop("horizontal"), valores.pop("vertical")
        dados = laje.DadosLaje(
            lx=horizontal, ly=vertical, **valores, alfa_agregado=flecha.AGREGADOS[self.agregado.value],
            x1=bordas["esquerda"], x2=bordas["direita"], y1=bordas["inferior"], y2=bordas["superior"],
        )
        try:
            res = laje.dimensionar(dados)
        except (ValueError, ZeroDivisionError) as erro:
            self._falhou(str(erro))
            return

        invertida = horizontal > vertical
        nomes = bordas_do_resultado(invertida)
        self.res = res
        self.reacoes_desenho = {nomes[k]: v for k, v in res.reacoes.items()}
        self.planta.atualizar()
        self.resultado.mostrar(self._linhas(res, invertida, nomes))

    def _falhou(self, mensagem: str) -> None:
        self.res, self.reacoes_desenho = None, None
        self.planta.atualizar()
        self.resultado.mostrar_erro(mensagem)

    def _linhas(self, res: laje.ResultadoLaje, invertida: bool, nomes: dict[str, str]) -> list[Linha]:
        dir_x, dir_y = ("vertical", "horizontal") if invertida else ("horizontal", "vertical")
        b = res.borda_livre
        if res.uma_direcao:
            classificacao = f"Uma direção (λ = {formatar(res.lambda_, 2)})"
        elif b is not None:
            classificacao = f"Duas direções, borda livre, caso {res.tipo} (λ = {formatar(b.lambda_, 2)})"
        else:
            classificacao = f"Duas direções, tipo {res.tipo} (λ = {formatar(res.lambda_, 2)})"
        linhas = [
            Linha("Laje armada em", classificacao),
            Linha("Peso próprio", res.peso_proprio, "kN/m²", casas=2),
            Linha("Carga total p", res.p, "kN/m²", casas=2),
            Linha("Altura útil d", res.d, "cm", casas=2),
        ]
        if b is not None:
            linhas += self._linhas_borda_livre(b, nomes)
        secoes = [
            (f"Positivo, direção {dir_x} (lx)", res.positivo_x),
            (f"Positivo, direção {dir_y} (ly)", res.positivo_y),
            (f"Negativo, bordas {nomes['x1']}/{nomes['x2']}", res.negativo_x),
            (f"Negativo, bordas {nomes['y1']}/{nomes['y2']}", res.negativo_y),
        ]
        for nome, s in secoes:
            if s is not None:
                linhas += self._linhas_secao(nome, s)
        if res.distribuicao is not None:
            linhas.append(Linha("Armadura de distribuição", res.distribuicao.descricao(),
                                alerta=not res.distribuicao.permitido))
        for chave in ("x1", "x2", "y1", "y2"):
            linhas.append(Linha(f"Reação na borda {nomes[chave]}", res.reacoes[chave], "kN/m", casas=2))
        if res.flecha is not None:
            linhas += self._linhas_flecha(res.flecha)
        linhas += [Linha("Atenção", aviso, alerta=True) for aviso in res.avisos]
        return linhas

    @staticmethod
    def _linhas_borda_livre(b: laje.EsforcosBordaLivre, nomes: dict[str, str]) -> list[Linha]:
        """Momentos das tabelas de borda livre; x é a direção paralela à borda livre."""
        def par(m1: float, m2: float) -> str:
            return f"{formatar(m1, 2)} / {formatar(m2, 2)} kN·m/m"
        linhas = [
            Linha("Borda livre", f"{nomes[b.livre]} ({formatar(b.lx, 2)} m)"),
            Linha("λ = vão perpendicular / paralelo à borda livre", b.lambda_, casas=2),
            Linha("Mr (meio da borda livre) / Mx (centro)", par(b.mr, b.mx)),
            Linha("My (centro, perpendicular à borda livre)", b.my, "kN·m/m", casas=2),
        ]
        if b.xr or b.xx:
            linhas.append(Linha("Xr (ponta da borda livre) / Xx (lateral)", par(b.xr, b.xx)))
        if b.xy:
            linhas.append(Linha("Xy (borda oposta)", b.xy, "kN·m/m", casas=2))
        return linhas

    @staticmethod
    def _linhas_flecha(f: laje.ResultadoFlecha) -> list[Linha]:
        estadio = "II (fissurada)" if f.fissurada else "I (não fissurada)"
        linhas = [
            Linha("Flecha: Ma (rara) / Mr", f"{formatar(f.ma, 2)} / {formatar(f.mr, 2)} kN·m/m"),
            Linha("Flecha: estádio", estadio),
            Linha("Flecha: carga quase permanente", f.p_quase_permanente, "kN/m²", casas=2),
            Linha("Flecha imediata ai", f.imediata, "cm", casas=2),
            Linha("Flecha total at", f.total, "cm", casas=2, alerta=not f.atende),
            Linha("Flecha máxima", f.limite, "cm", casas=2),
        ]
        if not f.atende:
            linhas.append(Linha("Atenção", "Flecha acima do limite: aumente a espessura", alerta=True))
        return linhas

    @staticmethod
    def _linhas_secao(nome: str, s: SecaoArmada) -> list[Linha]:
        fl = s.flexao
        linhas = [
            Linha(f"{nome}: Mk", s.mk, "kN·m/m"),
            Linha(f"{nome}: As", fl.as_adotada, "cm²/m"),
            Linha(f"{nome}: barras", s.armadura.descricao(), alerta=not s.armadura.permitido),
        ]
        if not fl.ductil:
            linhas.insert(1, Linha(f"{nome}: x/d", f"{formatar(fl.x_d)} - não permitida", alerta=True))
        return linhas
