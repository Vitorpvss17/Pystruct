"""Estrutura do histórico de cálculo e formatação dos números."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..formatacao import formatar


@dataclass
class Passo:
    """Um passo do cálculo: a fórmula, a fórmula com os números e o resultado.

    Cada texto já traz o símbolo calculado (ex.: "fcd = fck / γc"); `nota` explica
    o critério ou cita a fonte. Passos só de decisão podem ter apenas o resultado.
    """
    titulo: str
    formula: str = ""
    calculo: str = ""
    resultado: str = ""
    nota: str = ""
    alerta: bool = False

    def linhas(self) -> list[str]:
        return [t for t in (self.formula, self.calculo, self.resultado) if t]


@dataclass
class Etapa:
    titulo: str
    passos: list[Passo] = field(default_factory=list)


def n(valor: float, casas: int = 2) -> str:
    """Número com vírgula decimal; -0,00 vira 0,00."""
    texto = formatar(valor, casas)
    return texto[1:] if texto.startswith("-") and not texto.strip("-0,") else texto


def milhar(valor: float) -> str:
    """Inteiro com ponto de milhar (ex.: 1.234.567)."""
    return f"{valor:,.0f}".replace(",", ".")


def eq(titulo: str, simbolo: str, formula: str, calculo: str, valor: float | str, unidade: str = "",
       casas: int = 2, nota: str = "", alerta: bool = False) -> Passo:
    """Passo "símbolo = fórmula / símbolo = números / símbolo = resultado"."""
    resultado = n(valor, casas) if isinstance(valor, (int, float)) else valor
    return Passo(
        titulo,
        f"{simbolo} = {formula}" if formula else "",
        f"{simbolo} = {calculo}" if calculo else "",
        f"{simbolo} = {resultado} {unidade}".rstrip(),
        nota,
        alerta,
    )


def prefixar(prefixo: str, etapas: list[Etapa]) -> list[Etapa]:
    """Etapas com o nome de um elemento antes do título (ex.: lajes do pavimento)."""
    return [Etapa(f"{prefixo} - {e.titulo}", e.passos) for e in etapas]


def texto_historico(etapas: list[Etapa], recuo: str = "  ") -> list[str]:
    """Linhas de texto do histórico, numeradas, para a memória de cálculo."""
    texto: list[str] = []
    for i, etapa in enumerate(etapas, 1):
        texto += ["", f"{i}. {etapa.titulo.upper()}"]
        for j, passo in enumerate(etapa.passos, 1):
            marca = "  (!)" if passo.alerta else ""
            texto.append(f"{recuo}{i}.{j} {passo.titulo}{marca}")
            texto += [f"{recuo * 3}{linha}" for linha in passo.linhas()]
            if passo.nota:
                texto.append(f"{recuo * 3}[{passo.nota}]")
    return texto
