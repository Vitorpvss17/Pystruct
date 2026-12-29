"""Tela da laje maciça: vãos, vínculos das bordas, planta e resultados."""
from __future__ import annotations

import flet as ft

from .. import referencias as refs
from ..calculo import detalhamento_laje, flecha, laje
from ..calculo.laje import SecaoArmada, Vinculo
from ..export import autocad
from ..formatacao import formatar, ler_numero
from ..historico.laje import historico_laje
from . import desenho_laje
from .componentes import (COLUNAS_CAMPO, CampoNumero, CartaoResultado, Entrada, Linha, Memoria, ler_campos,
                          ler_controles, preencher_controles, salvar_texto, secao)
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
    Entrada("revestimento", "Revestimento e piso", "kN/m²"),
    Entrada("acidental", "Carga acidental", "kN/m²"),
]
ARMADURA = [
    Entrada("bitola", "Bitola principal", "mm"),
    Entrada("bitola_sec", "Bitola de distribuição", "mm"),
]
CARGAS_EXTRAS = [
    Entrada("carga_borda_livre", "Carga linear na borda livre (balanço)", "kN/m", "0"),
    Entrada("parede_peso_especifico", "Peso específico da parede", "kN/m³", "13"),
    Entrada("parede_espessura", "Espessura da parede", "cm", "13"),
    Entrada("parede_altura", "Altura da parede", "m", "2,8"),
    Entrada("parede_comprimento", "Comprimento da parede sobre a laje", "m", "0"),
]
NOMES_DIRECAO_PAREDE = {"menor": "Paralela ao menor vão", "maior": "Paralela ao maior vão"}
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
    chave = "laje"

    def __init__(self):
        self.campos: dict[str, CampoNumero] = {}
        self.resultado = CartaoResultado(Memoria("Laje maciça", "memoria_laje.txt", refs.textos("nbr6118", "nbr6120", "lajes")))
        self.res: laje.ResultadoLaje | None = None
        self.dados: laje.DadosLaje | None = None
        self.posicoes: list[detalhamento_laje.Posicao] = []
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

        self.direcao_parede = ft.Dropdown(
            label="Direção da parede",
            value="menor",
            options=[ft.DropdownOption(key=k, text=nome) for k, nome in NOMES_DIRECAO_PAREDE.items()],
            col=COLUNAS_CAMPO,
        )

        formulario = ft.Column(
            [
                secao("Geometria", geometria),
                secao("Vínculos das bordas", list(self.vinculos.values())),
                self.planta,
                secao("Materiais e cargas", self._criar_campos(MATERIAIS)),
                secao("Carga na borda do balanço e parede", [*self._criar_campos(CARGAS_EXTRAS), self.direcao_parede]),
                secao("Armadura", self._criar_campos(ARMADURA)),
                secao("Flecha", [*self._criar_campos(FLECHA), self.agregado]),
                ft.FilledButton("Calcular", icon=ft.Icons.CALCULATE, on_click=self.calcular),
            ],
            spacing=20,
        )
        self.resultado.formulario = formulario
        self.armacao = Desenho(360, self._desenhar_armacao)
        self.botao_autocad = ft.OutlinedButton("Script do AutoCAD (.scr)", icon=ft.Icons.ARCHITECTURE,
                                               on_click=self.gerar_autocad, disabled=True)
        self.cartao_armacao = ft.Card(ft.Container(
            ft.Column([ft.Text("Armação", theme_style=ft.TextThemeStyle.TITLE_MEDIUM), self.armacao,
                       self.botao_autocad]),
            padding=16,
        ), visible=False)
        self.raiz = ft.Column(
            [
                ft.Text(self.titulo, theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
                ft.ResponsiveRow(
                    [
                        ft.Container(formulario, col={"xs": 12, "md": 7}),
                        ft.Container(ft.Column([self.resultado, self.cartao_armacao], spacing=16),
                                     col={"xs": 12, "md": 5}),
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

    # projeto salvo

    def _controles_salvos(self) -> dict[str, ft.Control]:
        return {**self.campos, **{f"borda_{b}": d for b, d in self.vinculos.items()},
                "agregado": self.agregado, "direcao_parede": self.direcao_parede}

    def exportar(self) -> dict:
        return {"campos": ler_controles(self._controles_salvos()), "calculado": bool(self.resultado.linhas)}

    def importar(self, entradas: dict) -> None:
        """Preenche uma tela nova com um projeto salvo e recalcula."""
        preencher_controles(self._controles_salvos(), entradas["campos"])
        self._entrada_alterada()
        if entradas.get("calculado"):
            self.calcular()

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
        regiao = None
        if self.res is not None and self.res.regiao_parede is not None:
            # a faixa com parede atravessa o vão lx; horizontal quando lx é o vão horizontal
            invertida = self._vao("horizontal") > self._vao("vertical")
            nomes = bordas_do_resultado(invertida)
            r = self.res.regiao_parede
            regiao = (not invertida, r.largura, {nomes[k]: v for k, v in r.reacoes.items()})
        return desenho_laje.planta(
            self._vao("horizontal"), self._vao("vertical"), self.bordas(), largura, altura,
            reacoes=self.reacoes_desenho, centro=centro, regiao_parede=regiao,
        )

    def _desenhar_armacao(self, largura: float, altura: float) -> list:
        if self.dados is None or not self.posicoes:
            return []
        return desenho_laje.armacao(self.dados.lx * 100, self.dados.ly * 100, self.posicoes, largura, altura)

    def _sem_armacao(self) -> None:
        self.dados, self.posicoes = None, []
        self.botao_autocad.disabled = True
        self.cartao_armacao.visible = False
        self.armacao.atualizar()

    def _entrada_alterada(self, _=None) -> None:
        # o resultado mostrado deixa de valer para os novos vãos ou vínculos
        self.res, self.reacoes_desenho = None, None
        self.resultado.limpar()
        self._sem_armacao()
        self.planta.atualizar()

    # cálculo

    def calcular(self, _=None) -> None:
        valores = ler_campos(self.campos)
        if valores is None:
            self._falhou("Corrija os campos marcados.")
            return
        bordas = self.bordas()
        horizontal, vertical = valores.pop("horizontal"), valores.pop("vertical")
        parede = laje.Parede(
            peso_especifico=valores.pop("parede_peso_especifico"),
            espessura=valores.pop("parede_espessura") / 100,
            altura=valores.pop("parede_altura"),
            comprimento=valores.pop("parede_comprimento"),
            paralela_ao_menor_vao=self.direcao_parede.value == "menor",
        )
        dados = laje.DadosLaje(
            lx=horizontal, ly=vertical, **valores, alfa_agregado=flecha.AGREGADOS[self.agregado.value],
            parede=parede,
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
        linhas = self._linhas(res, invertida, nomes)
        try:
            self.posicoes = detalhamento_laje.detalhar(dados, res)
        except ValueError as erro:
            self.posicoes = []
            linhas.append(Linha("Atenção", f"Armação não detalhada: {erro}", alerta=True))
        self.dados = dados if self.posicoes else None
        linhas += self._linhas_quadro(self.posicoes)
        self.botao_autocad.disabled = not self.posicoes
        self.cartao_armacao.visible = bool(self.posicoes)
        self.armacao.atualizar()
        self.resultado.mostrar(linhas, historico_laje(dados, res, self.posicoes))

    @staticmethod
    def _linhas_quadro(posicoes: list[detalhamento_laje.Posicao]) -> list[Linha]:
        """Quadro de barras (Bastos, 2005, Tabela 7) e massa de aço por bitola."""
        if not posicoes:
            return []
        linhas = [Linha("Quadro de barras", "")]
        linhas += [Linha(f"N{p.numero}: {p.descricao}", p.rotulo.split(" - ", 1)[1]) for p in posicoes]
        massas = detalhamento_laje.massa_por_bitola(posicoes)
        linhas += [Linha(f"Aço ø{formatar(b, 1)} mm", m, "kg", casas=1) for b, m in massas.items()]
        linhas.append(Linha("Aço total", sum(massas.values()), "kg", casas=1))
        return linhas

    async def gerar_autocad(self, _=None) -> None:
        if self.dados is None or not self.posicoes:
            return
        script = autocad.script_armacao_laje(self.dados.lx * 100, self.dados.ly * 100, self.posicoes,
                                             detalhamento_laje.massa_por_bitola(self.posicoes))
        await salvar_texto("Laje.scr", script)

    def _falhou(self, mensagem: str) -> None:
        self.res, self.reacoes_desenho = None, None
        self._sem_armacao()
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
        r = res.regiao_parede
        linhas = [
            Linha("Laje armada em", classificacao),
            Linha("Peso próprio", res.peso_proprio, "kN/m²", casas=2),
        ]
        if res.g_parede and r is None:
            linhas.append(Linha("Carga da parede (em toda a área)", res.g_parede, "kN/m²", casas=2))
        linhas += [
            Linha("Carga total p", res.p, "kN/m²", casas=2),
            Linha("Altura útil d", res.d, "cm", casas=2),
        ]
        if r is not None:
            linhas.append(Linha("Região sem parede", ""))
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
        if r is not None:
            linhas += self._linhas_regiao_parede(r, res.g_parede, dir_x, nomes)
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

    @classmethod
    def _linhas_regiao_parede(
        cls, r: laje.RegiaoParede, g_parede: float, dir_x: str, nomes: dict[str, str],
    ) -> list[Linha]:
        """Faixa de largura 2/3·lx com a carga da parede (Bastos, 2005, Figura 12)."""
        linhas = [
            Linha("Região com parede", ""),
            Linha("Com parede: largura (2/3·lx)", r.largura, "m", casas=2),
            Linha("Com parede: carga da parede", g_parede, "kN/m²", casas=2),
            Linha("Com parede: carga total p", r.p, "kN/m²", casas=2),
        ]
        for nome, s in ((f"Com parede, positivo {dir_x}", r.positivo_x),
                        (f"Com parede, negativo {nomes['x1']}/{nomes['x2']}", r.negativo_x)):
            if s is not None:
                linhas += cls._linhas_secao(nome, s)
        if r.distribuicao is not None:
            linhas.append(Linha("Com parede: armadura de distribuição", r.distribuicao.descricao(),
                                alerta=not r.distribuicao.permitido))
        for chave in ("x1", "x2"):
            linhas.append(Linha(f"Com parede: reação na borda {nomes[chave]}", r.reacoes[chave], "kN/m", casas=2))
        if r.flecha is not None:
            linhas += [Linha(f"Com parede, {l.rotulo[0].lower()}{l.rotulo[1:]}" if l.rotulo != "Atenção" else l.rotulo,
                             l.valor, l.unidade, l.casas, l.alerta)
                       for l in cls._linhas_flecha(r.flecha)]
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
