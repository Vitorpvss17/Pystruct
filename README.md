# Pystruct

Programa de dimensionamento de estruturas de concreto armado desenvolvido como TCC:

- **Rampa** e **Escada**: lajes inclinadas armadas em uma direção
- **Laje maciça**: armada em uma direção (faixa de 1 m) ou em duas direções (tabelas de Bares, tipos 1 a 6, e de Rocha/Hahn para uma borda livre), com carga linear na ponta do balanço e paredes sobre a laje (região com parede na laje em uma direção), momentos, reações nas vigas, armaduras e verificação da flecha (imediata e diferida, com Branson); planta com os vínculos e as reações; detalhamento da armação com quadro de barras e script do AutoCAD (`.scr`)
- **Pavimento**: várias lajes posicionadas na planta, vizinhas detectadas pela geometria e compatibilização dos momentos negativos e positivos (Bastos, 2005), com a planta dos momentos compatibilizados
- **Viga**: análise de viga contínua (com ou sem balanços) pelo método dos deslocamentos, dimensionamento à flexão de qualquer momento da análise, estribos para a força cortante (Modelos I e II da NBR 6118), armadura dupla, flecha por vão e geração do desenho da seção no AutoCAD (`.scr`)
- Todas as telas salvam a **memória de cálculo** em texto (dados, resultados e referências)

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt

python -m pystruct              # app desktop (Flet)
flet run --web -m pystruct.app  # no navegador
```

O app é feito em [Flet](https://flet.dev) e roda no Windows, macOS, Linux, web,
Android e iOS. O esquema da viga, o diagrama de momentos e a planta da laje são desenhados com o canvas do Flet.

## Versão web

O app também roda como site estático: o Python vai para o navegador com o Pyodide, sem servidor.

```bash
python scripts/publicar_web.py                      # gera build/web/dist
python -m http.server -d build/web/dist 8000        # confere em http://localhost:8000
```

A cada merge na `main`, o GitHub Actions (`.github/workflows/publicar-web.yml`) roda os testes,
gera o site e publica no GitHub Pages.

### Login (opcional)

Sem configuração o app funciona normalmente, sem login. Para ligá-lo no site, defina antes de gerar
(no GitHub: Settings > Secrets and variables > Actions > Variables):

- `PYSTRUCT_SUPABASE_URL`: endereço do projeto no Supabase
- `PYSTRUCT_SUPABASE_KEY`: a chave **pública** (publishable/anon); a chave secreta é recusada

`supabase start` sobe um Supabase local (requer Docker) com `supabase/config.toml`.

## Testes

```bash
pytest
```

## Organização

```
pystruct/
├── calculo/     # back-end: fórmulas puras, sem interface (testáveis)
├── export/      # geração de arquivos (script do AutoCAD, memória de cálculo)
├── app/         # front-end Flet (multiplataforma)
├── conta/       # login pelo Supabase, sem interface
└── historico/   # histórico de cálculo passo a passo
scripts/         # publicar_web.py: gera o site estático
web/             # páginas estáticas do site (termos de uso e política de privacidade)
tests/           # testes automatizados do back-end e da interface
```

A interface nunca faz contas: cada tela monta um objeto `Dados...`, chama
`dimensionar()`/`analisar()` do módulo correspondente em `calculo/` e exibe o `Resultado...`.
