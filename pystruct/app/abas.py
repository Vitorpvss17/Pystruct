"""As telas do app e qual delas está aberta."""
from __future__ import annotations

import flet as ft


class Abas:
    def __init__(self, classes: list[type]):
        # as telas são criadas uma vez, para não perder o que foi digitado ao trocar de aba
        self.telas = [classe() for classe in classes]
        self.indice = 0
        self.menu: ft.NavigationRail | ft.NavigationBar | None = None
        self.conteudo = ft.Container(self.telas[0].raiz, expand=True, padding=16)

    @property
    def atual(self):
        return self.telas[self.indice]

    def salvaveis(self) -> dict[str, object]:
        """Telas que podem virar projeto, pela chave gravada no projeto."""
        return {t.chave: t for t in self.telas if hasattr(t, "exportar")}

    def mostrar(self, indice: int) -> None:
        self.indice = indice
        self.conteudo.content = self.atual.raiz
        if self.menu is not None:
            self.menu.selected_index = indice

    def trocar(self, antiga, nova) -> None:
        """Põe uma tela preenchida no lugar de outra da mesma estrutura."""
        indice = self.telas.index(antiga)
        self.telas[indice] = nova
        if indice == self.indice:
            self.mostrar(indice)
