"""Script (.scr) do AutoCAD com o desenho da seção transversal da viga."""
from __future__ import annotations

from ..calculo.armadura import DistribuicaoViga
from ..calculo.detalhamento_laje import quadro_de_barras


def _retangulo(x1: float, y1: float, x2: float, y2: float) -> str:
    return f"_RECTANGLE\n{x1},{y1}\n{x2},{y2}\n"


def _circulo(x: float, y: float, r: float) -> str:
    return f"_CIRCLE\n{x},{y}\n{r}\n"


def script_secao_viga(
    base: float,
    altura: float,
    c: float,
    fit: float,
    bitola_mm: float,
    distribuicao: DistribuicaoViga,
) -> str:
    """Desenha forma, cobrimento, estribo e barras longitudinais (medidas em cm)."""
    phi = bitola_mm / 10
    raio = phi / 2
    face_estribo = c + fit

    partes = [
        _retangulo(0, 0, base, altura),                                   # forma
        _retangulo(c, c, base - c, altura - c),                           # cobrimento
        _retangulo(face_estribo, face_estribo, base - face_estribo, altura - face_estribo),  # estribo
    ]

    y = face_estribo + raio
    for n_barras in distribuicao.barras_em_cada_camada():
        x = face_estribo + raio
        for _ in range(n_barras):
            partes.append(_circulo(x, y, raio))
            x += distribuicao.ah + phi
        y += distribuicao.av + phi

    return "".join(partes)


# armação da laje

ALTURA_TEXTO = 8.0      # cm no desenho (escala 1:1 em cm)
TAMANHO_GANCHO = 6.0    # cm: traço que representa o gancho em planta


def _linha(x1: float, y1: float, x2: float, y2: float) -> str:
    return f"_LINE\n{x1:.1f},{y1:.1f}\n{x2:.1f},{y2:.1f}\n\n"


def _texto(x: float, y: float, valor: str, rotacao: float = 0.0, altura: float = ALTURA_TEXTO) -> str:
    return f"_TEXT\n{x:.1f},{y:.1f}\n{altura:g}\n{rotacao:g}\n{valor}\n"


def script_armacao_laje(horizontal: float, vertical: float, posicoes: list, massas: dict[float, float]) -> str:
    """Planta da armação da laje (cm): contorno, uma barra de cada posição com o rótulo e o quadro de barras.

    `posicoes` são `detalhamento_laje.Posicao`; os ganchos aparecem como traços nas pontas.
    """
    return script_armacao_pavimento([(0, 0, horizontal, vertical)], posicoes, massas)


def script_armacao_pavimento(retangulos: list[tuple[float, float, float, float]], posicoes: list,
                             massas: dict[float, float]) -> str:
    """Armação de uma ou mais lajes (cm); no quadro, posições de mesmo número são somadas."""
    partes = [_retangulo(*r) for r in retangulos]
    for p in posicoes:
        x1, y1, x2, y2 = p.trecho
        partes.append(_linha(x1, y1, x2, y2))
        horizontal_ = abs(y2 - y1) < abs(x2 - x1)
        if p.negativa:
            for x, y in ((x1, y1), (x2, y2)):
                if horizontal_:
                    partes.append(_linha(x, y, x, y - TAMANHO_GANCHO))
                else:
                    partes.append(_linha(x, y, x + TAMANHO_GANCHO, y))
        # como na tela: rótulo das positivas a 65% da barra, para não cruzar com a outra direção
        t = 0.5 if p.negativa else 0.65
        x, y = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
        if horizontal_:
            partes.append(_texto(x - 4 * ALTURA_TEXTO, y + ALTURA_TEXTO / 2, p.rotulo))
        else:
            partes.append(_texto(x - ALTURA_TEXTO / 2, y - 4 * ALTURA_TEXTO, p.rotulo, 90))

    # quadro de barras à direita das lajes
    direita = max([r[2] for r in retangulos] + [max(p.trecho[0], p.trecho[2]) for p in posicoes])
    x0 = direita + 60
    y = max(r[3] for r in retangulos)
    linhas = ["QUADRO DE BARRAS", "N   ø (mm)   Quant.   C unit. (cm)   C total (m)"]
    linhas += [f"N{l.numero}   {l.bitola:g}   {l.quantidade}   {l.comprimento:.0f}   {l.total:.2f}"
               for l in quadro_de_barras(posicoes)]
    linhas += [f"ø {bitola:g} mm: {massa:.1f} kg" for bitola, massa in massas.items()]
    linhas.append(f"Total: {sum(massas.values()):.1f} kg")
    for texto in linhas:
        partes.append(_texto(x0, y, texto))
        y -= 1.8 * ALTURA_TEXTO
    return "".join(partes)
