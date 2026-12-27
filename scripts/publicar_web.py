"""Gera o site estático do Pystruct (Python rodando no navegador com o Pyodide).

    python scripts/publicar_web.py [--base-url /Pystruct/]

O `flet publish` empacota a pasta inteira do script de entrada; por isso o app é
copiado antes para `build/web/app` só com o pacote `pystruct` (sem testes, sem
`bibliografia/` nem arquivos locais). O site sai em `build/web/dist`, pronto para
qualquer hospedagem de arquivos estáticos (GitHub Pages, Netlify...).
Para conferir localmente: python -m http.server -d build/web/dist 8000
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pystruct.conta import config  # noqa: E402

BUILD = RAIZ / "build" / "web"
APP = BUILD / "app"
DIST = BUILD / "dist"
PAGINAS = RAIZ / "web"

ENTRADA = '''import os

import flet as ft

os.environ.update({ambiente!r})

from pystruct.app.main import main

ft.run(main)
'''


def _versao_flet() -> str:
    import flet.version

    return flet.version.flet_version


def _ambiente_do_login() -> dict[str, str]:
    """Configuração pública do login para gravar no site; vazia se não estiver definida."""
    if config.carregar() is None:  # também recusa chave secreta
        return {}
    nomes = (config.VAR_URL, config.VAR_CHAVE, config.VAR_PROVEDOR)
    return {nome: os.environ[nome] for nome in nomes if os.environ.get(nome)}


def preparar() -> None:
    entrada = ENTRADA.format(ambiente=_ambiente_do_login())
    shutil.rmtree(APP, ignore_errors=True)
    APP.mkdir(parents=True)
    shutil.copytree(RAIZ / "pystruct", APP / "pystruct",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "assets"))
    (APP / "main.py").write_text(entrada, encoding="utf-8")
    # dependências instaladas no navegador pelo micropip (o numpy vem pronto no Pyodide)
    (APP / "pyproject.toml").write_text(
        "[project]\n"
        'name = "pystruct"\n'
        'version = "0.2.0"\n'
        f'dependencies = ["flet=={_versao_flet()}", "numpy"]\n',
        encoding="utf-8",
    )
    icone = RAIZ / "pystruct" / "assets" / "icone.png"
    if icone.exists():
        (APP / "assets").mkdir()
        shutil.copy(icone, APP / "assets" / "favicon.png")


def publicar(base_url: str) -> None:
    flet = Path(sys.executable).with_name("flet.exe" if sys.platform == "win32" else "flet")
    subprocess.run(
        [str(flet), "publish", str(APP / "main.py"), "--distpath", str(DIST),
         "--app-name", "Pystruct", "--app-short-name", "Pystruct",
         "--app-description", "Dimensionamento de estruturas de concreto armado",
         "--base-url", base_url],
        check=True,
    )
    for pagina in PAGINAS.glob("*.html"):
        shutil.copy(pagina, DIST)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="/", help="caminho do site no servidor (ex.: /Pystruct/)")
    args = parser.parse_args()
    preparar()
    publicar(args.base_url)
    print(f"Site gerado em {DIST}")


if __name__ == "__main__":
    main()
