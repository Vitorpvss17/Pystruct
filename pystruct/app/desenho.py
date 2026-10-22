"""Base dos desenhos no canvas do Flet: canvas redimensionável, traços e textos."""
from __future__ import annotations

from collections.abc import Callable

import flet as ft
import flet.canvas as cv

COR_TEXTO = ft.Colors.ON_SURFACE_VARIANT


def traco(cor: str, espessura: float = 1.5, tracejado: list[float] | None = None) -> ft.Paint:
    return ft.Paint(color=cor, stroke_width=espessura, style=ft.PaintingStyle.STROKE,
                    stroke_dash_pattern=tracejado)


def texto(x: float, y: float, valor: str, alinhamento: ft.Alignment, cor: str = COR_TEXTO) -> cv.Text:
    return cv.Text(x, y, valor, style=ft.TextStyle(size=11, color=cor), alignment=alinhamento)


class Desenho(ft.Container):
    """Canvas de altura fixa que redesenha quando a largura muda."""

    def __init__(self, altura: float, desenhar: Callable[[float, float], list[cv.Shape]]):
        self.canvas = cv.Canvas(expand=True, on_resize=self._redimensionar)
        super().__init__(self.canvas, height=altura)
        self.desenhar = desenhar
        self.largura = 600.0  # até o primeiro evento de redimensionamento
        self.atualizar()

    def _redimensionar(self, e: cv.CanvasResizeEvent) -> None:
        self.largura = e.width
        self.atualizar()

    def atualizar(self) -> None:
        self.canvas.shapes = self.desenhar(self.largura, self.height)
