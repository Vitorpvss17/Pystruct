"""Pavimento com várias lajes maciças e compatibilização dos momentos negativos.

Cada laje é um retângulo na planta, dado pelo canto inferior esquerdo (x, y)
e pelos vãos horizontal (`DadosLaje.lx`) e vertical (`DadosLaje.ly`), com as
bordas na convenção da tela: x1 = esquerda, x2 = direita, y1 = inferior e
y2 = superior. Duas bordas são vizinhas quando são paralelas, estão a no
máximo `TOLERANCIA` uma da outra (a largura da viga entre elas) e têm um
trecho em comum.

Compatibilização (BASTOS, Lajes de Concreto, 2005, item 3.13, Eq. 66, e
NBR 6118, 14.7.6.2): no trecho comum de duas bordas engastadas,

    X = max(0,8·X maior, (X1 + X2)/2)

e o momento positivo de cada laje cresce de ΔX/2 para cada borda em que o seu
negativo diminuiu (Figura 37); os alívios são desprezados. Quando uma borda
tem várias vizinhas, vale o maior ΔX, a favor da segurança. Uma laje engastada
numa vizinha apoiada (o balanço L1 de Bastos na laje L2) mantém o seu negativo.
A armadura negativa de cada trecho usa a laje de menor altura útil.

Na laje armada em uma direção com parede, a faixa de 2/3·lx fica no meio da
laje e é compatibilizada só com as vizinhas que ela toca.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import flexao, laje
from .laje import E, FAIXA, FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES

TOLERANCIA = 0.30  # m: maior distância entre bordas vizinhas (largura da viga)
FATOR_MAIOR = 0.8  # X ≥ 0,8 do maior negativo
BORDAS = ("esquerda", "direita", "inferior", "superior")
ENTRADA = {"esquerda": "x1", "direita": "x2", "inferior": "y1", "superior": "y2"}
OPOSTA = {"esquerda": "direita", "direita": "esquerda", "inferior": "superior", "superior": "inferior"}
SEM_PAREDE, COM_PAREDE = "", "com parede"


@dataclass
class LajePavimento:
    nome: str
    x: float  # canto inferior esquerdo (m)
    y: float
    dados: laje.DadosLaje  # lx = vão horizontal, ly = vão vertical

    @property
    def retangulo(self) -> tuple[float, float, float, float]:
        return self.x, self.y, self.x + self.dados.lx, self.y + self.dados.ly


@dataclass
class Compatibilizacao:
    """Negativo no trecho comum de duas bordas vizinhas (kN·m/m, ≤ 0)."""
    laje_a: str
    borda_a: str  # borda da laje a: "esquerda", "direita", "inferior" ou "superior"
    regiao_a: str  # "" ou "com parede"
    laje_b: str
    borda_b: str
    regiao_b: str
    inicio: float  # trecho comum ao longo da borda (m, coordenada x ou y da planta)
    fim: float
    linha: float  # posição do eixo entre as duas bordas (m, coordenada y ou x da planta)
    xa: float
    xb: float
    x: float
    compatibilizado: bool  # False quando só uma das lajes é engastada
    secao: laje.SecaoArmada | None = None

    @property
    def meio(self) -> tuple[float, float]:
        """Ponto da planta no meio do trecho comum, sobre a viga."""
        centro = (self.inicio + self.fim) / 2
        if self.borda_a in ("esquerda", "direita"):
            return self.linha, centro
        return centro, self.linha


@dataclass
class LajeCompatibilizada:
    nome: str
    resultado: laje.ResultadoLaje
    # positivos característicos depois da compatibilização, na convenção do resultado (lx ≤ ly)
    mx: float
    my: float
    positivo_x: laje.SecaoArmada | None
    positivo_y: laje.SecaoArmada | None
    flecha: laje.ResultadoFlecha | None
    mx_parede: float = 0.0  # positivo da região com parede, na laje armada em uma direção
    positivo_parede: laje.SecaoArmada | None = None
    flecha_parede: laje.ResultadoFlecha | None = None
    invertida: bool = False  # o vão horizontal é o maior, então x do resultado é a vertical da planta

    def positivos_na_planta(self) -> list[tuple[str, float, laje.SecaoArmada | None]]:
        """(direção da planta, Mk, armadura) dos positivos horizontal e vertical."""
        x, y = (self.mx, self.positivo_x), (self.my, self.positivo_y)
        h, v = (y, x) if self.invertida else (x, y)
        return [("horizontal", *h), ("vertical", *v)]


@dataclass
class ResultadoPavimento:
    lajes: dict[str, LajeCompatibilizada]
    compatibilizacoes: list[Compatibilizacao]
    avisos: list[str] = field(default_factory=list)


def borda_no_resultado(dados: laje.DadosLaje, borda: str) -> str:
    """Nome da borda da planta no resultado do cálculo, que troca x e y quando lx > ly."""
    nome = ENTRADA[borda]
    if dados.lx <= dados.ly:
        return nome
    return ("y" if nome[0] == "x" else "x") + nome[1]


def _vinculo(lp: LajePavimento, borda: str) -> laje.Vinculo:
    return getattr(lp.dados, ENTRADA[borda])


def _negativo(lp: LajePavimento, res: laje.ResultadoLaje, borda: str, regiao: str) -> float:
    """Momento negativo característico (≤ 0) da laje na borda da planta."""
    if _vinculo(lp, borda) != E:
        return 0.0
    nome = borda_no_resultado(lp.dados, borda)
    if nome[0] == "x":
        return res.regiao_parede.mx_neg if regiao == COM_PAREDE else res.mx_neg
    return res.my_neg


def _linha_e_intervalo(lp: LajePavimento, borda: str) -> tuple[float, float, float]:
    """(posição da linha da borda, início, fim) na planta."""
    x0, y0, x1, y1 = lp.retangulo
    return {
        "esquerda": (x0, y0, y1), "direita": (x1, y0, y1),
        "inferior": (y0, x0, x1), "superior": (y1, x0, x1),
    }[borda]


def _trechos(lp: LajePavimento, res: laje.ResultadoLaje, borda: str) -> list[tuple[str, float, float]]:
    """Trechos (região, início, fim) da borda; a faixa com parede corta as bordas x do cálculo."""
    _, inicio, fim = _linha_e_intervalo(lp, borda)
    r = res.regiao_parede
    if r is None or borda_no_resultado(lp.dados, borda)[0] != "x":
        return [(SEM_PAREDE, inicio, fim)]
    meio = (inicio + fim) / 2
    a, b = meio - r.largura / 2, meio + r.largura / 2
    return [(SEM_PAREDE, inicio, a), (COM_PAREDE, a, b), (SEM_PAREDE, b, fim)]


def compatibilizar(xa: float, xb: float) -> float:
    """Negativo compatibilizado de duas lajes (Bastos, 2005, Eq. 66), com o sinal dos momentos."""
    maior = min(xa, xb)  # mais negativo
    return min(FATOR_MAIOR * maior, (xa + xb) / 2)


def _contatos(
    lajes: list[LajePavimento], resultados: dict[str, laje.ResultadoLaje],
) -> list[Compatibilizacao]:
    compat = []
    for i, a in enumerate(lajes):
        for b in lajes[i + 1:]:
            for borda_a in BORDAS:
                borda_b = OPOSTA[borda_a]
                pos_a, _, _ = _linha_e_intervalo(a, borda_a)
                pos_b, _, _ = _linha_e_intervalo(b, borda_b)
                if abs(pos_a - pos_b) > TOLERANCIA:
                    continue
                ea, eb = _vinculo(a, borda_a) == E, _vinculo(b, borda_b) == E
                if not (ea or eb):
                    continue
                ra, rb = resultados[a.nome], resultados[b.nome]
                for reg_a, ia, fa in _trechos(a, ra, borda_a):
                    for reg_b, ib, fb in _trechos(b, rb, borda_b):
                        inicio, fim = max(ia, ib), min(fa, fb)
                        if fim - inicio <= 0.01:
                            continue
                        xa, xb = _negativo(a, ra, borda_a, reg_a), _negativo(b, rb, borda_b, reg_b)
                        ambas = ea and eb
                        x = compatibilizar(xa, xb) if ambas else min(xa, xb)
                        compat.append(Compatibilizacao(
                            a.nome, borda_a, reg_a, b.nome, borda_b, reg_b, inicio, fim, (pos_a + pos_b) / 2,
                            xa, xb, x, ambas,
                        ))
    return compat


def _reducao(c: Compatibilizacao, nome: str, borda: str, regiao: str) -> float | None:
    """Quanto o negativo da laje diminuiu nesse trecho (≥ 0), ou None se o trecho não é dela."""
    if c.laje_a == nome and c.borda_a == borda and c.regiao_a == regiao:
        proprio = c.xa
    elif c.laje_b == nome and c.borda_b == borda and c.regiao_b == regiao:
        proprio = c.xb
    else:
        return None
    return max(abs(proprio) - abs(c.x), 0.0)


def _acrescimo(compat: list[Compatibilizacao], lp: LajePavimento, direcao: str, regiao: str) -> float:
    """Acréscimo do positivo na direção ("x" ou "y" do resultado): soma de ΔX/2 das duas bordas."""
    total = 0.0
    for borda in BORDAS:
        if borda_no_resultado(lp.dados, borda)[0] != direcao:
            continue
        reducoes = [r for c in compat if (r := _reducao(c, lp.nome, borda, regiao)) is not None]
        total += max(reducoes, default=0.0)
    return total / 2


def _as_min(dados: laje.DadosLaje) -> float:
    return flexao.area_aco_minima_secao(FAIXA, dados.espessura, dados.fck)


def _flecha(
    lp: LajePavimento, res: laje.ResultadoLaje, ma: float, secao: laje.SecaoArmada | None,
    original: laje.ResultadoFlecha | None, p: float,
) -> laje.ResultadoFlecha | None:
    """Flecha refeita com o positivo compatibilizado como Ma (Bastos, 2005, item 3.18.6.1)."""
    if original is None or ma <= 0:
        return original
    if original.alfa is not None:
        k = original.alfa / 1200
    else:
        k = laje.COEFICIENTES_FLECHA_FAIXA[res.x1, res.x2]
    return laje._flecha(lp.dados, res.d, res.lx, p, ma, secao, k, alfa=original.alfa)


def calcular(lajes: list[LajePavimento]) -> ResultadoPavimento:
    nomes = [lp.nome for lp in lajes]
    if len(set(nomes)) != len(nomes):
        raise ValueError("Há lajes com o mesmo nome")
    resultados = {}
    for lp in lajes:
        try:
            resultados[lp.nome] = laje.dimensionar(lp.dados)
        except ValueError as erro:
            raise ValueError(f"{lp.nome}: {erro}") from erro

    compat = _contatos(lajes, resultados)
    por_nome = {lp.nome: lp for lp in lajes}
    for c in compat:
        # armadura comum às duas lajes, com a de menor altura útil
        nome = min((c.laje_a, c.laje_b), key=lambda n: resultados[n].d)
        dados = por_nome[nome].dados
        c.secao = laje._armar(c.x, dados, resultados[nome].d, _as_min(dados))

    avisos = []
    saida = {}
    for lp in lajes:
        res = resultados[lp.nome]
        for borda in BORDAS:
            if _vinculo(lp, borda) == E and not any(
                (c.laje_a == lp.nome and c.borda_a == borda) or (c.laje_b == lp.nome and c.borda_b == borda)
                for c in compat
            ):
                avisos.append(f"{lp.nome}: borda {borda} engastada sem laje vizinha")
        as_min = _as_min(lp.dados)
        as_min_pos = as_min if res.uma_direcao else FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES * as_min
        mx = res.mx + (_acrescimo(compat, lp, "x", SEM_PAREDE) if res.mx > 0 else 0.0)
        my = res.my + (_acrescimo(compat, lp, "y", SEM_PAREDE) if res.my > 0 else 0.0)
        positivo_x = laje._armar(mx, lp.dados, res.d, as_min_pos) if mx != res.mx else res.positivo_x
        positivo_y = laje._armar(my, lp.dados, res.d, as_min_pos) if my != res.my else res.positivo_y
        ma, secao = (mx, positivo_x) if mx >= my else (my, positivo_y)
        flecha_ = res.flecha
        if res.borda_livre is None and (mx, my) != (res.mx, res.my):
            flecha_ = _flecha(lp, res, ma, secao, res.flecha, res.p)
        item = LajeCompatibilizada(lp.nome, res, mx, my, positivo_x, positivo_y, flecha_,
                                   invertida=lp.dados.lx > lp.dados.ly)
        r = res.regiao_parede
        if r is not None:
            item.mx_parede = r.mx + (_acrescimo(compat, lp, "x", COM_PAREDE) if r.mx > 0 else 0.0)
            item.positivo_parede = r.positivo_x
            item.flecha_parede = r.flecha
            if item.mx_parede != r.mx:
                item.positivo_parede = laje._armar(item.mx_parede, lp.dados, res.d, as_min)
                item.flecha_parede = _flecha(lp, res, item.mx_parede, item.positivo_parede, r.flecha, r.p)
        saida[lp.nome] = item
    return ResultadoPavimento(saida, compat, avisos)
