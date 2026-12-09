"""Laje maciça retangular com carga uniforme.

Convenção: lx é o menor vão e ly o maior (vãos efetivos, em m). As bordas
`x1` e `x2` são as duas bordas que limitam o vão lx (paralelas a ly); `y1` e
`y2` limitam o vão ly. Momentos (kN·m/m) e reações (kN/m) por metro de largura.

- λ = ly/lx > 2: laje armada em uma direção, calculada como faixa de 1 m no
  vão lx (BASTOS, Lajes de Concreto, 2005, item 3.8.1).
- λ ≤ 2: laje armada em duas direções, pelas tabelas de Bares (tipos 1 a 6,
  item 3.8.2), com interpolação linear em λ.
- λ ≤ 2 com uma borda livre: tabelas de Rocha/Hahn (item 3.17, Tabelas A-21 a
  A-27, ver `tabelas_borda_livre`). A armadura positiva paralela à borda livre
  é dimensionada para o maior entre Mr (na borda livre) e Mx (no centro), e a
  negativa nas laterais engastadas para o maior entre Xr e Xx. As tabelas não
  trazem a flecha de todos os casos, que fica sem verificação.

Carga linear na borda livre do balanço (2 kN/m da NBR 6120/80, item 2.2.1.5):
entra no dimensionamento da laje armada em uma direção em balanço, mas não na
flecha, como em Bastos (2005, item 3.18.6.2).

Paredes (item 3.4.5): na laje armada em duas direções o peso da parede é
distribuído em toda a área (Eq. 9); na armada em uma direção, com a parede
paralela ao vão principal, numa região de largura 2/3·lx junto a ela (Eq. 12),
calculada à parte da região sem parede (Figura 12, exemplo 3.18, laje L4).

Flecha (item 3.10): momento de fissuração e Ma com a combinação rara (g + q),
flecha com a quase permanente (g + ψ2·q), rigidez de Branson quando Ma > Mr,
flecha diferida pelo fator αf e limite l/250 (2·l no balanço).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from . import armadura, flecha, flexao, materiais
from . import tabelas_borda_livre
from .tabelas_bares import COEFICIENTES, LAMBDAS

LIMITE_UMA_DIRECAO = 2.0  # λ acima do qual a laje é armada em uma direção
FAIXA = 100.0  # cm
FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES = 0.67  # NBR 6118, tabela 19.1
FCK_MAX_FLECHA = 50  # MPa; acima disso fct,m e Eci têm outras expressões


class Vinculo(Enum):
    APOIADA = "apoiada"
    ENGASTADA = "engastada"
    LIVRE = "livre"


A, E, L = Vinculo.APOIADA, Vinculo.ENGASTADA, Vinculo.LIVRE

# número de bordas engastadas (em x, em y) → tipo de laje das tabelas de Bares
TIPOS_BARES = {
    (0, 0): "1", (0, 1): "2A", (1, 0): "2B", (1, 1): "3", (0, 2): "4A",
    (2, 0): "4B", (1, 2): "5A", (2, 1): "5B", (2, 2): "6",
}

# flecha imediata da faixa de 1 m: ai = k·p·l⁴/EI (BASTOS, 2005, figuras 17 a 19)
COEFICIENTES_FLECHA_FAIXA = {
    (A, A): 5 / 384, (A, E): 1 / 185, (E, A): 1 / 185, (E, E): 1 / 384, (E, L): 1 / 8, (L, E): 1 / 8,
}


@dataclass
class Parede:
    """Parede apoiada sobre a laje."""
    peso_especifico: float  # kN/m³ (13 para bloco cerâmico furado, NBR 6120)
    espessura: float        # m, espessura final com revestimento
    altura: float           # m
    comprimento: float      # m, comprimento sobre a laje
    paralela_ao_menor_vao: bool = True  # na laje armada em uma direção, paralela ao vão principal lx

    @property
    def peso(self) -> float:
        """Peso total da parede (kN)."""
        return self.peso_especifico * self.espessura * self.altura * self.comprimento


@dataclass
class DadosLaje:
    lx: float          # vão (m)
    ly: float          # vão (m)
    espessura: float   # h (cm)
    c: float           # cobrimento (cm)
    fck: float         # MPa
    ca: float          # kgf/mm²
    revestimento: float  # carga permanente além do peso próprio (kN/m²)
    acidental: float   # kN/m²
    bitola: float      # mm
    bitola_sec: float  # mm
    psi2: float = 0.3  # fator da combinação quase permanente (0,3 residencial; 0,4 comercial)
    idade_carga: float = 1.0  # t0: idade (meses) em que a carga de longa duração começa a atuar
    alfa_agregado: float = 1.0  # αE do módulo de elasticidade (1,0 para granito)
    limite_flecha: float = 250  # flecha total máxima = vão/limite_flecha
    x1: Vinculo = A
    x2: Vinculo = A
    y1: Vinculo = A
    y2: Vinculo = A
    carga_borda_livre: float = 0.0  # kN/m na extremidade do balanço (NBR 6120/80: 2 kN/m)
    parede: Parede | None = None


@dataclass
class EsforcosFaixa:
    """Momentos característicos (kN·m/m) e reações (kN/m) de uma faixa de 1 m."""
    positivo: float
    negativo_1: float  # momento na borda 1 (≤ 0)
    negativo_2: float  # momento na borda 2 (≤ 0)
    reacao_1: float
    reacao_2: float


def esforcos_faixa(
    p: float, vao: float, borda_1: Vinculo, borda_2: Vinculo, carga_ponta: float = 0.0,
) -> EsforcosFaixa:
    """Esforços de uma faixa de 1 m com carga uniforme p (kN/m²) e vão em m.

    `carga_ponta` (kN/m) é a carga linear na extremidade livre do balanço.
    """
    if carga_ponta:
        if L not in (borda_1, borda_2):
            raise ValueError("A carga linear na borda livre só se aplica à laje em balanço")
        esf = esforcos_faixa(p, vao, borda_1, borda_2)
        pl = carga_ponta * vao
        if borda_1 == E:
            return EsforcosFaixa(0.0, esf.negativo_1 - pl, 0.0, esf.reacao_1 + carga_ponta, 0.0)
        return EsforcosFaixa(0.0, 0.0, esf.negativo_2 - pl, 0.0, esf.reacao_2 + carga_ponta)
    pl, pl2 = p * vao, p * vao ** 2
    match borda_1, borda_2:
        case (Vinculo.APOIADA, Vinculo.APOIADA):
            return EsforcosFaixa(pl2 / 8, 0.0, 0.0, pl / 2, pl / 2)
        case (Vinculo.APOIADA, Vinculo.ENGASTADA):
            return EsforcosFaixa(9 * pl2 / 128, 0.0, -pl2 / 8, 3 * pl / 8, 5 * pl / 8)
        case (Vinculo.ENGASTADA, Vinculo.APOIADA):
            return EsforcosFaixa(9 * pl2 / 128, -pl2 / 8, 0.0, 5 * pl / 8, 3 * pl / 8)
        case (Vinculo.ENGASTADA, Vinculo.ENGASTADA):
            return EsforcosFaixa(pl2 / 24, -pl2 / 12, -pl2 / 12, pl / 2, pl / 2)
        case (Vinculo.ENGASTADA, Vinculo.LIVRE):
            return EsforcosFaixa(0.0, -pl2 / 2, 0.0, pl, 0.0)
        case (Vinculo.LIVRE, Vinculo.ENGASTADA):
            return EsforcosFaixa(0.0, 0.0, -pl2 / 2, 0.0, pl)
    raise ValueError("Vinculação instável: a faixa precisa de um engaste ou de dois apoios")


def tipo_bares(x1: Vinculo, x2: Vinculo, y1: Vinculo, y2: Vinculo) -> str:
    """Tipo da laje nas tabelas de Bares (1 a 6) conforme as bordas engastadas."""
    if L in (x1, x2, y1, y2):
        raise ValueError("Laje com borda livre: use as tabelas de borda livre (esforcos_borda_livre)")
    return TIPOS_BARES[((x1, x2).count(E), (y1, y2).count(E))]


def coeficiente(tipo: str, nome: str, lambda_: float) -> float:
    """Coeficiente da tabela de Bares interpolado linearmente em λ (1 ≤ λ ≤ 2)."""
    valores = COEFICIENTES[tipo][nome]
    if not LAMBDAS[0] <= lambda_ <= LAMBDAS[-1]:
        raise ValueError(f"λ = {lambda_:.2f} fora das tabelas de Bares (1,00 a 2,00)")
    i = min(int((lambda_ - LAMBDAS[0]) / 0.05 + 1e-9), len(LAMBDAS) - 2)
    t = (lambda_ - LAMBDAS[i]) / (LAMBDAS[i + 1] - LAMBDAS[i])
    return valores[i] + t * (valores[i + 1] - valores[i])


@dataclass
class SecaoArmada:
    mk: float  # momento característico (kN·m/m, com sinal)
    md: float  # momento de cálculo (kN·m/m, em módulo)
    as_min: float  # cm²/m
    flexao: flexao.ResultadoFlexao
    armadura: armadura.ArmaduraLaje


@dataclass
class ResultadoFlecha:
    p_rara: float  # kN/m², para Ma
    p_quase_permanente: float  # kN/m², para a flecha
    ecs: float  # kN/cm²
    mr: float  # momento de fissuração (kN·m/m)
    ma: float  # momento na seção crítica com a combinação rara (kN·m/m, em módulo)
    rigidez: float  # EI por metro de largura (kN·cm²)
    alfa: float | None  # α das tabelas de Bares; None na laje armada em uma direção
    imediata: float  # cm
    fator_diferida: float  # αf
    vao: float  # vão usado no limite (cm); o dobro do comprimento no balanço
    limite: float  # cm

    @property
    def fissurada(self) -> bool:
        return self.ma > self.mr

    @property
    def total(self) -> float:
        return self.imediata * (1 + self.fator_diferida)

    @property
    def atende(self) -> bool:
        return self.total <= self.limite


@dataclass
class EsforcosBordaLivre:
    """Esforços da laje com uma borda livre na convenção das tabelas (kN·m/m).

    Aqui lx é o vão paralelo à borda livre e ly o perpendicular; x é a direção
    paralela à borda livre. Negativos valem 0 onde a borda não é engastada.
    """
    caso: str        # A-21 a A-26
    livre: str       # borda livre: "x1", "x2", "y1" ou "y2"
    lx: float        # m
    ly: float        # m
    lambda_: float   # ly/lx
    mr: float        # positivo no meio da borda livre, direção x
    mx: float        # positivo no centro, direção x
    my: float        # positivo no centro, direção y
    xr: float        # negativo na ponta da borda livre, junto à lateral engastada
    xx: float        # negativo no meio da lateral engastada
    xy: float        # negativo no meio da borda oposta engastada


@dataclass
class RegiaoParede:
    """Região com carga de parede da laje armada em uma direção (largura 2/3·lx)."""
    largura: float  # m
    p: float        # carga total da região (kN/m²)
    mx: float
    mx_neg: float
    reacoes: dict[str, float]  # kN/m nas bordas x1 e x2, ao longo da largura da região
    positivo_x: SecaoArmada | None
    negativo_x: SecaoArmada | None
    distribuicao: armadura.ArmaduraLaje | None
    flecha: ResultadoFlecha | None


@dataclass
class ResultadoLaje:
    lx: float
    ly: float
    x1: Vinculo
    x2: Vinculo
    y1: Vinculo
    y2: Vinculo
    lambda_: float
    tipo: str            # "uma direção" ou o tipo de Bares (1 a 6)
    peso_proprio: float  # kN/m²
    p: float             # carga total característica (kN/m²)
    d: float             # cm
    # momentos característicos (kN·m/m): positivos e negativos nas bordas engastadas
    mx: float
    my: float
    mx_neg: float
    my_neg: float
    reacoes: dict[str, float]  # kN/m em cada borda: "x1", "x2", "y1", "y2"
    positivo_x: SecaoArmada | None
    positivo_y: SecaoArmada | None
    negativo_x: SecaoArmada | None
    negativo_y: SecaoArmada | None
    distribuicao: armadura.ArmaduraLaje | None = None  # só na laje armada em uma direção
    flecha: ResultadoFlecha | None = None
    avisos: list[str] = field(default_factory=list)
    borda_livre: EsforcosBordaLivre | None = None
    g_parede: float = 0.0  # kN/m²: em toda a laje (duas direções) ou só na região com parede
    regiao_parede: RegiaoParede | None = None

    @property
    def uma_direcao(self) -> bool:
        return self.lambda_ > LIMITE_UMA_DIRECAO


OPOSTA = {"x1": "x2", "x2": "x1", "y1": "y2", "y2": "y1"}


def coeficiente_borda_livre(tabela: dict[str, dict[str, tuple]], caso: str, nome: str, lambda_: float) -> float:
    """Coeficiente das tabelas de laje com borda livre interpolado linearmente em λ."""
    lambdas = tabelas_borda_livre.LAMBDAS
    if not lambdas[-1] <= lambda_ <= lambdas[0]:
        raise ValueError(
            f"λ = {lambda_:.2f} fora das tabelas de laje com borda livre ({lambdas[-1]:.2f} a {lambdas[0]:.2f}), "
            "com λ = vão perpendicular à borda livre / vão paralelo a ela"
        )
    valores = tabela[caso][nome]
    for i in range(len(lambdas) - 1):
        alto, baixo = lambdas[i], lambdas[i + 1]
        if baixo <= lambda_ <= alto:
            t = (lambda_ - baixo) / (alto - baixo)
            return valores[i + 1] + t * (valores[i] - valores[i + 1])
    raise AssertionError("inalcançável")


def caso_borda_livre(bordas: dict[str, Vinculo]) -> tuple[str, str]:
    """(caso A-21 a A-26, borda livre) para uma laje com exatamente uma borda livre."""
    livres = [nome for nome, v in bordas.items() if v == L]
    if len(livres) != 1:
        raise ValueError("Laje armada em duas direções com mais de uma borda livre não é aceita")
    livre = livres[0]
    laterais = ("y1", "y2") if livre in ("x1", "x2") else ("x1", "x2")
    chave = (bordas[OPOSTA[livre]] == E, sum(bordas[b] == E for b in laterais))
    return tabelas_borda_livre.CASOS[chave], livre


def esforcos_borda_livre(p: float, lx: float, ly: float, bordas: dict[str, Vinculo]) -> tuple[EsforcosBordaLivre, dict[str, float]]:
    """Esforços (kN·m/m) e reações (kN/m, por borda) da laje com uma borda livre.

    lx, ly e as bordas na convenção do módulo (x1 e x2 limitam lx).
    """
    caso, livre = caso_borda_livre(bordas)
    # vãos das tabelas: a borda livre x1/x2 tem o comprimento de ly
    paralelo, perpendicular = (ly, lx) if livre in ("x1", "x2") else (lx, ly)
    lambda_ = perpendicular / paralelo
    tab_m, tab_r = tabelas_borda_livre.MOMENTOS, tabelas_borda_livre.REACOES

    def momento(nome: str) -> float:
        if nome not in tab_m[caso]:
            return 0.0
        return p * paralelo * perpendicular / coeficiente_borda_livre(tab_m, caso, nome, lambda_)

    esf = EsforcosBordaLivre(
        caso=caso, livre=livre, lx=paralelo, ly=perpendicular, lambda_=lambda_,
        mr=momento("mr"), mx=momento("mx"), my=momento("my"),
        xr=-momento("nr"), xx=-momento("nx"), xy=-momento("ny"),
    )

    def nu(nome: str) -> float:
        return coeficiente_borda_livre(tab_r, caso, nome, lambda_)

    laterais = ("y1", "y2") if livre in ("x1", "x2") else ("x1", "x2")
    reacoes = {livre: 0.0, OPOSTA[livre]: p * perpendicular * nu("vy")}
    for b in laterais:
        nome = "vx"
        if "vx1" in tab_r[caso]:  # uma lateral engastada (vx1) e a outra apoiada (vx2)
            nome = "vx1" if bordas[b] == E else "vx2"
        reacoes[b] = p * paralelo * nu(nome)
    return esf, reacoes


def _armar(mk: float, dados: DadosLaje, d: float, as_min: float) -> SecaoArmada | None:
    """Dimensiona um momento característico; None quando ele é nulo."""
    if mk == 0:
        return None
    md = materiais.GAMA_F * abs(mk)
    res = flexao.dimensionar(md, dados.fck, dados.ca, d, FAIXA, as_min)
    return SecaoArmada(
        mk, md, as_min, res,
        armadura.armadura_principal_laje(res.as_adotada, dados.bitola, dados.espessura, ajustar_espacamento=True),
    )


def _flecha(
    dados: DadosLaje, d: float, lx: float, p: float, ma: float, secao: SecaoArmada | None,
    k: float, alfa: float | None = None, balanco: bool = False,
) -> ResultadoFlecha:
    """Flecha da laje; `ma` é o momento crítico com a carga p (kN·m/m) e `secao` a sua armadura.

    k é o coeficiente da flecha imediata da faixa (ai = k·p·l⁴/EI, com p por metro
    de largura); nas lajes armadas em duas direções k = α/1200 (BASTOS, 2005, eq. 41).
    """
    # com uma só ação variável a combinação rara é g + q, a própria carga p dos momentos
    p_rara, p_qp = p, p - (1 - dados.psi2) * dados.acidental
    ecs = flecha.modulo_secante(dados.fck, dados.alfa_agregado)
    ic = flecha.inercia_bruta(FAIXA, dados.espessura)
    mr = flecha.momento_fissuracao(dados.fck, FAIXA, dados.espessura, dados.ca == flecha.CA_BARRAS_LISAS)
    ma = abs(ma) * 100  # kN·cm
    iii = ic
    if ma > mr and secao is not None:
        as_ = secao.armadura.n_barras * armadura.area_barra(dados.bitola)
        iii = flecha.inercia_estadio_ii(as_, d, FAIXA, flecha.ES / ecs)
    rigidez = flecha.rigidez_equivalente(ecs, ic, iii, mr, ma)
    l_cm = lx * 100
    vao = 2 * l_cm if balanco else l_cm
    return ResultadoFlecha(
        p_rara=p_rara,
        p_quase_permanente=p_qp,
        ecs=ecs,
        mr=mr / 100,
        ma=ma / 100,
        rigidez=rigidez,
        alfa=alfa,
        imediata=k * p_qp / 100 * l_cm ** 4 / rigidez,  # p em kN/cm na faixa de 1 m
        fator_diferida=flecha.fator_flecha_diferida(dados.idade_carga),
        vao=vao,
        limite=vao / dados.limite_flecha,
    )


@dataclass
class _Faixa:
    esforcos: EsforcosFaixa
    mx_neg: float
    positivo: SecaoArmada | None
    negativo: SecaoArmada | None
    distribuicao: armadura.ArmaduraLaje | None
    flecha: ResultadoFlecha


def _faixa(dados: DadosLaje, p: float, lx: float, x1: Vinculo, x2: Vinculo, d: float, as_min: float) -> _Faixa:
    """Dimensionamento da faixa de 1 m da laje armada em uma direção com a carga p (kN/m²)."""
    esf = esforcos_faixa(p, lx, x1, x2, dados.carga_borda_livre)
    positivo = _armar(esf.positivo, dados, d, as_min)
    distribuicao = None
    if positivo:
        distribuicao = armadura.armadura_secundaria_laje(
            positivo.flexao.as_adotada, as_min, dados.bitola_sec, ajustar_espacamento=True
        )
    mx_neg = min(esf.negativo_1, esf.negativo_2)
    negativo = _armar(mx_neg, dados, d, as_min)
    balanco = esf.positivo == 0
    if balanco:  # a flecha não leva a carga linear da ponta (Bastos, 2005, item 3.18.6.2)
        sem_ponta = esforcos_faixa(p, lx, x1, x2)
        ma, secao = min(sem_ponta.negativo_1, sem_ponta.negativo_2), negativo
    else:
        ma, secao = esf.positivo, positivo
    flecha_ = _flecha(dados, d, lx, p, ma, secao, COEFICIENTES_FLECHA_FAIXA[x1, x2], balanco=balanco)
    return _Faixa(esf, mx_neg, positivo, negativo, distribuicao, flecha_)


def _orientar(dados: DadosLaje) -> tuple[float, float, Vinculo, Vinculo, Vinculo, Vinculo]:
    """Garante lx ≤ ly, trocando também as bordas quando os vãos vêm invertidos."""
    if dados.lx <= dados.ly:
        return dados.lx, dados.ly, dados.x1, dados.x2, dados.y1, dados.y2
    return dados.ly, dados.lx, dados.y1, dados.y2, dados.x1, dados.x2


def dimensionar(dados: DadosLaje) -> ResultadoLaje:
    if min(dados.lx, dados.ly) <= 0:
        raise ValueError("Os vãos da laje devem ser maiores que zero")
    lx, ly, x1, x2, y1, y2 = _orientar(dados)
    lambda_ = ly / lx

    pp = dados.espessura / 100 * materiais.PESO_ESPECIFICO_CONCRETO
    p = pp + dados.revestimento + dados.acidental
    d = dados.espessura - dados.c - dados.bitola / 10 / 2
    if d <= 0:
        raise ValueError("A altura útil d deve ser positiva; confira espessura e cobrimento")
    if not 0 <= dados.psi2 <= 1:
        raise ValueError("ψ2 deve estar entre 0 e 1")
    if dados.limite_flecha <= 0:
        raise ValueError("O limite da flecha (vão/limite) deve ser maior que zero")
    as_min = flexao.area_aco_minima_secao(FAIXA, dados.espessura, dados.fck)
    comum = dict(lx=lx, ly=ly, x1=x1, x2=x2, y1=y1, y2=y2, lambda_=lambda_, peso_proprio=pp, p=p, d=d)
    avisos = []
    if dados.fck > FCK_MAX_FLECHA:
        avisos.append("A flecha usa as expressões de fct,m e Ecs para fck ≤ 50 MPa")

    parede = dados.parede
    if dados.carga_borda_livre < 0:
        raise ValueError("A carga linear na borda livre não pode ser negativa")
    if parede is not None and min(parede.peso_especifico, parede.espessura, parede.altura, parede.comprimento) < 0:
        raise ValueError("Os dados da parede não podem ser negativos")
    if parede is not None and parede.peso == 0:
        parede = None

    if lambda_ > LIMITE_UMA_DIRECAO:
        faixa = _faixa(dados, p, lx, x1, x2, d, as_min)
        regiao, g_parede = None, 0.0
        if parede is not None:
            if not parede.paralela_ao_menor_vao:
                raise ValueError(
                    "Parede perpendicular ao vão principal da laje armada em uma direção: "
                    "a carga é concentrada na faixa (Bastos, 2005, Figura 13) e ainda não é calculada"
                )
            g_parede = 3 * parede.peso / (2 * lx ** 2)  # Eq. 12: peso na faixa de largura 2/3·lx
            p_parede = p + g_parede
            fr = _faixa(dados, p_parede, lx, x1, x2, d, as_min)
            regiao = RegiaoParede(
                largura=2 / 3 * lx, p=p_parede, mx=fr.esforcos.positivo, mx_neg=fr.mx_neg,
                reacoes={"x1": fr.esforcos.reacao_1, "x2": fr.esforcos.reacao_2},
                positivo_x=fr.positivo, negativo_x=fr.negativo, distribuicao=fr.distribuicao, flecha=fr.flecha,
            )
            if 2 / 3 * lx > ly:
                avisos.append("A região com parede (2/3·lx) é mais larga que a laje")
        if dados.carga_borda_livre:
            avisos.append("A carga linear na borda livre entra no dimensionamento, não na flecha (Bastos, 2005)")
        return ResultadoLaje(
            **comum,
            tipo="uma direção",
            mx=faixa.esforcos.positivo, my=0.0, mx_neg=faixa.mx_neg, my_neg=0.0,
            # nas bordas y a carga é desprezada na laje armada em uma direção
            reacoes={"x1": faixa.esforcos.reacao_1, "x2": faixa.esforcos.reacao_2, "y1": 0.0, "y2": 0.0},
            positivo_x=faixa.positivo,
            positivo_y=None,
            negativo_x=faixa.negativo,
            negativo_y=None,
            distribuicao=faixa.distribuicao,
            flecha=faixa.flecha,
            avisos=avisos,
            g_parede=g_parede,
            regiao_parede=regiao,
        )

    if dados.carga_borda_livre:
        raise ValueError("A carga linear na borda livre só é calculada na laje em balanço armada em uma direção")
    g_parede = parede.peso / (lx * ly) if parede is not None else 0.0  # Eq. 9: em toda a área
    p += g_parede
    comum["p"] = p

    if L in (x1, x2, y1, y2):
        res = _dimensionar_borda_livre(dados, comum, p, d, as_min, avisos)
        res.g_parede = g_parede
        return res

    tipo = tipo_bares(x1, x2, y1, y2)
    tabela = COEFICIENTES[tipo]

    def momento(nome: str) -> float:
        return coeficiente(tipo, nome, lambda_) * p * lx ** 2 / 100 if nome in tabela else 0.0

    def reacao(borda: Vinculo, nome: str) -> float:
        nome = f"{nome}_neg" if borda == E else nome
        return coeficiente(tipo, nome, lambda_) * p * lx / 10

    mx, my = momento("mx"), momento("my")
    mx_neg, my_neg = -momento("mx_neg"), -momento("my_neg")
    as_min_pos = FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES * as_min
    positivo_x, positivo_y = _armar(mx, dados, d, as_min_pos), _armar(my, dados, d, as_min_pos)
    alfa = coeficiente(tipo, "alfa", lambda_)
    # seção crítica: o maior momento positivo (sem a compatibilização com as lajes vizinhas)
    ma, secao = (mx, positivo_x) if mx >= my else (my, positivo_y)
    if tipo == "2A" and 1.75 <= lambda_ <= 1.85:
        avisos.append("µx do tipo 2A entre λ = 1,75 e 1,85 parece ter erro de impressão na fonte")
    if tipo == "5A" and 1.20 < lambda_ < 1.30:
        avisos.append("µ'x do tipo 5A em λ = 1,25 parece ter erro de impressão na fonte")
    return ResultadoLaje(
        **comum,
        tipo=tipo,
        mx=mx, my=my, mx_neg=mx_neg, my_neg=my_neg,
        reacoes={"x1": reacao(x1, "vx"), "x2": reacao(x2, "vx"), "y1": reacao(y1, "vy"), "y2": reacao(y2, "vy")},
        positivo_x=positivo_x,
        positivo_y=positivo_y,
        negativo_x=_armar(mx_neg, dados, d, as_min),
        negativo_y=_armar(my_neg, dados, d, as_min),
        flecha=_flecha(dados, d, lx, p, ma, secao, alfa / 1200, alfa=alfa),
        avisos=avisos,
        g_parede=g_parede,
    )


# trechos com prováveis erros de impressão nas tabelas de borda livre (ver tabelas_borda_livre)
SUSPEITOS_BORDA_LIVRE = [
    ("A-21", 0.3, 0.5, "mx do caso A-21 em λ = 0,4"),
    ("A-21", 1.3, 1.5, "νy do caso A-21 em λ = 1,4"),
    ("A-26", 1.3, 1.5, "mr do caso A-26 em λ = 1,4"),
]


def _dimensionar_borda_livre(
    dados: DadosLaje, comum: dict, p: float, d: float, as_min: float, avisos: list[str],
) -> ResultadoLaje:
    bordas = {"x1": comum["x1"], "x2": comum["x2"], "y1": comum["y1"], "y2": comum["y2"]}
    esf, reacoes = esforcos_borda_livre(p, comum["lx"], comum["ly"], bordas)
    paralelo = max(esf.mr, esf.mx)    # direção paralela à borda livre
    negativo_par = min(esf.xr, esf.xx)
    # direção x do módulo é paralela à borda livre quando ela é uma borda y
    if esf.livre in ("y1", "y2"):
        mx, my, mx_neg, my_neg = paralelo, esf.my, negativo_par, esf.xy
    else:
        mx, my, mx_neg, my_neg = esf.my, paralelo, esf.xy, negativo_par
    as_min_pos = FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES * as_min
    avisos.append("Flecha não verificada: as tabelas de laje com borda livre não a trazem para todos os casos")
    avisos.append("Borda livre: reforçar com armadura em forma de estribo (Bastos, 2005, Figura 44)")
    if esf.caso in ("A-21", "A-22", "A-23"):
        avisos.append("Cantos com momento volvente: dispor armadura de canto (Bastos, 2005, Figuras 42 e 43)")
    for caso, baixo, alto, texto in SUSPEITOS_BORDA_LIVRE:
        if esf.caso == caso and baixo < esf.lambda_ < alto:
            avisos.append(f"{texto} parece ter erro de impressão na fonte")
    return ResultadoLaje(
        **comum,
        tipo=esf.caso,
        mx=mx, my=my, mx_neg=mx_neg, my_neg=my_neg,
        reacoes=reacoes,
        positivo_x=_armar(mx, dados, d, as_min_pos),
        positivo_y=_armar(my, dados, d, as_min_pos),
        negativo_x=_armar(mx_neg, dados, d, as_min),
        negativo_y=_armar(my_neg, dados, d, as_min),
        flecha=None,
        avisos=avisos,
        borda_livre=esf,
    )
