"""Login: fluxo PKCE e sessão, com o Supabase e o armazenamento do aparelho simulados."""
import asyncio
import base64
import json
import time
from urllib.parse import parse_qs, urlsplit

import pytest

from pystruct.app import conta
from pystruct.app.abas import Abas
from pystruct.app.tela_laje_inclinada import TelaRampa
from pystruct.conta import config, http
from pystruct.conta.autenticacao import (
    CHAVE_SESSAO, CHAVE_VERIFICADOR, Autenticacao, ErroLogin, desafio, endereco_limpo,
)

SITE = "https://exemplo.github.io/Pystruct/"
RESPOSTA = {"access_token": "tok", "refresh_token": "ren", "expires_in": 3600,
            "user": {"id": "u1", "email": "ana@exemplo.com", "user_metadata": {"full_name": "Ana"}}}


class Aparelho(dict):
    async def get(self, key):
        return dict.get(self, key)

    async def set(self, key, value):
        self[key] = value

    async def remove(self, key):
        self.pop(key, None)


class Servidor:
    def __init__(self, status=200, resposta=RESPOSTA):
        self.status, self.resposta, self.pedidos = status, resposta, []

    async def __call__(self, url, corpo, cabecalhos):
        self.pedidos.append((url, corpo, cabecalhos))
        if self.status is None:
            raise http.SemConexao("fora do ar")
        return self.status, self.resposta


def montar(servidor=None, aparelho=None):
    servidor, aparelho = servidor or Servidor(), Aparelho() if aparelho is None else aparelho
    return Autenticacao(config.Config("https://x.supabase.co", "publica"), aparelho, servidor), servidor, aparelho


def guardada(expira_em):
    return Aparelho({CHAVE_SESSAO: json.dumps(dict(
        token="velho", renovacao="ren0", expira_em=expira_em, usuario_id="u1", email="ana@exemplo.com"))})


def test_desafio_confere_com_o_exemplo_da_rfc_7636():
    assert desafio("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_endereco_limpo_tira_o_codigo_e_mantem_a_pasta():
    assert endereco_limpo(SITE + "?code=abc#x") == SITE


def test_login_completo_guarda_a_sessao_e_descarta_o_verificador():
    auth, servidor, aparelho = montar()
    destino = urlsplit(asyncio.run(auth.comecar(SITE + "?code=antigo")))
    parametros = {k: v[0] for k, v in parse_qs(destino.query).items()}
    verificador = aparelho[CHAVE_VERIFICADOR]
    assert parametros == {"provider": "google", "redirect_to": SITE,
                          "code_challenge": desafio(verificador), "code_challenge_method": "s256"}
    assert verificador not in destino.query

    sessao = asyncio.run(auth.retomar(SITE + "?code=abc"))
    assert (sessao.email, sessao.nome) == ("ana@exemplo.com", "Ana")
    assert servidor.pedidos[0][1] == {"auth_code": "abc", "code_verifier": verificador}
    assert CHAVE_VERIFICADOR not in aparelho and CHAVE_SESSAO in aparelho

    # recarregar a página com o mesmo código não refaz o login: usa a sessão guardada
    outra, servidor2, _ = montar(aparelho=aparelho)
    assert asyncio.run(outra.retomar(SITE + "?code=abc")).token == "tok"
    assert servidor2.pedidos == []


def test_codigo_que_este_aparelho_nao_pediu_e_ignorado():
    auth, servidor, _ = montar()
    assert asyncio.run(auth.retomar(SITE + "?code=de-outra-pessoa")) is None
    assert servidor.pedidos == []


def test_login_cancelado_avisa_o_usuario():
    auth, _, _ = montar(aparelho=Aparelho({CHAVE_VERIFICADOR: "v"}))
    with pytest.raises(ErroLogin, match="cancelado"):
        asyncio.run(auth.retomar(SITE + "?error=access_denied"))


def test_sessao_vencida_e_renovada():
    auth, servidor, aparelho = montar(aparelho=guardada(time.time() - 1))
    assert asyncio.run(auth.retomar(SITE)).token == "tok"
    assert servidor.pedidos[0][1] == {"refresh_token": "ren0"}
    assert json.loads(aparelho[CHAVE_SESSAO])["renovacao"] == "ren"


def test_renovacao_recusada_apaga_a_sessao_mas_falta_de_rede_nao():
    auth, _, aparelho = montar(Servidor(400, {}), guardada(0))
    with pytest.raises(ErroLogin, match="expirou"):
        asyncio.run(auth.retomar(SITE))
    assert CHAVE_SESSAO not in aparelho

    auth, _, aparelho = montar(Servidor(None), guardada(0))
    with pytest.raises(ErroLogin, match="Sem conexão"):
        asyncio.run(auth.retomar(SITE))
    assert CHAVE_SESSAO in aparelho


def test_sessao_corrompida_e_descartada():
    auth, _, aparelho = montar(aparelho=Aparelho({CHAVE_SESSAO: "{quebrado"}))
    assert asyncio.run(auth.retomar(SITE)) is None
    assert aparelho == {}


def test_sair_apaga_a_sessao_mesmo_sem_rede():
    auth, servidor, aparelho = montar(aparelho=guardada(time.time() + 3600))
    asyncio.run(auth.retomar(SITE))
    servidor.status = None
    asyncio.run(auth.sair())
    assert auth.sessao is None and CHAVE_SESSAO not in aparelho


def test_sem_configuracao_nao_ha_login(monkeypatch):
    monkeypatch.delenv(config.VAR_URL, raising=False)
    monkeypatch.delenv(config.VAR_CHAVE, raising=False)
    assert config.carregar() is None


@pytest.mark.parametrize("chave", [
    "sb_secret_abc",
    "x." + base64.urlsafe_b64encode(b'{"role":"service_role"}').rstrip(b"=").decode() + ".y",
])
def test_chave_secreta_e_recusada(monkeypatch, chave):
    monkeypatch.setenv(config.VAR_URL, "https://x.supabase.co")
    monkeypatch.setenv(config.VAR_CHAVE, chave)
    with pytest.raises(ValueError, match="secreta"):
        config.carregar()


class Pagina:
    web = True
    url = "https://x.github.io/Pystruct/?code=abc"
    appbar = None

    def __init__(self):
        self.chamadas = []

    def update(self):
        self.chamadas.append(("update", self.appbar is not None))

    def run_task(self, tarefa):
        self.chamadas.append(("run_task", tarefa.__name__))


def test_barra_entra_na_pagina_antes_de_retomar_o_login(monkeypatch):
    monkeypatch.setenv(config.VAR_URL, "https://x.supabase.co")
    monkeypatch.setenv(config.VAR_CHAVE, "sb_publishable_x")
    pagina = Pagina()
    conta.instalar(pagina, Abas([TelaRampa]))
    assert pagina.chamadas == [("update", True), ("run_task", "iniciar")]
    assert [link.url for link in pagina.appbar.actions[:2]] == [
        "https://x.github.io/Pystruct/termos.html", "https://x.github.io/Pystruct/privacidade.html"]


def test_sem_configuracao_a_tela_nao_muda(monkeypatch):
    monkeypatch.delenv(config.VAR_URL, raising=False)
    pagina = Pagina()
    conta.instalar(pagina, Abas([TelaRampa]))
    assert pagina.appbar is None and pagina.chamadas == []


def test_sair_redesenha_a_barra(monkeypatch):
    monkeypatch.setenv(config.VAR_URL, "https://x.supabase.co")
    monkeypatch.setenv(config.VAR_CHAVE, "sb_publishable_x")
    pagina = Pagina()
    conta.instalar(pagina, Abas([TelaRampa]))
    botao = pagina.appbar.actions[-1]
    monkeypatch.setattr(conta.BotaoConta, "page", pagina)
    botao.autenticacao = montar(aparelho=Aparelho())[0]
    asyncio.run(botao.sair())
    assert pagina.chamadas[-1][0] == "update" and botao.content.content == "Entrar com Google"
