"""Detalhamento da armação de um pavimento de lajes maciças.

Critérios de BASTOS, Lajes de Concreto (2005), itens 3.12 e 3.18.8 (Figuras 62 e 63):

- positivas e distribuição: as de cada laje (`detalhamento_laje`), com os
  positivos já compatibilizados;
- negativas nas bordas comuns: uma posição por trecho comum, no arranjo 3 da
  Figura 28 (barras iguais, alternadas), com trecho reto 1,5·(0,25·lx + lb,nec)
  (Eq. 65), lx o maior dos menores vãos das duas lajes (Eq. 63) e gancho de
  h − 2c de cada laje na sua ponta; lb,nec com a armadura do trecho;
- balanço engastado na vizinha: a barra vai da ponta do balanço (menos o
  cobrimento) até max(l, 0,25·lx + lb,nec) dentro da vizinha (Figura 63, N13);
- borda engastada sem vizinha: a negativa da laje isolada;
- barras iguais (bitola, espaçamento, comprimento e ganchos) recebem o mesmo
  número, somado no quadro de barras (Tabela 7).

Coordenadas em cm na planta do pavimento (as da entrada, em m, × 100).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import detalhamento_laje as dl
from . import laje, pavimento
from .laje import E, L

FATOR_ARRANJO_3 = 1.5  # Eq. 65
POSICAO_NEGATIVA = 0.75  # barra representativa a 75% do trecho comum, longe das positivas


@dataclass
class NegativaComum:
    """Negativa de um trecho comum a duas lajes, com os valores do cálculo do comprimento."""
    compatibilizacao: pavimento.Compatibilizacao
    posicao: dl.Posicao
    laje_armadura: str   # laje de menor d, cuja armadura vale no trecho
    lx: float            # maior dos menores vãos (cm), Eq. 63
    lb: float            # comprimento de ancoragem básico (cm)
    lb_nec: float        # cm
    extensao: float      # 0,25·lx + lb,nec (cm)
    balanco: str | None = None  # nome da laje em balanço, quando a barra vai até a ponta dela


@dataclass
class ArmacaoPavimento:
    posicoes: list[dl.Posicao]
    negativas: list[NegativaComum]

    @property
    def quadro(self) -> list[dl.LinhaQuadro]:
        return dl.quadro_de_barras(self.posicoes)

    @property
    def massas(self) -> dict[float, float]:
        return dl.massa_por_bitola(self.posicoes)


def _transladar(p: dl.Posicao, nome: str, x0: float, y0: float) -> dl.Posicao:
    a, b, c, d = p.trecho
    return replace(p, descricao=f"{nome}: {p.descricao}", trecho=(a + x0, b + y0, c + x0, d + y0))


def _resultado_compatibilizado(item: pavimento.LajeCompatibilizada) -> laje.ResultadoLaje:
    """Resultado da laje com as armaduras positivas compatibilizadas."""
    r = item.resultado
    regiao = replace(r.regiao_parede, positivo_x=item.positivo_parede) if r.regiao_parede else None
    return replace(r, positivo_x=item.positivo_x, positivo_y=item.positivo_y, regiao_parede=regiao)


def _balanco(lp: pavimento.LajePavimento, res: laje.ResultadoLaje, borda: str) -> bool:
    """A laje é um balanço engastado nesta borda da planta."""
    return res.uma_direcao and L in (res.x1, res.x2) and getattr(lp.dados, pavimento.ENTRADA[borda]) == E


def _gancho(dados: laje.DadosLaje) -> float:
    return max(dados.espessura - 2 * dados.c, 0.0)


def _negativa(c: pavimento.Compatibilizacao, por_nome: dict[str, pavimento.LajePavimento],
              res: pavimento.ResultadoPavimento) -> NegativaComum | None:
    if c.secao is None or not c.secao.armadura.permitido:
        return None
    ra, rb = res.lajes[c.laje_a].resultado, res.lajes[c.laje_b].resultado
    nome_arm = min((c.laje_a, c.laje_b), key=lambda n: res.lajes[n].resultado.d)
    dados = por_nome[nome_arm].dados
    lx = max(ra.lx, rb.lx) * 100
    lb = dl.comprimento_ancoragem(dados.bitola, dados.fck, dados.ca)
    lb_nec = dl.ancoragem_necessaria(c.secao, dados.bitola, dados.fck, dados.ca)
    ext = 0.25 * lx + lb_nec

    vertical = c.borda_a in ("esquerda", "direita")  # borda vertical: barras horizontais
    # laje "antes" (à esquerda ou embaixo) e "depois" do apoio
    antes, depois = (c.laje_a, c.laje_b) if c.borda_a in ("direita", "superior") else (c.laje_b, c.laje_a)
    borda_antes = "direita" if vertical else "superior"
    borda_depois = pavimento.OPOSTA[borda_antes]
    linha = c.linha * 100
    balanco = None
    for nome, borda in ((antes, borda_antes), (depois, borda_depois)):
        if _balanco(por_nome[nome], res.lajes[nome].resultado, borda):
            balanco = nome
    if balanco is not None:
        lp = por_nome[balanco]
        l_bal = res.lajes[balanco].resultado.lx * 100
        x0, y0, x1, y1 = (v * 100 for v in lp.retangulo)
        dentro = max(l_bal, ext)  # na vizinha
        if balanco == antes:  # balanço à esquerda/embaixo: ponta em x0/y0
            ponta = (x0 if vertical else y0) + lp.dados.c
            u1, u2 = ponta, linha + dentro
        else:
            ponta = (x1 if vertical else y1) - lp.dados.c
            u1, u2 = linha - dentro, ponta
    else:
        u1, u2 = linha - FATOR_ARRANJO_3 * ext / 2, linha + FATOR_ARRANJO_3 * ext / 2
    v = c.inicio * 100 + POSICAO_NEGATIVA * (c.fim - c.inicio) * 100
    trecho = (u1, v, u2, v) if vertical else (v, u1, v, u2)
    arm = c.secao.armadura
    regioes = [r for r in (c.regiao_a, c.regiao_b) if r]
    descricao = f"{c.laje_a}/{c.laje_b}: Negativa" + (f" ({regioes[0]})" if regioes else "")
    descricao += ", até a ponta do balanço" if balanco else ", arranjo 3 (barras alternadas)"
    posicao = dl.Posicao(
        0, descricao, dados.bitola,
        max(math.floor((c.fim - c.inicio) * 100 / arm.espacamento + 1e-9), 1), arm.espacamento,
        u2 - u1, _gancho(por_nome[antes].dados), trecho, gancho_fim=_gancho(por_nome[depois].dados),
    )
    return NegativaComum(c, posicao, nome_arm, lx, lb, lb_nec, ext, balanco)


def _chave(p: dl.Posicao) -> tuple:
    return (p.bitola, round(p.espacamento, 1), round(p.reto), tuple(sorted(round(g, 1) for g in p.ganchos)))


def numerar(posicoes: list[dl.Posicao]) -> list[dl.Posicao]:
    """Numera na ordem da lista; barras iguais recebem o mesmo número."""
    numeros: dict[tuple, int] = {}
    saida = []
    for p in posicoes:
        numero = numeros.setdefault(_chave(p), len(numeros) + 1)
        saida.append(replace(p, numero=numero))
    return saida


def detalhar(lajes: list[pavimento.LajePavimento], res: pavimento.ResultadoPavimento) -> ArmacaoPavimento:
    por_nome = {lp.nome: lp for lp in lajes}
    negativas = [n for c in res.compatibilizacoes if (n := _negativa(c, por_nome, res)) is not None]

    cobertas: dict[str, set[str]] = {lp.nome: set() for lp in lajes}
    for c in res.compatibilizacoes:
        cobertas[c.laje_a].add(c.borda_a)
        cobertas[c.laje_b].add(c.borda_b)

    positivas, isoladas = [], []
    for lp in lajes:
        item = res.lajes[lp.nome]
        engastadas = {b for b in pavimento.BORDAS if getattr(lp.dados, pavimento.ENTRADA[b]) == E}
        livres = engastadas - cobertas[lp.nome]
        for p in dl.detalhar(lp.dados, _resultado_compatibilizado(item), bordas_negativas=livres):
            p = _transladar(p, lp.nome, lp.x * 100, lp.y * 100)
            (isoladas if p.negativa else positivas).append(p)

    posicoes = numerar(positivas + [n.posicao for n in negativas] + isoladas)
    k = len(positivas)
    for i, n in enumerate(negativas):
        n.posicao = posicoes[k + i]
    return ArmacaoPavimento(posicoes, negativas)
