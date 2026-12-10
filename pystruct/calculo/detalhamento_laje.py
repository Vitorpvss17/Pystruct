"""Detalhamento da armação de uma laje maciça: posições, comprimentos e quadro de barras.

Critérios de BASTOS, Lajes de Concreto (2005), item 3.12:

- positivas: barras retas de apoio a apoio, com o comprimento do vão efetivo
  (cobre os mínimos das Figuras 29 a 31);
- negativas sobre as bordas engastadas: barras retas que se estendem
  0,25·lx + lb,nec para cada lado do apoio (Figura 28, arranjo 1, Eq. 63), com
  ganchos verticais de altura h − 2c nas pontas; no balanço, a barra vai até
  a ponta e entra na laje vizinha o maior entre lx e 0,25·lx + lb,nec;
- lb pela Eq. 64 (NBR 6118, 9.4.2.4) com boa aderência; lb,nec com gancho
  (α1 = 0,7) e As,calc/As,ef (Eq. 58), não menor que 0,3·lb, 10φ e 10 cm (Eq. 59);
- quantidade = largura da faixa armada / espaçamento, arredondada para baixo
  (Figura 62: L2 com 606 cm c/ 12 → 50 barras).

Coordenadas em cm na planta da tela: origem no canto inferior esquerdo, x na
horizontal e y na vertical. O cálculo usa lx ≤ ly; quando o vão horizontal é
o maior, as direções do resultado são trocadas para o desenho.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import armadura, laje, materiais
from .laje import E, L

ETA1 = {25: 1.0, 50: 2.25, 60: 1.4}  # CA-25 liso, CA-50 nervurado, CA-60 entalhado
ALFA_GANCHO = 0.7
MASSA_ACO = 7850  # kg/m³
# nomes da planta para as direções e bordas do cálculo (lx ≤ ly)
NOMES = {"lx": "horizontal", "ly": "vertical", "x1": "esquerda", "x2": "direita", "y1": "inferior", "y2": "superior"}
NOMES_INVERTIDA = {"lx": "vertical", "ly": "horizontal", "x1": "inferior", "x2": "superior",
                   "y1": "esquerda", "y2": "direita"}


@dataclass
class Posicao:
    numero: int
    descricao: str
    bitola: float        # mm
    quantidade: int
    espacamento: float   # cm
    reto: float          # trecho reto (cm)
    gancho: float        # altura do gancho no início do trecho (cm), 0 sem ganchos
    trecho: tuple[float, float, float, float]  # barra representativa na planta (cm)
    gancho_fim: float | None = None  # gancho no fim do trecho, quando difere (lajes de alturas diferentes)

    @property
    def ganchos(self) -> tuple[float, float]:
        return self.gancho, self.gancho if self.gancho_fim is None else self.gancho_fim

    @property
    def comprimento(self) -> float:
        return self.reto + sum(self.ganchos)

    @property
    def negativa(self) -> bool:
        """Barra de cima (com ganchos), desenhada em vermelho."""
        return any(self.ganchos)

    @property
    def massa(self) -> float:
        """Massa total da posição (kg)."""
        return self.quantidade * self.comprimento / 100 * armadura.area_barra(self.bitola) / 1e4 * MASSA_ACO

    @property
    def rotulo(self) -> str:
        return (f"N{self.numero} - {self.quantidade} ø{_bitola(self.bitola)} c/{_numero(self.espacamento)} "
                f"C={_numero(self.comprimento, 0)}")


def _numero(valor: float, casas: int = 1) -> str:
    texto = f"{valor:.{casas}f}".replace(".", ",")
    return texto[:-2] if casas and texto.endswith(",0") else texto


def _bitola(mm: float) -> str:
    return _numero(mm, 1)


def comprimento_ancoragem(bitola_mm: float, fck: float, ca: float, boa_aderencia: bool = True) -> float:
    """lb = (φ/4)·fyd/fbd (cm), com fbd = η1·η2·η3·fctd e fctd = 0,21·fck^(2/3)/γc."""
    if ca not in ETA1:
        raise ValueError(f"Aço CA-{ca:g} sem coeficiente de aderência η1 (use 25, 50 ou 60)")
    fctd = 0.21 * fck ** (2 / 3) / materiais.GAMA_C / 10  # kN/cm²
    eta3 = 1.0 if bitola_mm < 32 else (132 - bitola_mm) / 100
    fbd = ETA1[int(ca)] * (1.0 if boa_aderencia else 0.7) * eta3 * fctd
    return bitola_mm / 10 / 4 * materiais.fyd(ca) / fbd


def ancoragem_necessaria(secao: laje.SecaoArmada, bitola_mm: float, fck: float, ca: float) -> float:
    """lb,nec com gancho (Eq. 58 e 59), em cm."""
    lb = comprimento_ancoragem(bitola_mm, fck, ca)
    as_ef = secao.armadura.n_barras * armadura.area_barra(bitola_mm)
    lb_nec = ALFA_GANCHO * lb * secao.flexao.as_adotada / as_ef
    return max(lb_nec, 0.3 * lb, bitola_mm, 10.0)  # 10φ = bitola em mm lida como cm


def detalhar(dados: laje.DadosLaje, res: laje.ResultadoLaje, bordas_negativas: set[str] | None = None) -> list[Posicao]:
    """Posições da armação da laje, numeradas na ordem positivas, distribuição e negativas.

    `bordas_negativas` limita as negativas às bordas da planta indicadas ("esquerda",
    "direita", "inferior", "superior"); None arma todas as bordas engastadas.
    """
    lx, ly = res.lx * 100, res.ly * 100
    invertida = dados.lx > dados.ly

    def planta(u1: float, v1: float, u2: float, v2: float) -> tuple[float, float, float, float]:
        # (u, v) do cálculo, ao longo de lx e ly, para (x, y) da planta
        return (v1, u1, v2, u2) if invertida else (u1, v1, u2, v2)

    nomes = NOMES_INVERTIDA if invertida else NOMES
    gancho = max(dados.espessura - 2 * dados.c, 0.0)
    posicoes: list[Posicao] = []

    def adicionar(descricao: str, secao_arm: armadura.ArmaduraLaje, bitola: float, largura: float,
                  reto: float, ganchos: float, trecho: tuple[float, float, float, float]) -> None:
        if not secao_arm.permitido:
            return
        quantidade = max(math.floor(largura / secao_arm.espacamento + 1e-9), 1)
        posicoes.append(Posicao(len(posicoes) + 1, descricao, bitola, quantidade, secao_arm.espacamento,
                                reto, ganchos, planta(*trecho)))

    regiao = res.regiao_parede
    largura_regiao = regiao.largura * 100 if regiao else 0.0
    # positivas na direção lx, distribuídas ao longo de ly
    if res.positivo_x is not None:
        v = 0.15 * ly if regiao else 0.3 * ly
        adicionar(f"Positiva, direção {nomes['lx']}", res.positivo_x.armadura, dados.bitola, ly - largura_regiao,
                  lx, 0.0, (0, v, lx, v))
    if regiao is not None and regiao.positivo_x is not None:
        adicionar("Positiva, região com parede", regiao.positivo_x.armadura, dados.bitola, largura_regiao,
                  lx, 0.0, (0, 0.45 * ly, lx, 0.45 * ly))
    if res.positivo_y is not None:
        adicionar(f"Positiva, direção {nomes['ly']}", res.positivo_y.armadura, dados.bitola, lx,
                  ly, 0.0, (0.3 * lx, 0, 0.3 * lx, ly))
    if res.distribuicao is not None:
        adicionar("Distribuição", res.distribuicao, dados.bitola_sec, lx, ly, 0.0, (0.3 * lx, 0, 0.3 * lx, ly))

    # negativas nas bordas engastadas
    bordas = {"x1": res.x1, "x2": res.x2, "y1": res.y1, "y2": res.y2}
    balanco = res.uma_direcao and L in (res.x1, res.x2)

    def extensao(secao: laje.SecaoArmada) -> float:
        return 0.25 * lx + ancoragem_necessaria(secao, dados.bitola, dados.fck, dados.ca)

    for nome, secao, regiao_secao in (("x", res.negativo_x, None), ("y", res.negativo_y, None),
                                       ("x", regiao.negativo_x if regiao else None, "parede")):
        if secao is None:
            continue
        for lado in (nome + "1", nome + "2"):
            if bordas[lado] != E or (bordas_negativas is not None and nomes[lado] not in bordas_negativas):
                continue
            ext = extensao(secao)
            if nome == "x":
                v = 0.55 * ly if regiao_secao else 0.88 * ly
                largura = largura_regiao if regiao_secao else ly - largura_regiao
                if balanco:  # vai até a ponta do balanço (menos o cobrimento) e entra na vizinha
                    apoio = max(lx, ext)
                    u1, u2 = (-apoio, lx - dados.c) if lado == "x1" else (dados.c, lx + apoio)
                else:
                    centro = 0 if lado == "x1" else lx
                    u1, u2 = centro - ext, centro + ext
                trecho = (u1, v, u2, v)
            else:
                largura = lx
                centro = 0 if lado == "y1" else ly
                u = 0.75 * lx
                u1, u2 = centro - ext, centro + ext
                trecho = (u, u1, u, u2)
            descricao = f"Negativa, borda {nomes[lado]}" + (" (região com parede)" if regiao_secao else "")
            reto = abs(u2 - u1)
            adicionar(descricao, secao.armadura, dados.bitola, largura, reto, gancho, trecho)
    return posicoes


@dataclass
class LinhaQuadro:
    """Linha do quadro de barras (Bastos, 2005, Tabela 7): posições de mesmo número somadas."""
    numero: int
    bitola: float
    quantidade: int
    comprimento: float  # unitário (cm)

    @property
    def total(self) -> float:
        """Comprimento total (m)."""
        return self.quantidade * self.comprimento / 100


def quadro_de_barras(posicoes: list[Posicao]) -> list[LinhaQuadro]:
    linhas: dict[int, LinhaQuadro] = {}
    for p in posicoes:
        if p.numero in linhas:
            linhas[p.numero].quantidade += p.quantidade
        else:
            linhas[p.numero] = LinhaQuadro(p.numero, p.bitola, p.quantidade, p.comprimento)
    return sorted(linhas.values(), key=lambda l: l.numero)


def massa_por_bitola(posicoes: list[Posicao]) -> dict[float, float]:
    """Massa de aço (kg) somada por bitola, em ordem crescente de bitola."""
    total: dict[float, float] = {}
    for p in posicoes:
        total[p.bitola] = total.get(p.bitola, 0.0) + p.massa
    return dict(sorted(total.items()))
