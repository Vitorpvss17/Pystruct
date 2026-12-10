"""Histórico da laje maciça e do pavimento de lajes."""
from __future__ import annotations

from ..calculo import (armadura, detalhamento_laje, detalhamento_pavimento, flexao, laje, materiais, pavimento,
                       tabelas_borda_livre)
from ..calculo.laje import A, E, FAIXA, FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES, L, SecaoArmada, Vinculo
from ..calculo.tabelas_bares import COEFICIENTES
from .base import Etapa, Passo, eq, milhar, n, prefixar
from .comum import (passo_md, passo_as_min, passos_armadura_laje, passos_armadura_secundaria, passos_flecha_diferida,
                    passos_flecha_total, passos_flexao, passos_materiais, passos_rigidez)

NOME_VINCULO = {A: "apoiada", E: "engastada", L: "livre"}


def _nomes(dados: laje.DadosLaje) -> dict[str, str]:
    """Nomes da planta para lx, ly e as bordas do cálculo."""
    return detalhamento_laje.NOMES_INVERTIDA if dados.lx > dados.ly else detalhamento_laje.NOMES


def _passos_secao(s: SecaoArmada, dados: laje.DadosLaje, d: float) -> list[Passo]:
    return [
        passo_md(s.mk, "kN·m/m"),
        *passos_flexao(s.md, d, FAIXA, s.flexao),
        *passos_armadura_laje(s.flexao.as_adotada, dados.bitola, dados.espessura, s.armadura, ajustar=True),
    ]


def _passos_faixa(p: float, lx: float, x1: Vinculo, x2: Vinculo, carga_ponta: float, nomes: dict[str, str],
                  rotulo_p: str = "p") -> list[Passo]:
    """Momentos e reações da faixa de 1 m (ver `laje.esforcos_faixa`)."""
    esf = laje.esforcos_faixa(p, lx, x1, x2)
    pl, pl2 = f"{n(p, 3)} · {n(lx, 2)}", f"{n(p, 3)} · {n(lx, 2)}²"
    r1, r2 = f"R {nomes['x1']}", f"R {nomes['x2']}"
    nota = f"faixa {NOME_VINCULO[x1]}-{NOME_VINCULO[x2]} com carga uniforme {rotulo_p} (Bastos, 2005, 3.8.1)"
    match x1, x2:
        case (Vinculo.APOIADA, Vinculo.APOIADA):
            passos = [eq("Momento positivo", "Mx", f"{rotulo_p} · lx² / 8", f"{pl2} / 8", esf.positivo, "kN·m/m", 3,
                         nota=nota),
                      eq("Reações", "R", f"{rotulo_p} · lx / 2", f"{pl} / 2", esf.reacao_1, "kN/m", 3)]
        case (Vinculo.ENGASTADA, Vinculo.ENGASTADA):
            passos = [eq("Momento positivo", "Mx", f"{rotulo_p} · lx² / 24", f"{pl2} / 24", esf.positivo, "kN·m/m", 3,
                         nota=nota),
                      eq("Momento negativo nos engastes", "X", f"−{rotulo_p} · lx² / 12", f"−{pl2} / 12",
                         esf.negativo_1, "kN·m/m", 3),
                      eq("Reações", "R", f"{rotulo_p} · lx / 2", f"{pl} / 2", esf.reacao_1, "kN/m", 3)]
        case (Vinculo.APOIADA, Vinculo.ENGASTADA) | (Vinculo.ENGASTADA, Vinculo.APOIADA):
            engaste_1 = x1 == E
            passos = [eq("Momento positivo", "Mx", f"9 · {rotulo_p} · lx² / 128", f"9 · {pl2} / 128", esf.positivo,
                         "kN·m/m", 3, nota=nota),
                      eq("Momento negativo no engaste", "X", f"−{rotulo_p} · lx² / 8", f"−{pl2} / 8",
                         min(esf.negativo_1, esf.negativo_2), "kN·m/m", 3),
                      eq("Reação no engaste", r1 if engaste_1 else r2, f"5 · {rotulo_p} · lx / 8", f"5 · {pl} / 8",
                         max(esf.reacao_1, esf.reacao_2), "kN/m", 3),
                      eq("Reação no apoio", r2 if engaste_1 else r1, f"3 · {rotulo_p} · lx / 8", f"3 · {pl} / 8",
                         min(esf.reacao_1, esf.reacao_2), "kN/m", 3)]
        case _:  # balanço
            passos = [eq("Momento negativo no engaste (balanço)", "X", f"−{rotulo_p} · l² / 2", f"−{pl2} / 2",
                         min(esf.negativo_1, esf.negativo_2), "kN·m/m", 3, nota=nota),
                      eq("Reação no engaste", "R", f"{rotulo_p} · l", pl, max(esf.reacao_1, esf.reacao_2), "kN/m", 3)]
    if carga_ponta:
        com = laje.esforcos_faixa(p, lx, x1, x2, carga_ponta)
        passos += [
            eq("Negativo com a carga linear na ponta do balanço", "X", "X − P · l",
               f"{n(min(esf.negativo_1, esf.negativo_2), 3)} − {n(carga_ponta, 2)} · {n(lx, 2)}",
               min(com.negativo_1, com.negativo_2), "kN·m/m", 3, nota="NBR 6120/80, 2.2.1.5"),
            eq("Reação com a carga linear na ponta", "R", "R + P",
               f"{n(max(esf.reacao_1, esf.reacao_2), 3)} + {n(carga_ponta, 2)}",
               max(com.reacao_1, com.reacao_2), "kN/m", 3),
        ]
    return passos


def _passos_bares(res: laje.ResultadoLaje, nomes: dict[str, str]) -> list[Passo]:
    tipo, lam, p, lx = res.tipo, res.lambda_, res.p, res.lx
    tabela = COEFICIENTES[tipo]
    passos = [Passo(
        "Coeficientes das tabelas de Bares",
        "M = µ · p · lx² / 100 ; R = ν · p · lx / 10",
        f"tipo {tipo}, interpolados em λ = {n(lam, 3)}",
        nota="Bastos (2005), tabelas A-1 a A-6 (Bares, adaptadas por Pinheiro)",
    )]
    momentos = (("mx", "Mx", "positivo na direção lx", res.mx), ("my", "My", "positivo na direção ly", res.my),
                ("mx_neg", "X'x", f"negativo nas bordas {nomes['x1']}/{nomes['x2']}", res.mx_neg),
                ("my_neg", "X'y", f"negativo nas bordas {nomes['y1']}/{nomes['y2']}", res.my_neg))
    for chave, simbolo, descricao, valor in momentos:
        if chave not in tabela:
            continue
        mu = laje.coeficiente(tipo, chave, lam)
        sinal = "−" if valor < 0 else ""
        letra = {"mx": "µx", "my": "µy", "mx_neg": "µ'x", "my_neg": "µ'y"}[chave]
        passos.append(eq(f"Momento {descricao}", simbolo, f"{sinal}{letra} · p · lx² / 100",
                         f"{sinal}{n(mu, 3)} · {n(p, 3)} · {n(lx, 2)}² / 100", valor, "kN·m/m", 3))
    bordas = {"x1": res.x1, "x2": res.x2, "y1": res.y1, "y2": res.y2}
    for borda, vinc in bordas.items():
        nome = ("vx" if borda[0] == "x" else "vy") + ("_neg" if vinc == E else "")
        nu = laje.coeficiente(tipo, nome, lam)
        simbolo = ("ν'" if vinc == E else "ν") + borda[0]
        passos.append(eq(f"Reação na borda {nomes[borda]} ({NOME_VINCULO[vinc]})", "R", f"{simbolo} · p · lx / 10",
                         f"{n(nu, 3)} · {n(p, 3)} · {n(lx, 2)} / 10", res.reacoes[borda], "kN/m", 3))
    return passos


def _passos_borda_livre(res: laje.ResultadoLaje, nomes: dict[str, str]) -> list[Passo]:
    b = res.borda_livre
    p = res.p
    tab_m = tabelas_borda_livre.MOMENTOS[b.caso]
    passos = [Passo(
        f"Laje com borda livre: caso {b.caso}",
        "M = p · lx · ly / m (lx paralelo à borda livre)",
        f"borda livre {nomes[b.livre]}: lx = {n(b.lx, 2)} m, ly = {n(b.ly, 2)} m, λ = ly/lx = {n(b.lambda_, 3)}",
        nota="Bastos (2005), item 3.17, tabelas A-21 a A-27 (Rocha/Hahn), interpoladas em λ",
    )]
    for chave, simbolo, descricao, valor in (
        ("mr", "Mr", "positivo no meio da borda livre", b.mr), ("mx", "Mx", "positivo no centro, paralelo", b.mx),
        ("my", "My", "positivo no centro, perpendicular", b.my), ("nr", "Xr", "negativo na ponta da borda livre", b.xr),
        ("nx", "Xx", "negativo no meio da lateral", b.xx), ("ny", "Xy", "negativo na borda oposta", b.xy),
    ):
        if chave not in tab_m:
            continue
        m = laje.coeficiente_borda_livre(tabelas_borda_livre.MOMENTOS, b.caso, chave, b.lambda_)
        sinal = "−" if valor < 0 else ""
        passos.append(eq(f"Momento {descricao}", simbolo, f"{sinal}p · lx · ly / m",
                         f"{sinal}{n(p, 3)} · {n(b.lx, 2)} · {n(b.ly, 2)} / {n(m, 2)}", valor, "kN·m/m", 3))
    passos.append(Passo(
        "Momentos de dimensionamento",
        "paralelo à borda livre: máx(Mr ; Mx) ; negativo nas laterais: máx(|Xr| ; |Xx|)",
        resultado=f"Mx = {n(res.mx, 3)} ; My = {n(res.my, 3)} ; X'x = {n(res.mx_neg, 3)} ; "
                  f"X'y = {n(res.my_neg, 3)} kN·m/m (convenção lx ≤ ly)",
    ))
    passos.append(Passo("Reações (tabela A-27)", "R = ν · p · vão",
                        resultado=" ; ".join(f"{nomes[k]} = {n(v, 3)}" for k, v in res.reacoes.items()) + " kN/m"))
    return passos


def passos_flecha_laje(dados: laje.DadosLaje, d: float, lx: float, f: laje.ResultadoFlecha, secao: SecaoArmada | None,
                       k: float, balanco: bool) -> list[Passo]:
    """Flecha da laje (ver `laje._flecha`): Ma da combinação rara, flecha com a quase permanente."""
    as_ = secao.armadura.n_barras * armadura.area_barra(dados.bitola) if secao is not None else 0.0
    l_cm = lx * 100
    if f.alfa is not None:
        k_passo = eq("Coeficiente da flecha (tabelas de Bares)", "k", "α / 1200", f"{n(f.alfa, 3)} / 1200", k, "", 6,
                     nota="Bastos (2005), eq. 41")
    else:
        k_passo = Passo("Coeficiente da flecha da faixa", resultado=f"k = {n(k, 6)}",
                        nota="5/384 biapoiada, 1/185 apoiada-engastada, 1/384 biengastada, 1/8 balanço")
    passos = [
        eq("Carga quase permanente", "pqp", "p − (1 − ψ2) · q",
           f"{n(f.p_rara, 3)} − (1 − {n(dados.psi2, 2)}) · {n(dados.acidental, 2)}", f.p_quase_permanente,
           "kN/m²", 3, nota="combinação rara (g + q) para Ma; quase permanente (g + ψ2·q) para a flecha"),
        Passo("Momento na seção crítica (combinação rara)", resultado=f"Ma = {n(f.ma, 3)} kN·m/m",
              nota="maior momento positivo; no balanço, o negativo sem a carga da ponta"),
    ]
    if f.ma > f.mr and secao is not None:
        passos.append(eq("Armadura efetiva da seção crítica", "As,ef", "n · Aφ",
                         f"{secao.armadura.n_barras} · {n(armadura.area_barra(dados.bitola), 3)}", as_, "cm²/m", 3))
    passos += passos_rigidez(dados.fck, dados.alfa_agregado, FAIXA, dados.espessura, dados.ca, f.ma, f.mr,
                             f.rigidez, as_, d, unidade_m="kN·m/m")
    passos += [
        k_passo,
        eq("Flecha imediata", "ai", "k · pqp · l⁴ / (EI)eq",
           f"{n(k, 6)} · {n(f.p_quase_permanente / 100, 5)} · {n(l_cm, 1)}⁴ / {milhar(f.rigidez)}", f.imediata, "cm", 3, nota="p em kN/cm na faixa de 1 m, l em cm"),
        *passos_flecha_diferida(dados.idade_carga, f.fator_diferida),
        *passos_flecha_total(f.imediata, f.fator_diferida, f.total, f.vao, dados.limite_flecha, f.limite, f.atende,
                             balanco),
    ]
    return passos


def _flecha_da_laje(dados: laje.DadosLaje, res: laje.ResultadoLaje, f: laje.ResultadoFlecha,
                    positivo: SecaoArmada | None, negativo: SecaoArmada | None, positivo_y: SecaoArmada | None = None,
                    mx: float | None = None, my: float | None = None) -> list[Passo]:
    """Escolhe a seção crítica e o coeficiente k como em `laje.dimensionar`."""
    if res.uma_direcao:
        balanco = (res.mx if mx is None else mx) == 0
        k = laje.COEFICIENTES_FLECHA_FAIXA[res.x1, res.x2]
        secao = negativo if balanco else positivo
        return passos_flecha_laje(dados, res.d, res.lx, f, secao, k, balanco)
    mx = res.mx if mx is None else mx
    my = res.my if my is None else my
    secao = positivo if mx >= my else positivo_y
    return passos_flecha_laje(dados, res.d, res.lx, f, secao, f.alfa / 1200, False)


def historico_laje(dados: laje.DadosLaje, res: laje.ResultadoLaje,
                   posicoes: list[detalhamento_laje.Posicao] | None = None) -> list[Etapa]:
    nomes = _nomes(dados)
    lx, ly = res.lx, res.ly
    etapas: list[Etapa] = []

    # vãos e classificação
    classe = []
    if dados.lx > dados.ly:
        classe.append(Passo("Orientação dos vãos", resultado=f"lx = {n(lx, 2)} m (vertical) ; ly = {n(ly, 2)} m",
                            nota="lx é sempre o menor vão: as bordas x passam a ser a inferior e a superior"))
    if res.uma_direcao:
        conclusao = "> 2 → laje armada em uma direção (faixa de 1 m no vão lx)"
    elif res.borda_livre is not None:
        conclusao = "≤ 2 com uma borda livre → tabelas de Rocha/Hahn"
    else:
        conclusao = "≤ 2 → laje armada em duas direções (tabelas de Bares)"
    classe.append(eq("Relação entre os vãos", "λ", "ly / lx", f"{n(ly, 2)} / {n(lx, 2)}",
                     f"{n(res.lambda_, 3)} {conclusao}", nota="Bastos (2005), item 3.8"))
    if not res.uma_direcao and res.borda_livre is None:
        ex = (res.x1, res.x2).count(E)
        ey = (res.y1, res.y2).count(E)
        classe.append(Passo("Tipo da laje", resultado=f"{ex} borda(s) engastada(s) em x e {ey} em y → tipo {res.tipo}"))
    etapas.append(Etapa("Vãos e classificação", classe))

    # cargas
    cargas = [eq("Peso próprio", "pp", "h · γconcreto", f"{n(dados.espessura / 100, 3)} · 25", res.peso_proprio,
                 "kN/m²", 3)]
    parede = dados.parede
    if res.g_parede and parede is not None:
        cargas.append(eq("Peso da parede", "P", "γpar · e · H · L",
                         f"{n(parede.peso_especifico, 1)} · {n(parede.espessura, 3)} · {n(parede.altura, 2)} · "
                         f"{n(parede.comprimento, 2)}", parede.peso, "kN", 3))
        if res.regiao_parede is None:
            cargas.append(eq("Carga da parede distribuída na laje", "gpar", "P / (lx · ly)",
                             f"{n(parede.peso, 3)} / ({n(lx, 2)} · {n(ly, 2)})", res.g_parede, "kN/m²", 3,
                             nota="Bastos (2005), Eq. 9: em toda a área da laje armada em duas direções"))
        else:
            cargas.append(eq("Carga da parede na região de largura 2/3·lx", "gpar", "3 · P / (2 · lx²)",
                             f"3 · {n(parede.peso, 3)} / (2 · {n(lx, 2)}²)", res.g_parede, "kN/m²", 3,
                             nota="Bastos (2005), Eq. 12: parede paralela ao vão principal"))
    if res.g_parede and res.regiao_parede is None:
        cargas.append(eq("Carga total", "p", "pp + revestimento + acidental + gpar",
                         f"{n(res.peso_proprio, 3)} + {n(dados.revestimento, 2)} + {n(dados.acidental, 2)} + "
                         f"{n(res.g_parede, 3)}", res.p, "kN/m²", 3))
    else:
        cargas.append(eq("Carga total", "p", "pp + revestimento + acidental",
                         f"{n(res.peso_proprio, 3)} + {n(dados.revestimento, 2)} + {n(dados.acidental, 2)}", res.p,
                         "kN/m²", 3, nota="valores característicos; o γf entra no Md"))
    etapas.append(Etapa("Cargas", cargas))

    # altura útil
    as_min = flexao.area_aco_minima_secao(FAIXA, dados.espessura, dados.fck)
    util = [eq("Altura útil", "d", "h − c − φ/2", f"{n(dados.espessura, 1)} − {n(dados.c, 2)} − {n(dados.bitola / 10, 2)}/2",
               res.d, "cm", 2, nota="mesmo d nas duas direções e nos negativos"),
            passo_as_min(FAIXA, dados.espessura, dados.fck)]
    if not res.uma_direcao:
        util.append(passo_as_min(FAIXA, dados.espessura, dados.fck, FATOR_AS_MIN_POSITIVA_DUAS_DIRECOES))
    etapas.append(Etapa("Altura útil e armadura mínima", util))

    # esforços
    if res.uma_direcao:
        regiao = " (região sem parede)" if res.regiao_parede is not None else ""
        esforcos = _passos_faixa(res.p, lx, res.x1, res.x2, dados.carga_borda_livre, nomes)
        etapas.append(Etapa(f"Momentos e reações da faixa de 1 m{regiao}", esforcos))
    elif res.borda_livre is not None:
        etapas.append(Etapa("Momentos e reações", _passos_borda_livre(res, nomes)))
    else:
        etapas.append(Etapa("Momentos e reações", _passos_bares(res, nomes)))

    etapas.append(Etapa("Materiais", passos_materiais(dados.fck, dados.ca)))
    for titulo, s in (
        (f"Armadura positiva na direção {nomes['lx']} (lx)", res.positivo_x),
        (f"Armadura positiva na direção {nomes['ly']} (ly)", res.positivo_y),
        (f"Armadura negativa nas bordas {nomes['x1']}/{nomes['x2']}", res.negativo_x),
        (f"Armadura negativa nas bordas {nomes['y1']}/{nomes['y2']}", res.negativo_y),
    ):
        if s is not None:
            etapas.append(Etapa(titulo, _passos_secao(s, dados, res.d)))
    if res.distribuicao is not None and res.positivo_x is not None:
        etapas.append(Etapa("Armadura de distribuição", passos_armadura_secundaria(
            res.positivo_x.flexao.as_adotada, as_min, dados.bitola_sec, res.distribuicao, ajustar=True)))
    if res.flecha is not None:
        etapas.append(Etapa("Flecha", _flecha_da_laje(dados, res, res.flecha, res.positivo_x, res.negativo_x,
                                                      res.positivo_y)))
    if res.borda_livre is not None:
        etapas.append(Etapa("Flecha", [Passo("Flecha não verificada", resultado="as tabelas de borda livre não trazem "
                                                                              "a flecha de todos os casos",
                                             alerta=True)]))

    r = res.regiao_parede
    if r is not None:
        regiao_passos = [
            eq("Largura da região", "b", "2/3 · lx", f"2/3 · {n(lx, 2)}", r.largura, "m", 3),
            eq("Carga total na região", "p", "p + gpar", f"{n(res.p, 3)} + {n(res.g_parede, 3)}", r.p, "kN/m²", 3),
            *_passos_faixa(r.p, lx, res.x1, res.x2, dados.carga_borda_livre, nomes),
        ]
        etapas.append(Etapa("Região com parede: cargas e esforços", regiao_passos))
        for titulo, s in ((f"Região com parede: positiva na direção {nomes['lx']}", r.positivo_x),
                          (f"Região com parede: negativa nas bordas {nomes['x1']}/{nomes['x2']}", r.negativo_x)):
            if s is not None:
                etapas.append(Etapa(titulo, _passos_secao(s, dados, res.d)))
        if r.distribuicao is not None and r.positivo_x is not None:
            etapas.append(Etapa("Região com parede: distribuição", passos_armadura_secundaria(
                r.positivo_x.flexao.as_adotada, as_min, dados.bitola_sec, r.distribuicao, ajustar=True)))
        if r.flecha is not None:
            balanco = r.mx == 0
            k = laje.COEFICIENTES_FLECHA_FAIXA[res.x1, res.x2]
            etapas.append(Etapa("Região com parede: flecha", passos_flecha_laje(
                dados, res.d, lx, r.flecha, r.negativo_x if balanco else r.positivo_x, k, balanco)))

    if posicoes:
        etapas.append(_etapa_detalhamento(dados, res, posicoes))
    return etapas


def _passos_lb(dados: laje.DadosLaje) -> list[Passo]:
    fctd = 0.21 * dados.fck ** (2 / 3) / materiais.GAMA_C / 10
    eta1 = detalhamento_laje.ETA1.get(int(dados.ca), 0)
    fbd = eta1 * fctd * (1.0 if dados.bitola < 32 else (132 - dados.bitola) / 100)
    lb = detalhamento_laje.comprimento_ancoragem(dados.bitola, dados.fck, dados.ca)
    return [
        eq("Resistência de aderência", "fbd", "η1 · η2 · η3 · fctd ; fctd = 0,21 · fck^(2/3) / γc",
           f"{n(eta1, 2)} · 1,0 · 1,0 · {n(fctd, 4)}", fbd, "kN/cm²", 4,
           nota="NBR 6118, 9.3.2.1 (boa aderência)"),
        eq("Comprimento de ancoragem básico", "lb", "(φ / 4) · fyd / fbd",
           f"({n(dados.bitola / 10, 2)} / 4) · {n(materiais.fyd(dados.ca), 3)} / {n(fbd, 4)}", lb, "cm", 1,
           nota="NBR 6118, 9.4.2.4 (Bastos, 2005, Eq. 64)"),
    ]


def _passo_lb_nec(s: SecaoArmada, dados: laje.DadosLaje) -> Passo:
    lb = detalhamento_laje.comprimento_ancoragem(dados.bitola, dados.fck, dados.ca)
    as_ef = s.armadura.n_barras * armadura.area_barra(dados.bitola)
    lb_nec = detalhamento_laje.ancoragem_necessaria(s, dados.bitola, dados.fck, dados.ca)
    return eq(f"Ancoragem necessária (X = {n(s.mk, 2)} kN·m/m)", "lb,nec",
              "máx(0,7 · lb · As,calc / As,ef ; 0,3 · lb ; 10φ ; 10 cm)",
              f"máx(0,7 · {n(lb, 1)} · {n(s.flexao.as_adotada, 3)} / {n(as_ef, 3)} ; {n(0.3 * lb, 1)} ; "
              f"{n(dados.bitola, 1)} ; 10)", lb_nec, "cm", 1, nota="Bastos (2005), Eq. 58 e 59 (com gancho)")


def _passos_massa(posicoes: list[detalhamento_laje.Posicao]) -> Passo:
    massas = detalhamento_laje.massa_por_bitola(posicoes)
    return Passo("Massa de aço", "m = quantidade · C · Aφ · 7850 kg/m³",
                 resultado=" ; ".join(f"ø{n(b, 1)}: {n(m, 1)} kg" for b, m in massas.items())
                 + f" ; total = {n(sum(massas.values()), 1)} kg")


def _passo_posicao(p: detalhamento_laje.Posicao) -> Passo:
    g1, g2 = p.ganchos
    if g1 or g2:
        comprimento = f"C = reto + ganchos = {n(p.reto, 1)} + {n(g1, 1)} + {n(g2, 1)}"
    else:
        comprimento = "C = vão efetivo"
    return Passo(f"N{p.numero}: {p.descricao}", "quantidade = ⌊largura da faixa / s⌋",
                 comprimento + f" = {n(p.comprimento, 1)} cm",
                 f"{p.quantidade} ø{n(p.bitola, 1)} c/ {n(p.espacamento, 1)} cm ; massa = {n(p.massa, 2)} kg")


def _etapa_detalhamento(dados: laje.DadosLaje, res: laje.ResultadoLaje,
                        posicoes: list[detalhamento_laje.Posicao]) -> Etapa:
    passos = []
    negativas = [s for s in (res.negativo_x, res.negativo_y,
                             res.regiao_parede.negativo_x if res.regiao_parede else None) if s is not None]
    if negativas:
        passos += _passos_lb(dados)
        for s in negativas:
            lb_nec = detalhamento_laje.ancoragem_necessaria(s, dados.bitola, dados.fck, dados.ca)
            passos += [
                _passo_lb_nec(s, dados),
                eq("Extensão da negativa para cada lado do apoio", "a", "0,25 · lx + lb,nec",
                   f"0,25 · {n(res.lx * 100, 1)} + {n(lb_nec, 1)}", 0.25 * res.lx * 100 + lb_nec, "cm", 1,
                   nota="Bastos (2005), Figura 28, Eq. 63"),
            ]
        passos.append(eq("Gancho das negativas", "g", "h − 2c", f"{n(dados.espessura, 1)} − 2 · {n(dados.c, 2)}",
                         max(dados.espessura - 2 * dados.c, 0.0), "cm", 1))
    passos += [_passo_posicao(p) for p in posicoes]
    passos.append(_passos_massa(posicoes))
    return Etapa("Detalhamento da armação", passos)


def _etapas_armacao_pavimento(lajes: list[pavimento.LajePavimento],
                              armacao: detalhamento_pavimento.ArmacaoPavimento) -> list[Etapa]:
    por_nome = {lp.nome: lp for lp in lajes}
    negativas = []
    if armacao.negativas:
        negativas += _passos_lb(por_nome[armacao.negativas[0].laje_armadura].dados)
    for neg in armacao.negativas:
        c, p = neg.compatibilizacao, neg.posicao
        dados = por_nome[neg.laje_armadura].dados
        g1, g2 = p.ganchos
        negativas += [
            Passo(f"N{p.numero}: {p.descricao}", resultado=f"trecho comum de {n(c.inicio, 2)} a {n(c.fim, 2)} m ; "
                                                          f"armadura da laje de menor d ({neg.laje_armadura})"),
            eq("Maior dos menores vãos das duas lajes", "lx", "máx(lx1 ; lx2)", "", neg.lx, "cm", 1,
               nota="Bastos (2005), Eq. 63"),
            _passo_lb_nec(c.secao, dados),
            eq("Extensão da negativa", "a", "0,25 · lx + lb,nec", f"0,25 · {n(neg.lx, 1)} + {n(neg.lb_nec, 1)}",
               neg.extensao, "cm", 1),
        ]
        if neg.balanco:
            lp = por_nome[neg.balanco]
            l_bal = lp.dados.lx if lp.dados.lx <= lp.dados.ly else lp.dados.ly
            negativas.append(eq(f"Trecho reto: da ponta do balanço {neg.balanco} até dentro da vizinha", "reto",
                                "(l − c) + máx(l ; a)",
                                f"({n(l_bal * 100, 1)} − {n(lp.dados.c, 2)}) + máx({n(l_bal * 100, 1)} ; "
                                f"{n(neg.extensao, 1)})", p.reto, "cm", 1, nota="Bastos (2005), Figura 63 (N13)"))
        else:
            negativas.append(eq("Trecho reto (arranjo 3, barras iguais alternadas)", "reto", "1,5 · a",
                                f"1,5 · {n(neg.extensao, 1)}", p.reto, "cm", 1,
                                nota="Bastos (2005), Figura 28 e Eq. 65"))
        negativas += [
            eq("Comprimento da barra", "C", "reto + ganchos (h − 2c de cada laje)",
               f"{n(p.reto, 1)} + {n(g1, 1)} + {n(g2, 1)}", p.comprimento, "cm", 1),
            eq("Quantidade", "n", "⌊trecho comum / s⌋",
               f"⌊{n((c.fim - c.inicio) * 100, 1)} / {n(p.espacamento, 1)}⌋", f"{p.quantidade} barras"),
        ]
    etapas = []
    if negativas:
        etapas.append(Etapa("Armação - negativas nas bordas comuns", negativas))
    comuns = {id(neg.posicao) for neg in armacao.negativas}
    demais = [p for p in armacao.posicoes if id(p) not in comuns]
    if demais:
        etapas.append(Etapa("Armação - positivas, distribuição e negativas de bordas sem vizinha",
                            [_passo_posicao(p) for p in demais]))
    quadro = [Passo(f"N{l.numero}", "quantidade total · comprimento unitário",
                    f"{l.quantidade} · {n(l.comprimento, 0)} cm",
                    f"{l.quantidade} ø{n(l.bitola, 1)} C={n(l.comprimento, 0)} ; total = {n(l.total, 2)} m")
              for l in armacao.quadro]
    quadro.append(_passos_massa(armacao.posicoes))
    etapas.append(Etapa("Quadro de barras (posições iguais somadas)", quadro))
    return etapas


# pavimento

def historico_pavimento(lajes: list[pavimento.LajePavimento], res: pavimento.ResultadoPavimento,
                        armacao: detalhamento_pavimento.ArmacaoPavimento | None = None) -> list[Etapa]:
    """Cada laje isolada, a compatibilização dos negativos, os positivos corrigidos e a armação."""
    etapas: list[Etapa] = []
    por_nome = {lp.nome: lp for lp in lajes}
    for lp in lajes:
        etapas += prefixar(f"{lp.nome} isolada", historico_laje(lp.dados, res.lajes[lp.nome].resultado))

    compat = []
    for c in res.compatibilizacoes:
        regioes = [r for r in (c.regiao_a, c.regiao_b) if r]
        titulo = f"{c.laje_a} ({c.borda_a}) / {c.laje_b} ({c.borda_b})" + (f", {regioes[0]}" if regioes else "")
        trecho = f"trecho comum de {n(c.inicio, 2)} a {n(c.fim, 2)} m"
        if c.compatibilizado:
            maior = max(abs(c.xa), abs(c.xb))
            compat.append(Passo(
                titulo,
                "X = máx(0,8 · X maior ; (X1 + X2) / 2)",
                f"X = máx(0,8 · {n(maior, 3)} ; ({n(abs(c.xa), 3)} + {n(abs(c.xb), 3)}) / 2) = "
                f"máx({n(0.8 * maior, 3)} ; {n((abs(c.xa) + abs(c.xb)) / 2, 3)})",
                f"X = {n(c.x, 3)} kN·m/m",
                f"{trecho}; Bastos (2005), Eq. 66",
            ))
        else:
            compat.append(Passo(titulo, resultado=f"X = {n(c.x, 3)} kN·m/m",
                                nota=f"{trecho}; só uma das lajes é engastada: vale o negativo dela"))
        if c.secao is not None:
            nome = min((c.laje_a, c.laje_b), key=lambda k: res.lajes[k].resultado.d)
            d = res.lajes[nome].resultado.d
            compat.append(Passo("Armadura comum às duas lajes", resultado=f"com a laje de menor d: {nome} (d = "
                                                                          f"{n(d, 2)} cm)"))
            compat += _passos_secao(c.secao, por_nome[nome].dados, d)
    if compat:
        etapas.append(Etapa("Compatibilização dos negativos", compat))

    for lp in lajes:
        item = res.lajes[lp.nome]
        r = item.resultado
        passos = []
        for direcao, original, novo, secao in (("x", r.mx, item.mx, item.positivo_x),
                                                ("y", r.my, item.my, item.positivo_y)):
            if novo == original:
                continue
            passos.append(eq(f"Positivo na direção {direcao} (ΔX/2 de cada borda em que o negativo caiu)", f"M{direcao}",
                             f"M{direcao} + ΣΔX/2", f"{n(original, 3)} + {n(novo - original, 3)}", novo, "kN·m/m", 3,
                             nota="Bastos (2005), Figura 37; os alívios são desprezados"))
            if secao is not None:
                passos += _passos_secao(secao, lp.dados, r.d)
        if r.regiao_parede is not None and item.mx_parede != r.regiao_parede.mx:
            passos.append(eq("Positivo da região com parede", "Mx", "Mx + ΣΔX/2",
                             f"{n(r.regiao_parede.mx, 3)} + {n(item.mx_parede - r.regiao_parede.mx, 3)}",
                             item.mx_parede, "kN·m/m", 3))
            if item.positivo_parede is not None:
                passos += _passos_secao(item.positivo_parede, lp.dados, r.d)
        if r.regiao_parede is not None and item.flecha_parede is not None \
                and item.flecha_parede is not r.regiao_parede.flecha:
            passos.append(Passo("Flecha da região com parede refeita",
                                resultado=f"Ma = Mx compatibilizado = {n(item.mx_parede, 3)} kN·m/m"))
            passos += passos_flecha_laje(lp.dados, r.d, r.lx, item.flecha_parede, item.positivo_parede,
                                         laje.COEFICIENTES_FLECHA_FAIXA[r.x1, r.x2], False)
        if item.flecha is not None and item.flecha is not r.flecha:
            passos.append(Passo("Flecha refeita com o positivo compatibilizado",
                                resultado=f"Ma = máx(Mx ; My) = {n(max(item.mx, item.my), 3)} kN·m/m",
                                nota="Bastos (2005), item 3.18.6.1"))
            passos += _flecha_da_laje(lp.dados, r, item.flecha, item.positivo_x, r.negativo_x, item.positivo_y,
                                      item.mx, item.my)
        if passos:
            etapas.append(Etapa(f"{lp.nome} - positivos compatibilizados", passos))
    if armacao is not None:
        etapas += _etapas_armacao_pavimento(lajes, armacao)
    return etapas
