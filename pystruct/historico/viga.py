"""Histórico da viga: análise contínua e dimensionamento da seção."""
from __future__ import annotations

from ..calculo import armadura, cisalhamento, flecha, flecha_viga, viga, viga_continua
from ..calculo.armadura import DIAMETRO_BRITA
from .base import Etapa, Passo, eq, n
from .comum import (passo_area_barra, passo_as_min, passo_md, passos_cisalhamento, passos_flecha_diferida,
                    passos_flecha_total, passos_flexao, passos_materiais, passos_rigidez)


def _g(valor: float) -> str:
    """Número com 4 algarismos significativos (notação científica se preciso)."""
    return f"{valor:.4g}".replace(".", ",")


def _p(valor: float, g: bool = False) -> str:
    """Número entre parênteses quando negativo, para entrar numa soma."""
    texto = _g(valor) if g else n(valor, 3)
    return f"({texto})" if texto.startswith("-") else texto


def _vetor(valores) -> str:
    return "[" + " ; ".join(n(float(v), 3) for v in valores) + "]"


def _matriz(m) -> str:
    return "[" + " | ".join(" ".join(_g(float(v)) for v in linha) for linha in m) + "]"


def historico_analise(res: viga_continua.ResultadoViga, E: float, I: float) -> list[Etapa]:
    """Método dos deslocamentos (ver `viga_continua.analisar`)."""
    n_vaos = res.n_vaos
    etapas = []
    balancos = []
    for lado, b in (("esquerdo", res.balanco_esq), ("direito", res.balanco_dir)):
        if b is not None:
            balancos.append(eq(f"Momento do balanço {lado} no apoio", "M", "−q · a² / 2",
                               f"−{n(b.q, 2)} · {n(b.L, 2)}² / 2", b.momento_apoio, "kN·m", 3,
                               nota="balanço isostático: o momento no apoio extremo é conhecido"))
    if balancos:
        etapas.append(Etapa("Balanços", balancos))

    fem = []
    for k, (esq, dir_) in enumerate(res.momentos_engastamento):
        m = res.q[k] * res.L[k] ** 2 / 12
        if n_vaos == 1:
            nota = "vão único: extremidades com os momentos dos balanços (zero sem balanço)"
        elif k == 0:
            nota = ("vão extremo rotulado-engastado: a extremidade esquerda é liberada até o momento do balanço "
                    "e metade da diferença passa para a direita (sem balanço, M dir = −q·L²/8)")
        elif k == n_vaos - 1:
            nota = ("vão extremo engastado-rotulado: a extremidade direita é liberada até o momento do balanço "
                    "e metade da diferença passa para a esquerda (sem balanço, M esq = q·L²/8)")
        else:
            nota = "vão interno biengastado: ± q·L²/12"
        fem.append(Passo(
            f"Vão {k + 1} (q = {n(res.q[k], 2)} kN/m, L = {n(res.L[k], 2)} m)",
            "q · L² / 12",
            f"{n(res.q[k], 2)} · {n(res.L[k], 2)}² / 12 = {n(m, 3)} kN·m",
            f"M esq = {n(esq, 3)} kN·m ; M dir = {n(dir_, 3)} kN·m",
            nota,
        ))
    etapas.append(Etapa("Momentos de engastamento perfeito", fem))

    if n_vaos > 1:
        ei = E * I
        rig = [Passo("Rigidez de cada barra",
                     "vão extremo: 3·EI/L ; vão interno: 4·EI/L na extremidade e 2·EI/L transmitido",
                     f"EI = {_g(E)} · {_g(I)} = {_g(ei)}")]
        rig += [
            Passo("Matriz de rigidez K (rotações dos apoios internos)", resultado=f"K = {_matriz(res.rigidez)}"),
            Passo("Vetor β (soma dos momentos de engastamento em cada apoio interno)",
                  resultado=f"β = {_vetor(res.beta)} kN·m"),
            Passo("Rotações dos apoios", "K · D = −β", resultado=f"D = {_matriz([res.deslocabilidades])} rad",
                  nota="com seção constante, EI se cancela e não altera os esforços"),
        ]
        etapas.append(Etapa("Sistema de equações do método dos deslocamentos", rig))

    apoios = []
    ei = E * I
    D = [float(v) for v in res.deslocabilidades]
    for k in range(1, n_vaos):
        comp, m_dir = res.L[k - 1], res.momentos_engastamento[k - 1][1]
        if k == 1:
            formula = f"M{k + 1} = M dir,{k} + 3·EI/L{k} · D{k}"
            calculo = f"M{k + 1} = {n(m_dir, 3)} + 3 · {_g(ei)} / {n(comp, 2)} · {_p(D[0], g=True)}"
        else:
            formula = f"M{k + 1} = M dir,{k} + 2·EI/L{k} · D{k - 1} + 4·EI/L{k} · D{k}"
            calculo = (f"M{k + 1} = {n(m_dir, 3)} + 2 · {_g(ei)} / {n(comp, 2)} · {_p(D[k - 2], g=True)} + "
                       f"4 · {_g(ei)} / {n(comp, 2)} · {_p(D[k - 1], g=True)}")
        apoios.append(Passo(f"Apoio {k + 1}", formula, calculo, f"M{k + 1} = {n(res.momentos_apoio[k], 3)} kN·m",
                            "momento final na extremidade direita do vão à esquerda do apoio"))
    if apoios:
        etapas.append(Etapa("Momentos nos apoios internos", apoios))

    vaos = []
    for k in range(n_vaos):
        q, comp = res.q[k], res.L[k]
        m1, m2 = res.momentos_apoio[k], res.momentos_apoio[k + 1]
        v = res.cortantes[k]
        x = res.posicoes_maximo[k]
        vaos += [
            eq(f"Vão {k + 1}: cortante no apoio esquerdo", "V", "q · L / 2 + (M dir − M esq) / L",
               f"{n(q, 2)} · {n(comp, 2)} / 2 + ({n(m2, 3)} − {_p(m1)}) / {n(comp, 2)}", v, "kN", 3),
            eq(f"Vão {k + 1}: posição do momento máximo", "x", "V / q", f"{n(v, 3)} / {n(q, 2)}", x, "m", 3,
               nota="cortante nulo; limitado ao vão"),
            eq(f"Vão {k + 1}: momento positivo máximo", "M+", "M esq + V · x − q · x² / 2",
               f"{n(m1, 3)} + {_p(v)} · {n(x, 3)} − {n(q, 2)} · {n(x, 3)}² / 2", res.momentos_positivos[k],
               "kN·m", 3),
        ]
    etapas.append(Etapa("Cortantes e momentos positivos", vaos))

    reacoes = []
    for k, r in enumerate(res.reacoes):
        reacoes.append(Passo(f"Apoio {k + 1}", "R = V à direita − V à esquerda",
                             resultado=f"R{k + 1} = {n(r, 3)} kN"))
    reacoes.append(Passo("Conferência do equilíbrio", resultado=(
        f"ΣR = {n(sum(res.reacoes), 3)} kN ; Σcargas = "
        f"{n(sum(q * l for q, l in zip(res.q, res.L)) + sum(b.q * b.L for b in (res.balanco_esq, res.balanco_dir) if b), 3)} kN")))
    etapas.append(Etapa("Reações de apoio", reacoes))
    return etapas


def _passos_camadas(dados: viga.DadosSecaoViga, res: viga.ResultadoSecaoViga) -> list[Passo]:
    dist = res.distribuicao
    phi = dados.fil
    area = armadura.area_barra(dados.bitola)
    livre = dados.base + dist.ah - 2 * dados.c - 2 * dados.fit
    return [
        passo_area_barra(dados.bitola),
        eq("Número de barras", "n", "⌈As / Aφ⌉", f"⌈{n(res.flexao.as_adotada, 3)} / {n(area, 3)}⌉",
           f"{dist.n_barras} φ {n(dados.bitola, 1)} mm"),
        eq("Espaçamento horizontal livre mínimo", "ah", "máx(2 cm ; φ ; 1,2 · dmáx)",
           f"máx(2 ; {n(phi, 2)} ; 1,2 · {n(DIAMETRO_BRITA, 1)})", dist.ah, "cm", 2,
           nota="NBR 6118, 18.3.2.2 (brita 1, dmáx = 1,9 cm)"),
        eq("Espaçamento vertical livre mínimo", "av", "máx(2 cm ; φ ; 0,5 · dmáx)",
           f"máx(2 ; {n(phi, 2)} ; 0,5 · {n(DIAMETRO_BRITA, 1)})", dist.av, "cm", 2),
        eq("Barras por camada", "nc", "⌊(bw + ah − 2c − 2φt) / (ah + φ)⌋",
           f"⌊{n(livre, 2)} / ({n(dist.ah, 2)} + {n(phi, 2)})⌋", f"{dist.barras_por_camada} barras"),
        eq("Número de camadas", "camadas", "⌈n / nc⌉", f"⌈{dist.n_barras} / {dist.barras_por_camada}⌉",
           f"{dist.n_camadas} (" + " + ".join(str(b) for b in dist.barras_em_cada_camada()) + " barras)"),
    ]


def historico_secao(
    dados: viga.DadosSecaoViga, res: viga.ResultadoSecaoViga,
    estribos: tuple[float, float, int, cisalhamento.ResultadoCisalhamento, tuple[float, float] | None] | None = None,
    flecha_vao: tuple[flecha_viga.ResultadoFlechaViga, flecha_viga.DadosFlechaViga, viga_continua.ResultadoViga, int]
    | None = None,
) -> list[Etapa]:
    """Flexão, camadas, estribos e flecha.

    `estribos` = (Vk, aço do estribo, ramos, resultado, (q, largura do apoio) ou None);
    `flecha_vao` = (resultado, dados, análise, vão).
    """
    fl, dist = res.flexao, res.distribuicao
    h, c, fit, phi = dados.altura, dados.c, dados.fit, dados.fil
    secao_passos = [
        eq("Altura útil com uma camada", "d", "h − c − φt − φl/2",
           f"{n(h, 1)} − {n(c, 2)} − {n(fit, 2)} − {n(phi, 2)}/2", res.d_uma_camada, "cm", 2),
        eq("Posição da armadura comprimida", "d'", "c + φt + φl/2", f"{n(c, 2)} + {n(fit, 2)} + {n(phi, 2)}/2",
           res.d_linha, "cm", 2),
        passo_as_min(dados.base, h, dados.fck),
    ]
    if res.d < res.d_uma_camada - 1e-9:
        primeira = c + fit + phi / 2
        passo = phi + dist.av
        camadas = dist.barras_em_cada_camada()
        termos = " + ".join(f"{b} · {n(primeira + i * passo, 2)}" for i, b in enumerate(camadas))
        acg = h - res.d
        secao_passos += [
            eq("Centro de gravidade das camadas", "acg", "Σ(ni · yi) / Σni", f"({termos}) / {sum(camadas)}", acg,
               "cm", 2, nota=f"as barras não cabem numa camada: yi = c + φt + φl/2 + i · (φl + av)"),
            eq("Altura útil até o CG das barras", "d", "h − acg", f"{n(h, 1)} − {n(acg, 2)}", res.d, "cm", 2,
               nota="a seção é redimensionada com o novo d até a distribuição não mudar"),
        ]
    etapas = [
        Etapa("Esforço de cálculo", [passo_md(dados.mk)]),
        Etapa("Materiais", passos_materiais(dados.fck, dados.ca)),
        Etapa("Altura útil e armadura mínima", secao_passos),
        Etapa("Flexão", passos_flexao(res.md, res.d, dados.base, fl, d_linha=res.d_linha)),
        Etapa("Distribuição das barras", _passos_camadas(dados, res)),
    ]
    taxa = [Passo("Taxa máxima de armadura", "As + A's ≤ 0,04 · bw · h",
                  f"{n(fl.as_adotada, 3)} + {n(fl.as_comp, 3)} ≤ 0,04 · {n(dados.base, 1)} · {n(h, 1)} "
                  f"= {n(res.as_max, 2)} cm²",
                  f"As + A's = {n(fl.as_adotada + fl.as_comp, 3)} cm² "
                  + ("→ ok" if res.taxa_maxima_ok else "→ acima do máximo: aumente a seção"),
                  "NBR 6118, 17.3.5.2.4", alerta=not res.taxa_maxima_ok)]
    if fl.armadura_dupla:
        taxa.insert(0, eq("Barras comprimidas", "n'", "⌈A's / Aφ⌉",
                          f"⌈{n(fl.as_comp, 3)} / {n(armadura.area_barra(dados.bitola), 3)}⌉",
                          f"{res.n_barras_comp} φ {n(dados.bitola, 1)} mm"))
    etapas[-1].passos += taxa

    if estribos is not None:
        vk, ca_estribo, ramos, est, reducao = estribos
        modelo = "Modelo I" if est.modelo == 1 else f"Modelo II, θ = {n(est.theta, 1)}°"
        etapas.append(Etapa(f"Força cortante ({modelo})", passos_cisalhamento(
            vk, dados.fck, dados.base, res.d, ca_estribo, fit, ramos, c, est, reducao)))
    if flecha_vao is not None:
        etapas.append(_etapa_flecha(*flecha_vao))
    return etapas


def _etapa_flecha(f: flecha_viga.ResultadoFlechaViga, d: flecha_viga.DadosFlechaViga,
                  analise: viga_continua.ResultadoViga, vao: int) -> Etapa:
    q = analise.q[vao]
    passos = [
        eq("Fator da combinação quase permanente", "fqp", "1 − (1 − ψ2) · fração variável",
           f"1 − (1 − {n(d.psi2, 2)}) · {n(d.fracao_variavel, 2)}", f.fator_qp, "", 3,
           nota="análise linear: os esforços quase permanentes são os da análise multiplicados por fqp"),
        eq("Carga quase permanente", "pqp", "fqp · q", f"{n(f.fator_qp, 3)} · {n(q, 2)}", f.p_qp, "kN/m", 3),
        Passo("Momentos quase permanentes nos apoios",
              resultado=f"M esq = {n(f.m_esq, 3)} kN·m ; M dir = {n(f.m_dir, 3)} kN·m"),
        eq("Momento positivo quase permanente", "Ma", "fqp · M+",
           f"{n(f.fator_qp, 3)} · {n(analise.momentos_positivos[vao], 3)}", f.ma, "kN·m", 3),
        *passos_rigidez(d.fck, d.alfa_agregado, d.base, d.altura, d.ca, f.ma, f.mr, f.rigidez,
                        d.as_tracao, d.d, d.as_comp, d.d_linha),
        Passo("Flecha imediata (linha elástica do vão com os momentos dos apoios)",
              "a(x) = [p·x·(L³ − 2L·x² + x³)/24 + Mesq·x·(L − x)·(2L − x)/(6L) + Mdir·x·(L² − x²)/(6L)] / (EI)eq",
              f"máximo em x = {n(f.posicao, 3)} m",
              f"ai = {n(f.imediata, 3)} cm",
              "p em kN/cm, L e x em cm, momentos em kN·cm"),
        eq("Taxa de armadura comprimida", "ρ'", "A's / (b · d)", f"{n(d.as_comp, 3)} / ({n(d.base, 1)} · {n(d.d, 2)})",
           f.rho_linha, "", 5),
        *passos_flecha_diferida(d.idade_carga, f.fator_diferida, f.rho_linha),
        *passos_flecha_total(f.imediata, f.fator_diferida, f.total, f.vao, d.limite_flecha, f.limite, f.atende),
    ]
    return Etapa(f"Flecha do vão {vao + 1}", passos)
