"""Passos comuns: materiais, flexão, armaduras de laje, estribos e flecha."""
from __future__ import annotations

import math

from ..calculo import armadura, cisalhamento, flecha, flexao, materiais
from ..calculo.flexao import LIMITE_X_D
from .base import Passo, eq, milhar, n

GC, GS, GF = n(materiais.GAMA_C, 1), n(materiais.GAMA_S, 2), n(materiais.GAMA_F, 1)


def passos_materiais(fck: float, ca: float) -> list[Passo]:
    fcd, fyd = materiais.fcd(fck), materiais.fyd(ca)
    return [
        eq("Resistência de cálculo do concreto", "fcd", "fck / γc", f"{n(fck, 1)} / {GC}",
           f"{n(fcd * 10, 3)} MPa = {n(fcd, 4)} kN/cm²", nota="NBR 6118, 12.3.3 (γc = 1,4)"),
        eq("Resistência de cálculo do aço", "fyd", "fyk / γs", f"{n(ca, 1)} / {GS}", fyd, "kN/cm²", 3,
           nota=f"CA-{ca:g}: fyk = {ca:g} kgf/mm² ≈ {ca:g} kN/cm² (γs = 1,15)"),
    ]


def passo_md(mk: float, unidade: str = "kN·m") -> Passo:
    md = materiais.GAMA_F * abs(mk)
    return eq("Momento de cálculo", "Md", "γf · |Mk|", f"{GF} · {n(abs(mk), 3)}", md, unidade, 3,
              nota="NBR 6118, 11.7 (γf = 1,4)")


def passo_as_min(bw: float, h: float, fck: float, fator: float = 1.0) -> Passo:
    rho = flexao.taxa_armadura_minima(fck)
    valor = fator * flexao.area_aco_minima_secao(bw, h, fck)
    unidade = "cm²/m" if bw == 100 else "cm²"
    if fator == 1.0:
        return eq("Armadura mínima", "As,mín", "ρmín · bw · h",
                  f"{n(rho * 100, 3)}% · {n(bw, 0)} · {n(h, 1)}", valor, unidade, 3,
                  nota="NBR 6118, tabela 17.3 (ρmín conforme o fck)")
    return eq("Armadura mínima (positiva, laje em duas direções)", "As,mín", f"{n(fator, 2)} · ρmín · bw · h",
              f"{n(fator, 2)} · {n(rho * 100, 3)}% · {n(bw, 0)} · {n(h, 1)}", valor, unidade, 3,
              nota="NBR 6118, tabela 19.1 (ρs ≥ 0,67·ρmín)")


def passos_flexao(md: float, d: float, bw: float, res: flexao.ResultadoFlexao,
                  d_linha: float | None = None) -> list[Passo]:
    """Linha neutra e área de aço (armadura simples ou dupla); md em kN·m, medidas em cm."""
    por_metro = bw == 100
    un_as = "cm²/m" if por_metro else "cm²"
    fcd, fyd = res.fcd, res.fyd
    passos: list[Passo] = []
    if d_linha is not None:
        xlim = LIMITE_X_D * d
        m_lim = flexao.momento_limite(fcd, d, bw)
        passos.append(eq(
            "Momento limite da armadura simples (x = 0,45d)", "Mlim", "0,68 · fcd · bw · xlim · (d − 0,4 · xlim)",
            f"0,68 · {n(fcd, 4)} · {n(bw, 1)} · {n(xlim, 2)} · ({n(d, 2)} − 0,4 · {n(xlim, 2)}) / 100",
            m_lim, "kN·m", 3,
            nota=("Md > Mlim: armadura dupla (NBR 6118, 14.6.4.3)" if res.armadura_dupla
                  else "Md ≤ Mlim: armadura simples"),
        ))
    if res.armadura_dupla:
        x, m_lim = res.x, res.momento_limite
        m2 = (md - m_lim) * 100
        as1 = m_lim * 100 / (fyd * (d - 0.4 * x))
        as2 = m2 / (fyd * (d - d_linha))
        es_eps = flexao.ES * flexao.EPSILON_CU * (x - d_linha) / x
        passos += [
            eq("Linha neutra no limite de ductilidade", "x", "0,45 · d", f"0,45 · {n(d, 2)}", x, "cm", 3),
            eq("Momento resistido pela armadura comprimida", "M2", "Md − Mlim",
               f"{n(md, 3)} − {n(m_lim, 3)}", m2 / 100, "kN·m", 3),
            eq("Armadura tracionada do concreto", "As1", "Mlim / [fyd · (d − 0,4 · x)]",
               f"{n(m_lim * 100, 1)} / [{n(fyd, 3)} · ({n(d, 2)} − 0,4 · {n(x, 2)})]", as1, un_as, 3),
            eq("Armadura tracionada do binário", "As2", "M2 / [fyd · (d − d')]",
               f"{n(m2, 1)} / [{n(fyd, 3)} · ({n(d, 2)} − {n(d_linha, 2)})]", as2, un_as, 3),
            eq("Tensão na armadura comprimida", "σ's", "mín(Es · εcu · (x − d') / x ; fyd)",
               f"mín(21000 · 0,0035 · ({n(x, 2)} − {n(d_linha, 2)}) / {n(x, 2)} ; {n(fyd, 3)}) "
               f"= mín({n(es_eps, 3)} ; {n(fyd, 3)})", res.tensao_comp, "kN/cm²", 3),
            eq("Armadura comprimida", "A's", "M2 / [σ's · (d − d')]",
               f"{n(m2, 1)} / [{n(res.tensao_comp, 3)} · ({n(d, 2)} − {n(d_linha, 2)})]", res.as_comp, un_as, 3),
            eq("Armadura tracionada total", "As", "As1 + As2", f"{n(as1, 3)} + {n(as2, 3)}", res.as_calc, un_as, 3),
        ]
    else:
        a = 0.68 * 0.4 * fcd * bw
        b = 0.68 * fcd * d * bw
        c = md * 100
        passos += [
            Passo(
                "Linha neutra (equilíbrio de momentos, diagrama retangular 0,8x · 0,85fcd)",
                "Md = 0,68 · fcd · bw · x · (d − 0,4 · x)  →  0,272 · fcd · bw · x² − 0,68 · fcd · bw · d · x + Md = 0",
                f"{n(a, 3)} · x² − {n(b, 3)} · x + {n(c, 2)} = 0  →  "
                f"x = [{n(b, 3)} − √({n(b, 3)}² − 4 · {n(a, 3)} · {n(c, 2)})] / (2 · {n(a, 3)})",
                f"x = {n(res.x, 3)} cm",
                "Md em kN·cm, fcd em kN/cm²; vale a menor raiz",
            ),
            eq("Verificação da ductilidade", "x/d", "", f"{n(res.x, 3)} / {n(d, 2)}",
               f"{n(res.x_d, 3)} " + ("≤ 0,45 → permitida" if res.ductil else "> 0,45 → não permitida"),
               nota="NBR 6118, 14.6.4.3 (fck ≤ 50 MPa)", alerta=not res.ductil),
            eq("Área de aço tracionada", "As", "Md / [fyd · (d − 0,4 · x)]",
               f"{n(c, 2)} / [{n(fyd, 3)} · ({n(d, 2)} − 0,4 · {n(res.x, 3)})]", res.as_calc, un_as, 3),
        ]
    governa = "As,mín governa" if res.as_min > res.as_calc else "As calculada governa"
    passos.append(eq("Área de aço adotada", "As", "máx(As,calc ; As,mín)",
                     f"máx({n(res.as_calc, 3)} ; {n(res.as_min, 3)})", res.as_adotada, un_as, 3, nota=governa))
    return passos


def passo_area_barra(bitola: float) -> Passo:
    return eq(f"Área de uma barra de {n(bitola, 1)} mm", "Aφ", "π · φ² / 4",
              f"π · {n(bitola / 10, 2)}² / 4", armadura.area_barra(bitola), "cm²", 3)


def passos_armadura_laje(as_: float, bitola: float, espessura: float, arm: armadura.ArmaduraLaje,
                         ajustar: bool = False) -> list[Passo]:
    """Barras por metro da armadura principal (ver `armadura.armadura_principal_laje`)."""
    area = armadura.area_barra(bitola)
    n_calc = math.ceil(as_ / area)
    s_max = min(armadura.ESPACAMENTO_MAX_PRINCIPAL, 2 * espessura)
    passos = [
        passo_area_barra(bitola),
        eq("Número de barras por metro", "n", "⌈As / Aφ⌉", f"⌈{n(as_, 3)} / {n(area, 3)}⌉", f"{n_calc} barras"),
    ]
    if ajustar and arm.n_barras > n_calc:
        passos.append(eq("Mínimo de barras pelo espaçamento máximo", "n", "⌈100 / mín(20 ; 2h)⌉",
                         f"⌈100 / {n(s_max, 1)}⌉", f"{arm.n_barras} barras",
                         nota="poucas barras: o número sobe até o espaçamento máximo"))
    passos.append(eq("Espaçamento", "s", "100 / n", f"100 / {arm.n_barras}", arm.espacamento, "cm", 1,
                     nota=f"s,máx = mín(20 cm ; 2h = {n(2 * espessura, 1)} cm) = {n(s_max, 1)} cm "
                          "(NBR 6118, 20.1)"))
    passos.append(Passo("Armadura adotada", resultado=arm.descricao() if arm.permitido else arm.motivo,
                        alerta=not arm.permitido))
    return passos


def passos_armadura_secundaria(as_principal: float, as_min: float, bitola: float, arm: armadura.ArmaduraLaje,
                               ajustar: bool = False) -> list[Passo]:
    """Armadura de distribuição (ver `armadura.armadura_secundaria_laje`)."""
    as_dis = max(0.2 * as_principal, 0.5 * as_min, armadura.AREA_MIN_SECUNDARIA)
    area = armadura.area_barra(bitola)
    n_calc = math.ceil(as_dis / area)
    passos = [
        eq("Área da armadura de distribuição", "As,dis", "máx(0,2 · As,princ ; 0,5 · As,mín ; 0,9 cm²/m)",
           f"máx(0,2 · {n(as_principal, 3)} ; 0,5 · {n(as_min, 3)} ; 0,9)", as_dis, "cm²/m", 3,
           nota="NBR 6118, tabela 19.1"),
        passo_area_barra(bitola),
        eq("Número de barras por metro", "n", "⌈As,dis / Aφ⌉", f"⌈{n(as_dis, 3)} / {n(area, 3)}⌉",
           f"{n_calc} barras"),
    ]
    if ajustar and arm.n_barras > n_calc:
        passos.append(eq("Mínimo de barras pelo espaçamento máximo", "n", "⌈100 / 33⌉", "",
                         f"{arm.n_barras} barras"))
    passos += [
        eq("Espaçamento", "s", "100 / n", f"100 / {arm.n_barras}", arm.espacamento, "cm", 1,
           nota="s,máx = 33 cm (NBR 6118, 20.1)"),
        Passo("Armadura adotada", resultado=arm.descricao() if arm.permitido else arm.motivo, alerta=not arm.permitido),
    ]
    return passos


# força cortante

def passos_cisalhamento(
    vk: float, fck: float, bw: float, d: float, ca_estribo: float, fit: float, ramos: int, c: float,
    est: cisalhamento.ResultadoCisalhamento, reducao: tuple[float, float] | None = None,
) -> list[Passo]:
    """Estribos verticais (ver `cisalhamento.dimensionar`); `reducao` = (q em kN/m, largura do apoio em cm)."""
    modelo2 = est.modelo == 2
    theta = est.theta
    t = math.radians(theta)
    cotg = 1 / math.tan(t)
    fcd = materiais.fcd(fck)
    av2 = 1 - fck / 250
    passos = [eq("Força cortante de cálculo", "VSd", "γf · |Vk|", f"{GF} · {n(abs(vk), 2)}", est.vsd, "kN")]
    if reducao is not None and est.reduzido:
        q, largura = reducao
        red = cisalhamento.reducao_apoio(q, largura, d)
        passos += [
            eq("Redução do cortante até d/2 da face do apoio", "ΔV", "q · (t/2 + d/2)",
               f"{n(q, 2)} · ({n(largura, 1)}/2 + {n(d, 2)}/2) / 100", red, "kN",
               nota="NBR 6118, 17.4.1.2.1 (carga distribuída, apoio direto); só na armadura"),
            eq("Cortante reduzido para a armadura", "VSd,red", "γf · (|Vk| − ΔV)",
               f"{GF} · ({n(abs(vk), 2)} − {n(red, 2)})", est.vsd_armadura, "kN"),
        ]
    if modelo2:
        passos.append(eq("Resistência das bielas (Modelo II)", "VRd2",
                         "0,54 · αv2 · fcd · bw · d · sen²θ · cotg θ",
                         f"0,54 · {n(av2, 3)} · {n(fcd, 4)} · {n(bw, 1)} · {n(d, 2)} · sen²{n(theta, 1)}° · "
                         f"cotg {n(theta, 1)}°", est.vrd2, "kN",
                         nota=f"αv2 = 1 − fck/250 = {n(av2, 3)} (NBR 6118, 17.4.2.3)"))
    else:
        passos.append(eq("Resistência das bielas (Modelo I)", "VRd2", "0,27 · αv2 · fcd · bw · d",
                         f"0,27 · {n(av2, 3)} · {n(fcd, 4)} · {n(bw, 1)} · {n(d, 2)}", est.vrd2, "kN",
                         nota=f"αv2 = 1 − fck/250 = {n(av2, 3)} (NBR 6118, 17.4.2.2)"))
    passos.append(Passo("Verificação das bielas", resultado=(
        f"VSd = {n(est.vsd, 2)} ≤ VRd2 = {n(est.vrd2, 2)} kN → bielas ok" if est.bielas_ok
        else f"VSd = {n(est.vsd, 2)} > VRd2 = {n(est.vrd2, 2)} kN → as bielas esmagam: aumente a seção ou o fck"),
        alerta=not est.bielas_ok))
    if not est.bielas_ok:
        return passos

    fctm = flecha.resistencia_tracao_media(fck)
    fctd = 0.7 * fctm / materiais.GAMA_C
    f_ywd = cisalhamento.fywd(ca_estribo)
    vsd_arm = est.vsd_armadura
    passos += [
        eq("Resistência média à tração do concreto", "fct,m", "0,3 · fck^(2/3)", f"0,3 · {n(fck, 1)}^(2/3)",
           f"{n(fctm * 10, 3)} MPa"),
        eq("Resistência de cálculo à tração", "fctd", "0,7 · fct,m / γc", f"0,7 · {n(fctm * 10, 3)} / {GC}",
           f"{n(fctd * 10, 3)} MPa = {n(fctd, 4)} kN/cm²"),
        eq("Parcela do concreto", "Vc0", "0,6 · fctd · bw · d", f"0,6 · {n(fctd, 4)} · {n(bw, 1)} · {n(d, 2)}",
           est.vc0, "kN"),
    ]
    if modelo2:
        if vsd_arm <= est.vc0:
            passos.append(eq("Parcela do concreto no Modelo II", "Vc1", "Vc0 (VSd ≤ Vc0)", "", est.vc, "kN"))
        else:
            passos.append(eq("Parcela do concreto no Modelo II", "Vc1", "Vc0 · (VRd2 − VSd) / (VRd2 − Vc0)",
                             f"{n(est.vc0, 2)} · ({n(est.vrd2, 2)} − {n(vsd_arm, 2)}) / "
                             f"({n(est.vrd2, 2)} − {n(est.vc0, 2)})", est.vc, "kN",
                             nota="interpolação linear entre Vc0 (VSd = Vc0) e zero (VSd = VRd2)"))
    vc = "Vc1" if modelo2 else "Vc0"
    passos += [
        eq("Resistência de cálculo do aço do estribo", "fywd", "mín(fywk / γs ; 43,5 kN/cm²)",
           f"mín({n(ca_estribo, 1)} / {GS} ; 43,5)", f_ywd, "kN/cm²", 3, nota="NBR 6118, 17.4.2.2"),
        eq("Armadura transversal calculada", "Asw/s", f"(VSd − {vc}) / (0,9 · d · fywd · cotg θ)",
           f"({n(vsd_arm, 2)} − {n(est.vc, 2)}) / (0,9 · {n(d, 2)} · {n(f_ywd, 3)} · {n(cotg, 3)}) · 100",
           est.asw, "cm²/m", 3, nota="zero quando o concreto resiste sozinho"),
        eq("Armadura transversal mínima", "Asw,mín/s", "0,2 · fct,m / fywk · bw",
           f"0,2 · {n(fctm, 4)} / {n(ca_estribo, 1)} · {n(bw, 1)} · 100", est.asw_min, "cm²/m", 3,
           nota="NBR 6118, 17.4.1.1.1"),
        eq("Cortante que corresponde à armadura mínima", "VSd,mín", f"{vc} + Vsw,mín", "", est.vsd_min, "kN"),
        eq("Armadura adotada", "Asw/s", "máx(Asw/s ; Asw,mín/s)", f"máx({n(est.asw, 3)} ; {n(est.asw_min, 3)})",
           est.asw_adotada, "cm²/m", 3, nota="armadura mínima" if est.armadura_minima else "armadura calculada"),
    ]
    if est.vsd <= 0.67 * est.vrd2:
        smax = (f"VSd ≤ 0,67 · VRd2 → mín(0,6 · d ; 30)", f"mín(0,6 · {n(d, 2)} ; 30)")
    else:
        smax = (f"VSd > 0,67 · VRd2 → mín(0,3 · d ; 20)", f"mín(0,3 · {n(d, 2)} ; 20)")
    if est.vsd <= 0.20 * est.vrd2:
        stmax = ("VSd ≤ 0,20 · VRd2 → mín(d ; 80)", f"mín({n(d, 2)} ; 80)")
    else:
        stmax = ("VSd > 0,20 · VRd2 → mín(0,6 · d ; 35)", f"mín(0,6 · {n(d, 2)} ; 35)")
    area_estribo = int(ramos) * armadura.area_barra(fit * 10)
    s_calc = area_estribo / (est.asw_adotada / 100)
    passos += [
        eq("Espaçamento longitudinal máximo", "s,máx", smax[0], smax[1], est.s_max, "cm", 1,
           nota="NBR 6118, 18.3.3.2"),
        eq("Área do estribo", "Asw", "ramos · π · φt² / 4", f"{int(ramos)} · π · {n(fit, 2)}² / 4",
           area_estribo, "cm²", 3),
        eq("Espaçamento calculado", "s", "Asw / (Asw/s)", f"{n(area_estribo, 3)} / {n(est.asw_adotada / 100, 5)}",
           s_calc, "cm", 1),
        eq("Espaçamento adotado", "s", "⌊mín(s ; s,máx)⌋", f"⌊mín({n(s_calc, 1)} ; {n(est.s_max, 1)})⌋",
           est.espacamento, "cm", 0),
        eq("Espaçamento máximo entre ramos", "st,máx", stmax[0], stmax[1], est.st_max, "cm", 1),
        eq("Distância entre ramos", "st", "(bw − 2c − φt) / (ramos − 1)",
           f"({n(bw, 1)} − 2 · {n(c, 1)} − {n(fit, 2)}) / ({int(ramos)} − 1)",
           f"{n(est.st, 1)} cm " + ("≤ st,máx → ok" if est.ramos_ok else "> st,máx → aumente os ramos"),
           alerta=not est.ramos_ok),
        Passo("Estribos adotados",
              resultado=f"{int(ramos)} ramos φ {n(fit * 10, 1)} mm c/ {n(est.espacamento, 0)} cm",
              nota="5 mm ≤ φt ≤ bw/10" if est.diametro_ok else "φt fora de 5 mm ≤ φt ≤ bw/10",
              alerta=not est.diametro_ok),
    ]
    return passos


# flecha

def passos_rigidez(fck: float, alfa_agregado: float, b: float, h: float, ca: float, ma: float, mr: float,
                   rigidez: float, as_: float, d: float, as_linha: float = 0.0, d_linha: float = 0.0,
                   unidade_m: str = "kN·m") -> list[Passo]:
    """Ecs, Ic, Mr, estádio e rigidez equivalente de Branson (ma e mr em kN·m)."""
    fctm = flecha.resistencia_tracao_media(fck)
    alfa_i = min(0.8 + 0.2 * fck / 80, 1.0)
    ecs = flecha.modulo_secante(fck, alfa_agregado)
    ic = flecha.inercia_bruta(b, h)
    lisas = ca == flecha.CA_BARRAS_LISAS
    passos = [
        eq("Módulo de elasticidade secante", "Ecs", "αi · αE · 5600 · √fck",
           f"{n(alfa_i, 4)} · {n(alfa_agregado, 1)} · 5600 · √{n(fck, 1)} / 10", ecs, "kN/cm²", 1,
           nota="NBR 6118, 8.2.8 (αi = 0,8 + 0,2·fck/80 ≤ 1)"),
        eq("Momento de inércia da seção bruta", "Ic", "b · h³ / 12", f"{n(b, 1)} · {n(h, 1)}³ / 12", ic, "cm⁴", 0),
        eq("Momento de fissuração", "Mr", "α · fct,m · Ic / yt" + (" / 2 (barras lisas)" if lisas else ""),
           f"1,5 · {n(fctm, 4)} · {n(ic, 0)} / {n(h / 2, 2)} / 100" + (" / 2" if lisas else ""), mr, unidade_m, 3,
           nota="NBR 6118, 17.3.1 (α = 1,5 na seção retangular, yt = h/2)"),
    ]
    if ma <= mr:
        passos += [
            Passo("Estádio", resultado=f"Ma = {n(ma, 3)} ≤ Mr = {n(mr, 3)} → estádio I (sem fissuras)"),
            eq("Rigidez", "(EI)eq", "Ecs · Ic", f"{n(ecs, 1)} · {n(ic, 0)}", milhar(rigidez),
               "kN·cm²"),
        ]
        return passos
    alfa_e = flecha.ES / ecs
    x2 = flecha.linha_neutra_estadio_ii(as_, d, b, alfa_e, as_linha, d_linha)
    iii = flecha.inercia_estadio_ii(as_, d, b, alfa_e, as_linha, d_linha)
    r = (mr / ma) ** 3
    comp = f" + αe · A's · (xII − d')²" if as_linha else ""
    passos += [
        Passo("Estádio", resultado=f"Ma = {n(ma, 3)} > Mr = {n(mr, 3)} → estádio II (seção fissurada)"),
        eq("Razão modular", "αe", "Es / Ecs", f"21000 / {n(ecs, 1)}", alfa_e, "", 3),
        Passo("Linha neutra no estádio II",
              "b · xII² / 2 + αe · (As + A's) · xII − αe · (As · d + A's · d') = 0" if as_linha
              else "b · xII² / 2 + αe · As · xII − αe · As · d = 0",
              f"com As = {n(as_, 3)} cm², d = {n(d, 2)} cm"
              + (f", A's = {n(as_linha, 3)} cm², d' = {n(d_linha, 2)} cm" if as_linha else ""),
              f"xII = {n(x2, 3)} cm", "raiz positiva"),
        eq("Inércia da seção fissurada", "III", "b · xII³ / 3 + αe · As · (d − xII)²" + comp,
           f"{n(b, 1)} · {n(x2, 3)}³ / 3 + {n(alfa_e, 3)} · {n(as_, 3)} · ({n(d, 2)} − {n(x2, 3)})²"
           + (f" + {n(alfa_e, 3)} · {n(as_linha, 3)} · ({n(x2, 3)} − {n(d_linha, 2)})²" if as_linha else ""),
           iii, "cm⁴", 0),
        eq("Rigidez equivalente de Branson", "(EI)eq", "Ecs · [(Mr/Ma)³ · Ic + (1 − (Mr/Ma)³) · III] ≤ Ecs · Ic",
           f"{n(ecs, 1)} · [{n(r, 4)} · {n(ic, 0)} + {n(1 - r, 4)} · {n(iii, 0)}]",
           milhar(rigidez), "kN·cm²", nota="NBR 6118, 17.3.2.1.1"),
    ]
    return passos


def passos_flecha_diferida(t0: float, fator: float, rho_linha: float = 0.0) -> list[Passo]:
    xi0 = flecha.coeficiente_tempo(t0)
    passos = [
        eq("Coeficiente de fluência na aplicação da carga", "ξ(t0)", "0,68 · 0,996^t0 · t0^0,32",
           f"0,68 · 0,996^{n(t0, 1)} · {n(t0, 1)}^0,32", xi0, "", 3, nota="t0 em meses; ξ(t ≥ 70 meses) = 2"),
    ]
    if rho_linha:
        passos.append(eq("Fator da flecha diferida", "αf", "[ξ(∞) − ξ(t0)] / (1 + 50 · ρ')",
                         f"(2 − {n(xi0, 3)}) / (1 + 50 · {n(rho_linha, 5)})", fator, "", 3,
                         nota="NBR 6118, 17.3.2.1.2"))
    else:
        passos.append(eq("Fator da flecha diferida", "αf", "[ξ(∞) − ξ(t0)] / (1 + 50 · ρ')",
                         f"(2 − {n(xi0, 3)}) / (1 + 50 · 0)", fator, "", 3,
                         nota="NBR 6118, 17.3.2.1.2 (sem armadura comprimida, ρ' = 0)"))
    return passos


def passos_flecha_total(imediata: float, fator: float, total: float, vao: float, divisor: float,
                        limite: float, atende: bool, balanco: bool = False) -> list[Passo]:
    vao_txt = "2 · l (balanço)" if balanco else "l"
    return [
        eq("Flecha total", "at", "ai · (1 + αf)", f"{n(imediata, 3)} · (1 + {n(fator, 3)})", total, "cm", 3),
        eq("Flecha limite", "alim", f"{vao_txt} / {divisor:g}", f"{n(vao, 1)} / {divisor:g}", limite, "cm", 2,
           nota="NBR 6118, tabela 13.3 (aceitabilidade sensorial)"),
        Passo("Verificação", resultado=(f"at = {n(total, 2)} ≤ {n(limite, 2)} cm → atende" if atende
                                        else f"at = {n(total, 2)} > {n(limite, 2)} cm → não atende"),
              alerta=not atende),
    ]
