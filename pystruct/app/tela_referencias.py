"""Aba com as referências usadas no programa (ABNT NBR 6023:2018)."""
from __future__ import annotations

import flet as ft

from .. import referencias as refs


def _texto_abnt(r: refs.Referencia) -> ft.Text:
    antes, titulo, depois = r.partes
    return ft.Text(
        spans=[ft.TextSpan(antes), ft.TextSpan(titulo, ft.TextStyle(weight=ft.FontWeight.BOLD)),
               ft.TextSpan(depois)],
        selectable=True,
    )


class TelaReferencias:
    titulo = "Referências"

    def __init__(self):
        itens: list[ft.Control] = []
        for r in refs.REFERENCIAS:
            itens.append(ft.Column([
                _texto_abnt(r),
                ft.Text(f"Uso no Pystruct: {r.uso} Abas: {', '.join(r.abas)}.",
                        size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ], spacing=4))
        self.raiz = ft.Column(
            [
                ft.Text("Referências", theme_style=ft.TextThemeStyle.HEADLINE_SMALL),
                ft.Text("Obras usadas no cálculo e na validação do programa, no formato da ABNT NBR 6023:2018.",
                        color=ft.Colors.ON_SURFACE_VARIANT),
                ft.OutlinedButton("Copiar a lista", icon=ft.Icons.CONTENT_COPY, on_click=self.copiar),
                ft.Container(ft.Column(itens, spacing=20), padding=ft.Padding.only(top=8)),
                ft.Text(refs.NOTA_APUD, size=12, italic=True, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    async def copiar(self, e: ft.Event) -> None:
        await ft.Clipboard().set(refs.lista_completa())
        e.control.page.show_dialog(ft.SnackBar(ft.Text("Referências copiadas")))
