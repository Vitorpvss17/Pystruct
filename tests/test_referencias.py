"""Referências no formato da ABNT NBR 6023:2018 e aba "Referências"."""
import re

import pytest

from pystruct import referencias as refs
from pystruct.app.main import TELAS
from pystruct.app.tela_referencias import TelaReferencias


def test_ordem_alfabetica():
    # NBR 6023, 9.1: em ordem alfabética de autoria e, para a mesma autoria, de título e data
    chaves = [(r.autoria.upper(), r.titulo.upper(), r.resto) for r in refs.REFERENCIAS]
    assert chaves == sorted(chaves)


@pytest.mark.parametrize("r", refs.REFERENCIAS, ids=lambda r: r.chave)
def test_elementos_essenciais(r):
    # autoria em maiúsculas, título, local: editora, data e ponto final
    sobrenome = r.autoria.split(",")[0]
    assert sobrenome == sobrenome.upper()
    assert re.search(r"\b(19|20)\d{2}\b", r.resto)
    assert r.texto.endswith(".")
    assert "  " not in r.texto and ". ." not in r.texto and ".." not in r.texto
    assert r.abas and all(a in {t.titulo for t, _ in TELAS} for a in r.abas)


def test_exemplo_formatado():
    assert refs.POR_CHAVE["lajes"].texto == (
        "BASTOS, Paulo Sérgio dos Santos. Lajes de concreto. Bauru: UNESP, 2005. "
        "Notas de aula da disciplina 1288 - Estruturas de Concreto I."
    )


def test_cada_aba_de_calculo_tem_norma_e_fonte():
    for aba in ("Rampa", "Escada", "Viga", "Laje", "Pavimento"):
        chaves = [r.chave for r in refs.da_aba(aba)]
        assert "nbr6118" in chaves and len(chaves) >= 2


def test_lista_completa_para_copiar():
    texto = refs.lista_completa()
    assert texto.count("\n\n") == len(refs.REFERENCIAS) - 1


def test_aba_no_menu_com_titulo_em_negrito():
    assert TELAS[-1][0] is TelaReferencias
    tela = TelaReferencias()
    textos = [c for c in tela.raiz.controls[3].content.controls]
    assert len(textos) == len(refs.REFERENCIAS)
    spans = textos[0].controls[0].spans
    assert spans[1].text == "NBR 6118" and spans[1].style.weight is not None


def test_memorias_usam_as_referencias_abnt():
    from pystruct.app.tela_laje_inclinada import TelaEscada
    assert refs.POR_CHAVE["melges"].texto in TelaEscada.referencias
