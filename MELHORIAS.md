# Plano de melhorias do Pystruct

Acompanhamento da reorganização do projeto. Marque `[x]` quando concluir e anote a data.

Legenda: ✅ concluído · 🔄 em andamento · ⬜ pendente · ❓ precisa de decisão de engenharia

---

## 1. Arquitetura e organização

| Status | Item | Observações |
|---|---|---|
| ✅ | Separar cálculo (back) da interface (front) | `pystruct/calculo` sem nenhum tkinter (2026-10-20) |
| ✅ | Estrutura de pastas `calculo/`, `export/`, `ui/`, `tests/` | 2026-10-20 |
| ✅ | Eliminar as 97 variáveis `global` | Estado vive em objetos `Dados...`/`Resultado...` |
| ✅ | Janelas como classes (`JanelaEstrutura` como base) | |
| ✅ | Componentes reutilizáveis (`Campo`, `Saida`, `Escolha`, `AreaRolavel`) | Substituíram os blocos Label + Text + botão "ok!" |
| ✅ | Um botão "Calcular" por tela no lugar dos vários "ok!" | Aceita vírgula decimal e mostra erro amigável |
| ✅ | Desenho da viga parametrizado (sem coordenadas repetidas) | `ui/desenho_viga.py` |
| ✅ | Viga contínua generalizada para N vãos | `calculo/viga_continua.py` |
| ⬜ | Renomear a pasta do projeto de `TccProjeto` para `Pystruct` | Pedido em 2026-10-25. Não dá com o Claude Code aberto (a pasta fica em uso). Depois de renomear: recriar o `.venv` (os executáveis guardam o caminho antigo) |
| 🔄 | Remover a pasta antiga `TccProjeto/TccProjeto/` (`Tcc.py`, `build/`, `.idea/`, `venv/`) | Fora do git; código original preservado na tag `tcc-original`. Falta apagar do disco |
| ✅ | Primeiro commit limpo no git | Sobre o histórico do GitHub (`Vitorpvss17/Pystruct`), sem force push (2026-10-21) |
| ✅ | Usar o resultado da análise da viga no dimensionamento | Lista de momentos + botão "Dimensionar este momento" preenche Mk (2026-10-21) |
| ✅ | Cálculo de vigas com balanço | Momento do balanço entra como momento conhecido no apoio extremo; conferido com a equação dos três momentos (2026-10-21) |
| ✅ | Unificar Rampa e Escada (ambas são laje inclinada) | `calculo/laje_inclinada.py` e `ui/janela_laje_inclinada.py`; diferenças da seção 5 preservadas (2026-10-21) |
| ✅ | Trocar a interface tkinter por Flet | `pystruct/app/`. Rampa, Escada e Viga prontas e testadas no navegador (2026-10-22) |
| ✅ | Canvas comum em `app/desenho.py` (`Desenho`, traços e textos) | Usado pela viga e pela laje (2026-10-22) |
| ✅ | Desenhos da viga no canvas do Flet | `app/desenho_viga.py`: esquema e diagrama de momentos redimensionam com a tela, cores do tema claro/escuro, sem matplotlib (2026-10-22) |
| ⬜ | Conferir "Salvar memória" e "Script do AutoCAD" no desktop e no celular | Usam `FilePicker.save_file`; no navegador viram download. Decisão do usuário (2026-12-10): manter a escolha da pasta pelo usuário em vez de um diretório fixo, porque a aplicação vai para a web. Ainda não testados com o app desktop aberto |
| ✅ | Remover `pystruct/ui/` (tkinter) e o `ttkbootstrap` | Removidos `pystruct/ui/`, `tests/test_interface.py`, `ttkbootstrap` e `matplotlib` (`numpy` continua no cálculo); `python -m pystruct` abre o app Flet. Feito a pedido do usuário antes do teste do salvamento no desktop, que segue pendente (item acima) (2026-12-10) |
| ⬜ | Testar o app no celular | `flet run --android` / `--ios` com o app Flet no aparelho |
| ✅ | Versão web estática (GitHub Pages) | Decisão do usuário (2026-12-10): publicar na web. `scripts/publicar_web.py` copia só o pacote `pystruct` para `build/web/app` (o `flet publish` empacota a pasta inteira, e na raiz levaria `TccProjeto/` e `bibliografia/`) e gera `build/web/dist` com o Pyodide (Python no navegador, sem servidor; dependências `flet` e `numpy`). `.github/workflows/publicar-web.yml`: a cada merge na main roda os testes, gera o site com `--base-url /Pystruct/` e publica no GitHub Pages. Testado localmente no navegador: Pavimento completo (armação e quadro) e análise da viga com numpy (2026-12-10). Pages ativado; no ar em https://vitorpvss17.github.io/Pystruct/ desde 2026-12-10, conferido pelo usuário |
| ✅ | Aba "Referências" (ABNT NBR 6023:2018) | Pedido do usuário (2026-12-10). `pystruct/referencias.py`: uma fonte só para a aba e para as memórias de cálculo, com as 11 obras usadas no cálculo e na validação (NBR 6118:2014, NBR 6120:1980, cinco apostilas de Bastos, Carvalho e Figueiredo Filho, Gelain, Melges et al., Pinheiro), em ordem alfabética, título em negrito, e o uso de cada uma no programa. As tabelas de Bares, Rocha e Hahn entram como citação *apud* Bastos (2005), em nota. Aba nova (6ª) com botão "Copiar a lista". Correção: *Força cortante* de Bastos é de março de 2025 (a capa do documento em `bibliografia/`); o programa dizia 2023, que é a edição da NBR 6118 seguida pelo texto. `tests/test_referencias.py` |
| ✅ | Login com Google (Supabase) | Decisão do usuário (2026-12-27): Supabase (Postgres, login e migrations), pensando em um freemium no futuro; os cálculos continuam abertos, o login será pedido só para salvar. `pystruct/conta/` (PKCE e sessão, sem interface) e `app/conta.py` (botão na barra superior, só no navegador). Sem `PYSTRUCT_SUPABASE_URL` e `PYSTRUCT_SUPABASE_KEY` o login não aparece; `publicar_web.py` grava esses valores públicos no site e recusa chave secreta. Testado no site gerado (Pyodide) com Supabase local e provedor OAuth simulado: entrar, renovar sessão vencida e sair. Projeto `pystruct` criado no Supabase (ref `sqkzahvsrwjbasshgnst`, São Paulo, plano gratuito, 2026-12-27). Google real testado pelo usuário no site local (2026-12-27). No ar desde 2026-12-27 (PR #7), com variáveis no GitHub Actions e tela de consentimento publicada; entrada no site publicado confirmada pelo usuário (2026-12-29) |
| ✅ | Salvar projetos na conta e planos grátis/pago | Decisão do usuário (2026-12-29): cálculos ilimitados; até 5 projetos salvos no grátis, sem limite no pago. Um projeto é uma aba (rampa, escada, viga, laje ou pavimento): só as entradas, com a versão do formato (`FORMATO`), recalculando ao abrir. Banco em `supabase/migrations/` (`planos`, `assinaturas`, `projetos`): RLS por dono, limite cobrado por trigger, plano que o usuário só lê; sem assinatura, vale o grátis. `conta/projetos.py` (API) e `app/projetos.py` (botões Salvar e Meus projetos). O que foi digitado antes do login volta depois dele. Privacidade e termos atualizados. Testes: `supabase test db` (`supabase/tests/`) e `tests/test_projetos.py`. Migration aplicada no Supabase de produção (2026-12-29). No ar desde 2026-12-29 (PR #8), conferido pelo usuário no site |
| 🔄 | Painel do usuário ("Minha conta") | Pedido do usuário (2026-12-29). Página aberta pela pasta da barra superior ou pelo menu da conta: dados da conta, plano e uso, projetos com busca, renomear e excluir, exportar os dados em JSON e excluir a conta (com a palavra EXCLUIR). `app/painel.py` (tela) e `app/projetos.py` (ações). A exclusão usa a função `excluir_minha_conta` no banco, que só apaga quem chama, com projetos e assinatura em cascata (`supabase/tests/excluir_conta_test.sql`). Migration aplicada em produção (2026-12-29). **Falta:** publicar (merge na main) |
| ⬜ | Cobrança do plano pago | Falta decidir preço e meio de pagamento. Hoje o plano pago só é dado à mão, por SQL em `assinaturas`. Antes de cobrar: atualizar os termos (dizem que o uso é gratuito) e avaliar o plano pago do Supabase (o gratuito pausa sem uso) |
| ⬜ | Gerar executável/instaladores | Com Flet: `flet build windows/apk/web` |

## 2. Testes e qualidade

| Status | Item | Observações |
|---|---|---|
| ✅ | Testes com pytest para o back-end | Flexão, armadura, rampa, escada, viga (com balanços), AutoCAD |
| ✅ | Validar a viga contínua com casos de tabela e a equação dos três momentos | |
| ✅ | Teste de regressão do script do AutoCAD contra o `Viga.scr` antigo | |
| 🔄 | Validar com exemplos resolvidos da bibliografia (rampa, escada, viga) | `tests/test_bibliografia.py` usa `bibliografia/`: flexão confere com Bastos, Melges e Gelain (≤ 3%); geometria da escada confere com Melges. Escada inteira confere com o Gelain após as correções. Falta exemplo de rampa e de viga contínua com apoios simples: Bastos VS1/VS2 usa engaste elástico; UNICAMP EC802 vem de pórtico sem as cargas; Siqueira (2011) e o memorial da CEASA/SC só trazem quantitativos do Eberick (a rampa da CEASA é laje sobre o solo) |
| ✅ | Testes para os casos de erro da interface | `tests/test_interface.py`: campos inválidos, divisões por zero, fluxo análise → dimensionamento. Mais `tests/test_app.py` para as telas Flet, incluindo a viga (análise → dimensionamento, desenhos). Total: 58 testes (2026-10-22); 159 no total do projeto (2026-10-25) |

## 3. Higiene do repositório

| Status | Item | Observações |
|---|---|---|
| ✅ | `.gitignore` (venv, build, .idea, arquivos gerados) | |
| ✅ | `requirements.txt` corrigido | Removidos `future`/`PyAutoGUI`; incluídos `numpy`/`matplotlib` |
| ✅ | `pyproject.toml` e `README.md` | Python mínimo passou para 3.10 (`dataclass(kw_only=True)`) |
| ✅ | `fastapi<0.145` no `requirements.txt` | O `flet-web` 1.0.4 quebra com FastAPI mais novo (`openapi_prefix`) |
| ✅ | Ambiente virtual `.venv` na raiz | O Python global tem conflito numpy 2 × matplotlib antigo |

## 4. Bugs corrigidos (mudam resultados)

| Status | Bug | Onde estava |
|---|---|---|
| ✅ | `cos(α)` recebia graus em vez de radianos | Rampa e escada, altura útil |
| ✅ | Bitola secundária digitada era ignorada (lia a principal) | Rampa e escada |
| ✅ | Espaçamento máximo `2h` comparava com o vão em metros | Rampa e escada |
| ✅ | Campo φl era ignorado (`fil = 1` fixo) | Viga, cálculo de `d` |
| ✅ | Momentos positivos errados com 3 ou mais vãos | Viga contínua |
| ✅ | Reações erradas com 2 vãos diferentes | Viga contínua |
| ✅ | Tudo errado com 4 ou mais vãos diferentes | Viga contínua (matriz de rigidez montada à mão) |
| ✅ | Listas acumulavam ao clicar em "calcular" duas vezes | Viga |
| ✅ | `CIRCLE` sem `_` em parte do script | AutoCAD |
| ✅ | Erro se as duas raízes da linha neutra fossem iguais | Todas |
| ✅ | "-1" destruía o rótulo e o "+1" seguinte dava erro | Viga |

## 5. Pontos para revisão de engenharia ❓

Mantidos como no código original até você decidir:

| Status | Ponto | Arquivo |
|---|---|---|
| ❓ | Parcela extra no Md da rampa: `100·1,4·(H/2)²/H` (= 35·H kN·m/m) | `calculo/rampa.py` |
| ✅ | Peso próprio da escada passou a usar `hm` | `calculo/escada.py`, como em Gelain (2016, eq. 5) e Melges (item 7.3) (2026-10-22) |
| ✅ | `d` da escada passou a sair de `h` (d = h − c − φ/2), sem os degraus | `calculo/escada.py`, como em Gelain (eq. 21) e Melges (tab. 4: h = 10, d = 9) (2026-10-22) |
| ✅ | Número de barras sai do As adotado = máx(As calculado, As,mín) | Rampa, escada (`laje_inclinada.dimensionar_secao`, principal e secundária) e viga (`distribuir_barras_viga`), como já era na laje. A tela da viga mostra a área adotada (2026-12-07) |
| ✅ | As,mín da escada = 0,15%·100·h (NBR 6118) | `flexao.area_aco_minima_secao`; Gelain eq. 25 (2026-10-22). ρmín passou a seguir a tabela 17.3 (2026-12-07) |
| ✅ | As,mín padronizado em ρmín·bw·h em todas as estruturas | Decidido em 2026-12-07. Rampa (h = espessura da laje, não a vertical), escada, laje e viga usam `flexao.area_aco_minima_secao(bw, h, fck)`; `flexao.dimensionar` exige `as_min` e o antigo 0,15·d saiu. Validado com Bastos, *Vigas*, 19.7.1 (19×60, C30: 1,71 cm²) e 21.6.1 (25×65, C45: 3,15 cm²) |
| ✅ | Quando As < As,mín, rampa e escada adotam As,mín | Saiu `ResultadoRampa.armadura_permitida`; a tela mostra a área adotada com "(As,mín)" quando a mínima governa (2026-12-07) |
| ✅ | `d` da rampa passou a sair de `h` (d = h − c − φ/2), não da espessura na vertical | `calculo/rampa.py`, como na escada (Gelain, Melges). O peso próprio continua com a espessura na vertical, por ser carga por metro de projeção horizontal (2026-12-07) |
| ❓ | Diâmetro estimado fixo de 1 cm no `d` de rampa e escada | `DIAMETRO_ESTIMADO` |
| ✅ | Unidade de E e I na viga | Com seção constante, E·I da análise não altera os esforços; a flecha não usa esse E·I, e sim o (EI)eq de Branson calculado com a seção dimensionada (2026-12-07) |

## 7. Lacunas levantadas no panorama de 2026-12-07

Ordem sugerida: fechar As,mín/ρmín (seção 5 e 6) → cisalhamento → armadura dupla → flecha da viga → limpeza do tkinter e build (seção 1). As lajes avançadas (etapas 6 e 7, bordas livres, cargas de parede) podem virar "trabalhos futuros" se o prazo apertar.

| Status | Item | Observações |
|---|---|---|
| ✅ | Cisalhamento da viga (estribos) | `calculo/cisalhamento.py`, Modelo I (θ = 45°, estribos verticais): VRd2, Vc0, VSd,mín, Asw/s, Asw,mín = 0,2·fct,m/fywk·bw, fywd ≤ 435 MPa, s máx (0,6d ≤ 30 ou 0,3d ≤ 20), st máx entre ramos, 5 mm ≤ φt ≤ bw/10; espaçamento arredondado para baixo. Análise: `cortantes_apoios` (V à esquerda e à direita de cada apoio, com balanços), colunas na tabela e escolha do cortante que vai com o momento para o dimensionamento. Tela: Vk opcional, aço do estribo (padrão CA-50, a favor da segurança) e nº de ramos. Validado com Bastos, *Vigas* (2024), 19.10, 20.10 e 21.9: VRd2, VSd,mín, Asw e Asw,mín ≤ 1%; `tests/test_cisalhamento.py`. Testado no navegador (2026-12-07) |
| ❓ | VS1 de Bastos com estribo CA-60 | Bastos decide pela armadura mínima com o VSd,mín da tabela A-5 (feita para CA-50, 137,9 kN); com CA-60 o VSd,mín coerente é 130,4 kN < VSd = 134 kN, e o Pystruct calcula Asw = 2,0 cm²/m (> 1,84). Mantido o cálculo coerente, a favor da segurança |
| ✅ | Modelo de Cálculo II e redução do cortante junto aos apoios | `calculo/cisalhamento.py`: Modelo II com θ de 30° a 45° (VRd2 = 0,54·αv2·fcd·bw·d·sen²θ·cotg θ, Vc1 linear de Vc0 a zero em VRd2, Asw/s = Vsw/(0,9·d·fywd·cotg θ)). Redução opcional (17.4.1.2.1-a): V − q·(t/2 + d/2), só na armadura; bielas e espaçamentos usam o cortante cheio. Tela: modelo, θ, chave da redução, largura do apoio e q (preenchido pela análise com a carga do trecho). Validado com Bastos, *Força Cortante* (2023), exemplos 5.15 e 5.16: VRd2, Vc e Asw nos Modelos I e II (θ = 30° e 45°) ≤ 0,5%. Testado no navegador (2026-12-07) |
| ❓ | VSd,mín do Modelo II | Bastos (5.15.2.2) compara com Vc1(VSd da seção) + Vsw,mín (67,5 kN no exemplo 5.15); o Pystruct dá o ponto exato em que Asw calculada = Asw,mín (85,2 kN). A decisão "mínima ou calculada" na seção é a mesma; muda só onde começa o trecho de armadura mínima, e o valor de Bastos é mais conservador |
| ❓ | Redução só para carga distribuída | A redução por carga concentrada a ≤ 2d do apoio (a/2d) não foi feita, porque a análise da viga só tem cargas distribuídas. Também não há verificação de apoio indireto (onde a redução é proibida): fica a cargo de quem liga a chave |
| ✅ | Diagrama de cortantes na aba Análise | `ResultadoViga.diagrama_cortantes` (trechos retos, salto da reação em cada apoio, balanços incluídos) e `desenho_viga.diagrama_cortantes` (positivo para cima, valores dos dois lados de cada apoio), abaixo do diagrama de momentos. Conferido no navegador: vão de 6 m + balanço de 1,5 m com 20 kN/m dá 56,25 / −63,75 / 30,00 kN (2026-12-07) |
| ✅ | Armadura dupla (x/d > 0,45) | `flexao.armadura_dupla` (NBR 6118, 14.6.4.3): concreto no limite x = 0,45d (Mlim), M2 = Md − Mlim pelo binário A's/As2 com braço d − d'; σ's = Es·ε's ≤ fyd, com ε's = 0,0035·(x − d')/x. Só a viga usa (`d_linha` = c + φt + φl/2); rampa, escada e laje continuam só marcando "não permitida". Tela: Mlim, d', σ's, A's e barras comprimidas (mesma bitola); alerta se As + A's > 4% Ac. Validado por equilíbrio de forças e momentos e por cálculo à mão (Md = 250 kN·m, 20×45 útil, C25: As = 15,15 cm², A's = 3,84 cm²) (2026-12-07) |
| ✅ | Armadura dupla validada com a bibliografia | `tests/test_bibliografia.py`: Bastos, *Flexão Normal Simples* 8.3, 1º exemplo (equações teóricas: M1d, A's e As exatos) e 2º exemplo (resolvido com Kc,lim = 1,9 tabelado: As total a 1%; A's fica ~10% maior em Bastos porque sai só de Md − M1d); Carvalho e Figueiredo, 3.7.6, exemplo 7 (Mlim, As e A's exatos) (2026-12-07) |
| ❓ | Limites da armadura dupla | Válida até C50 (x/d ≤ 0,45, 0,8x e 0,85fcd fixos). O script do AutoCAD ainda não desenha A's |
| ✅ | Flecha da viga | `calculo/flecha_viga.py`: por vão, com a combinação quase permanente (g + ψ2·q; a parcela variável entra como % da carga, a mesma em todos os vãos, e os esforços da análise são escalados por 1 − (1 − ψ2)·fração). Ma = momento positivo do vão, Branson com As das barras adotadas e A's (armadura dupla ou porta-estribo) no estádio II, flecha imediata pela linha elástica exata do vão (carga + momentos dos apoios), αf com ρ'. `flecha.inercia_estadio_ii` passou a aceitar A's. Tela: seção "Flecha", verificada quando Mk vem do momento positivo de um vão da análise. Validado com Bastos, *Vigas* (2024): 16.12 (biapoiada: ai = 1,57, at = 3,64 cm) e 19.8 (VS1 tramo 1: xII, III, (EI)eq e ai = 0,62 cm do Ftool). Testado no navegador (2026-12-07) |
| ✅ | `d` da viga com várias camadas de barras | `viga.dimensionar`: parte de d com uma camada e, se as barras não cabem, mede d até o CG das camadas (primeira a c + φt + φl/2, as seguintes a cada φ + av) e redimensiona até a distribuição não mudar. A tela mostra o d de uma camada para comparação. Antes, d ficava superestimado (contra a segurança) (2026-12-07) |
| ✅ | Uma entrada para o diâmetro longitudinal | O campo φl (cm) saiu; `DadosSecaoViga.fil` vem da bitola das barras (mm), usada em d, d' e na distribuição (2026-12-07) |
| ❓ | Ma da flecha: quase permanente na viga, rara na laje | A viga segue Bastos, *Vigas* (2024), que usa Md,serv quase permanente; a laje segue Bastos, *Lajes* (2005), que usa a combinação rara. A NBR 6118 (17.3.2.1.1) pede Ma na combinação usada na verificação; vale padronizar |
| ❓ | Flecha da viga: balanços e redistribuição | Balanços não têm flecha calculada (dependem da rotação do apoio). A análise não faz a redistribuição de momentos que Bastos aplica na VS1 |
| ✅ | ρmín pela tabela 17.3 da NBR 6118 | `flexao.TAXAS_MINIMAS` (C20 a C90, copiada da tabela A-2 de Bastos, *Vigas*), interpolada entre classes; 0,15% abaixo de C20; erro acima de C90. A tabela pressupõe CA-50 e d/h = 0,8 (2026-12-07) |
| ✅ | Memória de cálculo para todas as estruturas | `CartaoResultado` ganhou o botão "Salvar memória de cálculo" (rampa, escada, laje e seção da viga): dados de entrada lidos do próprio formulário (por seção, sem os campos desabilitados, com a origem do Mk), resultados do cartão com "(!)" nos alertas e referências bibliográficas. Texto em `export/memoria.memoria_dimensionamento`. O salvamento em si usa o mesmo `salvar_texto` da análise, ainda não conferido no desktop (seção 1) (2026-12-07) |
| ✅ | Histórico de cálculo (passo a passo) em todas as abas | Pacote `pystruct/historico/` (`base`, `comum`, `inclinada`, `viga`, `laje`): para cada cálculo, etapas com fórmula, fórmula com os números e resultado, mais a nota com o critério/fonte. Valores finais vêm do próprio resultado; intermediários (Ic, xII, III, coeficientes de Bares/Rocha, lb, acg…) são refeitos com as mesmas funções do `calculo`. Cobre rampa, escada, viga (método dos deslocamentos, flexão simples/dupla, camadas, estribos nos Modelos I e II com redução, flecha), laje (Bares, borda livre, uma direção com balanço e parede, flecha, detalhamento) e pavimento (lajes isoladas, compatibilização e positivos corrigidos). Tela: `PainelHistorico`, seção expansível no cartão de resultados (e na aba Análise da viga), montada só quando aberta; com mais de 12 etapas (pavimento) elas começam fechadas. A memória .txt ganhou a seção "HISTÓRICO DE CÁLCULO". `tests/test_historico.py` confere os passos com os resultados (refaz Branson, Bares, Eq. 66 e M2 com os números mostrados). Testado no navegador (2026-12-10) |
| ⬜ | Validação de rampa e de viga contínua com apoios simples | Sem exemplo resolvido na bibliografia atual (seção 2) |

## 6. Lajes maciças

Decidido em 2026-10-22: laje maciça retangular em uma e duas direções, momentos pelas tabelas de Bares, com reações nas vigas, flecha, compatibilização de momentos e desenho/AutoCAD da armação. Cada etapa é validada com exemplos resolvidos da `bibliografia/`.

| Status | Etapa | Observações |
|---|---|---|
| ✅ | 1. Laje armada em uma direção (λ > 2) | `calculo/laje.py`: faixa de 1 m apoiada, apoiada-engastada, biengastada e balanço; As,mín = 0,15%·b·h; barras pelo As adotado (já respeita As,mín); `tests/test_laje.py` (2026-10-22) |
| ✅ | 2. Laje armada em duas direções (tabelas de Bares, tipos 1 a 6) | `calculo/tabelas_bares.py` extraído do PDF de Bastos, *Lajes de Concreto* (2005), tabelas A-1 e A-5 a A-10, pela posição dos números na página (sem digitação). Interpolação linear em λ. As,mín positiva = 0,67·0,15%·b·h. Validado com as 8 lajes do exemplo 3.18 (tabelas 17 e 18): momentos e reações conferem (2026-10-22) |
| ✅ | 3. Reações nas vigas | Duas direções: tabelas de Bares (V = ν·p·lx/10), por borda, com ν' na borda engastada. Uma direção: reações da faixa nas bordas x1 e x2 (2026-10-22) |
| ✅ | Laje com uma borda livre em duas direções | Decidido em 2026-12-07: tabelas de Rocha/Hahn (Bastos, 2005, item 3.17, Tabelas A-21 a A-27) em vez de Bares tipos 7 a 10, porque cobrem as 6 combinações das outras bordas, trazem as reações e têm exemplo resolvido. `calculo/tabelas_borda_livre.py` extraído do PDF pela posição dos números; `laje.esforcos_borda_livre` identifica o caso, interpola em λ (0,25 a 1,50) e devolve Mr, Mx, My, Xr, Xx, Xy e as reações. Armadura paralela à borda livre para max(Mr, Mx); negativa lateral para max(|Xr|, |Xx|). Validado com o exemplo 3.17.2 (caso A-25): momentos e reações conferem; testado no navegador. A tela mostra os momentos de cada ponto, o caso na planta e avisos (borda livre com estribo, armadura de canto em A-21 a A-23) |
| ❓ | Laje com borda livre: limites | Flecha não verificada (só a A-21 traz coeficiente de flecha). λ fora de 0,25 a 1,50 é recusado (a A-27 de reações só vai até 1,5; Bastos sugere tratar λ > 1,5 como armada em uma direção na região y > lx). Momento volvente Mxy e reações negativas nos cantos não são calculados, só avisados. Duas ou mais bordas livres em duas direções são recusadas |
| ❓ | Prováveis erros de impressão nas tabelas de borda livre | Mantidos como publicados, com aviso na tela: A-21 mx em λ = 0,4 (29,2 entre 17,0 e 26,3), A-21 νy em λ = 1,4 (0,20 entre 0,28 e 0,32) e A-26 mr em λ = 1,4 (23,4 entre 35,8 e 31,0) |
| ✅ | Carga linear na ponta do balanço (2 kN/m da NBR 6120) e laje dividida em regiões com carga de parede | `DadosLaje.carga_borda_livre` (kN/m): só na laje em balanço armada em uma direção (`esforcos_faixa(..., carga_ponta)`), entra no momento e na reação, não na flecha (como Bastos, 3.18.6.2). `DadosLaje.parede` (`Parede`: γ, espessura, altura, comprimento, direção): em duas direções o peso vai para toda a área (Eq. 9, também na borda livre); em uma direção, com a parede paralela ao vão principal, a laje é dividida e a faixa de 2/3·lx recebe 3·Ppar/(2·lx²) (Eq. 12), calculada à parte em `ResultadoLaje.regiao_parede` (momentos, armaduras, reações e flecha). Tela: seção "Carga na borda do balanço e parede", resultados por região e faixa da parede na planta com as reações das duas regiões. Validado com o exemplo 3.18: L1 (Vk = 12,04, Mk = −11,44, As = 5,01 cm²/m, Ma da flecha = 8,18) e L4 (região I: 5,80/9,67, 3,11/−5,53; gpar = 1,65 kN/m² em 1,91 m); L3 e L5 para a parede em duas direções (0,67 e 1,74 kN/m²). Testado no navegador (2026-12-09) |
| ❓ | Figura 57 de Bastos usa p = 7,15 kN/m² na região II da L4 | 5,41 + 1,74 (a carga de parede da L5); pelo próprio item 3.18.3 c, gpar = 1,65 e p = 7,06. O Pystruct usa 7,06; com 7,15 a faixa reproduz exatamente os valores da figura (7,67/12,78, 4,11/−7,31) |
| ❓ | Parede perpendicular ao vão principal da laje em uma direção | Carga concentrada na faixa (Bastos, Figura 13, Eq. 13), dependente da posição da parede: recusada com mensagem por enquanto. A região com parede fica no meio da planta (a posição não muda o cálculo) |
| ✅ | 4. Tela da laje no Flet | `app/tela_laje.py` e `app/desenho_laje.py`: vãos horizontal/vertical, vínculo de cada borda, planta em escala (engaste hachurado, borda livre tracejada) que acompanha os vãos digitados, reações escritas em cada borda e tipo da laje no centro. Testada no navegador (2026-10-22) |
| ✅ | Espaçamento das barras da laje | Quando poucas barras bastam, a laje adota o espaçamento máximo (20 cm e 2h; 33 cm na distribuição) em vez de dizer "não permitido". Achado no teste do navegador: tipo 2B com As = 2,0 cm²/m dava φ8 c/ 25 (2026-10-22) |
| ❓ | Rampa e escada ainda recusam a armadura quando o espaçamento passa do máximo | `armadura_principal_laje`/`armadura_secundaria_laje` com `ajustar_espacamento=True` resolveria; deixado como estava até você decidir |
| ✅ | 5. Flecha | `calculo/flecha.py` (genérico, serve depois para a viga) e `laje.py`: Mr com fct,m (metade no CA-25), Ma com a combinação rara (g + q), flecha com a quase permanente (g + ψ2·q), Branson quando Ma > Mr (III com o As das barras adotadas), αf = ξ(t) − ξ(t0), limite vão/250 (2·l no balanço). Duas direções: α de Bares (eq. 41); uma direção: figuras 17 a 19. Tela: seção "Flecha" (ψ2, idade t0, limite, agregado) e resultados com estádio e alerta. Validado com Bastos (2005) 3.18.6: L2, L1 (xII = 2,47, III = 2188, (EI)eq = 12.244.853), L4 e α/ai/at das 8 lajes da tabela 19; `tests/test_flecha.py` (2026-10-25) |
| ✅ | 6. Pavimento com várias lajes e compatibilização dos momentos negativos | `calculo/pavimento.py`: cada laje é um retângulo na planta (canto inferior esquerdo + vãos); bordas paralelas a até 30 cm (a viga) com trecho comum são vizinhas, detectadas pela geometria. No trecho comum de duas bordas engastadas X = max(0,8·X maior, (X1 + X2)/2) (Bastos, Eq. 66); positivo + ΔX/2 por borda em que o negativo diminuiu (maior ΔX quando a borda tem várias vizinhas); alívios desprezados; engastada com vizinha apoiada mantém o X (balanço L1 sobre a L2). Armadura negativa com o menor d das duas lajes (Bastos, 3.18.5). Faixa com parede da laje em uma direção compatibilizada só com as vizinhas que toca. Flecha refeita com o positivo compatibilizado como Ma. Tela "Pavimento" (5ª aba): lista de lajes, planta do pavimento com vínculos, negativos compatibilizados sobre as vigas e positivos, botão com o exemplo de Bastos, memória de cálculo. Validado com o pavimento inteiro do exemplo 3.18 (Figuras 59 e 60): a regra reproduz os 13 pares exatamente; com os momentos interpolados, negativos e positivos a até 4,5% e 6%. Testado no navegador (2026-12-09) |
| ❓ | Figura 60 de Bastos mostra 553 em L4/L8 | Pela regra, X = (553 + 390)/2 = 471,5, e o positivo 352 que a própria figura mostra na L4 só sai com esse valor: provável erro de impressão |
| ❓ | Positivo compatibilizado vale para a laje toda | Com várias vizinhas numa borda (L4 com L5 e L8), Bastos corrige o positivo por trecho (311 junto à L5, 352 junto à L8); o Pystruct usa o maior ΔX na laje toda, a favor da segurança |
| ❓ | Bordas vizinhas com vãos efetivos | A tolerância de 30 cm aceita lajes posicionadas pelos vãos efetivos (recuo de 7 cm das vigas de 20 cm) ou pelos eixos; vigas mais largas que 30 cm separam as lajes |
| ✅ | 7. Desenho e script do AutoCAD da armação | `calculo/detalhamento_laje.py` (Bastos, 2005, item 3.12): positivas retas de apoio a apoio com o vão efetivo; negativas nas bordas engastadas com 0,25·lx + lb,nec para cada lado (Figura 28, arranjo 1) e ganchos de h − 2c; no balanço, até a ponta e entrando max(lx, 0,25·lx + lb,nec) na vizinha; faixa com parede com posições próprias; quantidade = largura/espaçamento para baixo (confere com a Figura 62). lb pela Eq. 64 (η1 do CA-25/50/60, boa aderência) igual à Tabela A-19; lb,nec com gancho (α1 = 0,7, As,calc/As,ef, mínimos da Eq. 59). Quadro de barras (Tabela 7) e massa por bitola nos resultados e na memória. Tela da laje: cartão "Armação" com a planta das posições (positivas em azul, negativas com ganchos em vermelho) e botão do script `.scr` (contorno, barras, rótulos "N1 - 24 ø8 c/20 C=486" e quadro de barras). Testado no navegador (2026-12-09) |
| ❓ | Comprimentos da armação simplificados | Positivas com o vão efetivo inteiro (sem alternar nem descontar a largura das vigas); negativa de uma laje isolada usa o próprio lx (Bastos usa o maior lx das duas lajes, Eq. 63) e gancho com a espessura dela (na Figura 63 o gancho do lado da L2 usa h da L2: L1 dá C = 338 contra 350). Bordas apoiadas e livres sem armadura construtiva/estribo de borda. No pavimento as negativas comuns já seguem a Eq. 63 e os ganchos de cada laje (item 8) |
| ✅ | 8. Armação do pavimento | `calculo/detalhamento_pavimento.py`: positivas e distribuição de cada laje com os positivos compatibilizados, transladadas para a planta; uma negativa por trecho comum (`Compatibilizacao`), com a armadura do trecho (laje de menor d), lx = maior dos menores vãos das duas lajes (Eq. 63) e **arranjo 3** (decisão do usuário, 2026-12-10): trecho reto 1,5·(0,25·lx + lb,nec) (Eq. 65), barras iguais alternadas, gancho h − 2c de cada laje na sua ponta; balanço engastado na vizinha vai da ponta (menos c) até max(l, 0,25·lx + lb,nec) na vizinha (Figura 63, N13); borda engastada sem vizinha usa a negativa da laje isolada (`detalhar(..., bordas_negativas)`). **Barras iguais têm o mesmo número** (decisão do usuário): mesma bitola, espaçamento, comprimento e ganchos; o quadro soma as quantidades (`quadro_de_barras`). `Posicao` ganhou `gancho_fim` (ganchos diferentes nas duas pontas). Tela do pavimento: quadro de barras e massa de aço nos resultados, cartão "Armação do pavimento" em largura total com plantas separadas de positivas e negativas (como as Figuras 62 e 63) e script `.scr` (`script_armacao_pavimento`); histórico com as etapas das negativas (Eq. 63, lb,nec, 1,5·a, ganchos, quantidade), das demais posições e do quadro. Conferido com a Figura 63: L2/L3 C = 267 (Bastos 274, com c = 2 os ganchos dão 8 e 9 em vez de 9 e 10), balanço L1 C = 349 (Bastos 350). Exemplo: 29 posições, 1346,9 kg. `tests/test_detalhamento_pavimento.py`. Testado no navegador (2026-12-10) |
| ❓ | Negativas do pavimento com x/d acima do limite | L2/L4 (x/d = 0,48) e L3/L6 (0,77) aparecem com o alerta "não permitida" nos resultados, mas a armação é detalhada mesmo assim (c/5,6 e c/4). Bastos resolve aumentando h ou com armadura dupla; o Pystruct só avisa |
| ❓ | Quantidade das negativas do pavimento = trecho comum / s | Sem descontar a largura das vigas que cruzam; barra representativa desenhada a 75% do trecho |
| ❓ | Ecs da flecha pela NBR 6118:2014 (αi·αE·5600·√fck), como Bastos, *Vigas* (2024) | Bastos, *Lajes* (2005) usa a NBR 2003 (0,85·5600·√fck): no C25, 2415 × 2380 kN/cm², flecha ≈ 1,5% menor aqui |
| ✅ | Ma da laje em duas direções é o maior momento positivo sem compatibilizar | Na tela do pavimento a flecha usa o positivo compatibilizado, como Bastos (L2: 7,43 × 5,93 kN·m); a laje isolada continua com o momento da tabela (2026-12-09) |
| ❓ | Flecha da laje sem armadura de compressão (ρ' = 0) e com uma só ação variável (rara = g + q) | Caso comum de laje residencial |
| ❓ | fct,m e Ecs só valem até C50 | Acima disso o cálculo segue e mostra aviso |
| ✅ | ρmín fixo em 0,15% | Resolvido: tabela 17.3 conforme o fck (seção 7, 2026-12-07) |
| ❓ | Erros de impressão prováveis na fonte das tabelas | Tipo 2A µx salta de 7,56 (λ = 1,80) para 8,10 (λ = 1,85); tipo 5A µ'x = 8,81 em λ = 1,25 entre 7,72 e 8,59. Mantidos como publicados; o cálculo mostra aviso nessas faixas. Pinheiro, *Fundamentos do concreto* (EESC, 2007), traz os mesmos números (é a mesma origem das tabelas de Bastos), então não serve de conferência independente. Falta outra fonte (Bares original ou tabelas de Czerny) |
| ❓ | Bastos (2005) lê a linha de λ mais próxima; o Pystruct interpola | Ex.: L2 com λ = 1,03 → Bastos usa µx = 2,94 (linha 1,05); interpolado dá 2,84 |
| ✅ | As,mín: Bastos (2005) usa 0,15·d; o Pystruct usa ρmín·b·h (NBR 6118) | Mesmo critério de Bastos, *Vigas* (2024) e Gelain; padronizado em 2026-12-07 |
| ❓ | Mesmo d nas duas direções e nos negativos | Bastos usa d = h − 2,5 (positivos) e d = h − 2,0 (negativos, cobrimento 1,5 cm); a 2ª camada positiva teria d menor |
| ❓ | Laje em uma direção: reação nula nas bordas y | Bastos (item 3.9, fig. 24) sugere, a favor da segurança, a carga do triângulo adjacente |

---

## Histórico

- **2026-10-20**: Separação front/back, nova estrutura de pastas, solver de viga contínua generalizado, testes, correção dos bugs da seção 4.
- **2026-10-21**: Primeiro commit da reorganização no GitHub; início da migração para Flet (rampa e escada).
- **2026-10-21**: Rampa e escada unificadas como laje inclinada, viga com balanços, momento da análise enviado ao dimensionamento, testes da interface.
- **2026-10-22**: Tela da viga no Flet (abas Análise e Dimensionamento, esquema e diagrama no canvas, memória e script do AutoCAD via FilePicker).
- **2026-10-22**: Testes de validação com a bibliografia (`tests/test_bibliografia.py`): flexão confere; escada do Gelain confirma os pontos ❓ de peso próprio, `d` e As,mín.
- **2026-10-22**: Escada corrigida conforme Gelain e Melges (peso próprio com `hm`, `d` a partir de `h`, As,mín = 0,15%·b·h). Lidos os 4 PDFs novos da bibliografia: nenhum tem exemplo reproduzível de rampa ou viga.
- **2026-10-22**: Início das lajes maciças: cálculo da laje armada em uma direção (`calculo/laje.py`).
- **2026-10-22**: Apostila *Lajes de Concreto* (Bastos, 2005) na bibliografia. Laje armada em duas direções pelas tabelas de Bares (tipos 1 a 6), reações por borda, avisos para coeficientes suspeitos da fonte; 114 testes.
- **2026-10-22**: Tela da laje no Flet (quarta aba do app), planta com vínculos e reações, espaçamento máximo adotado nas barras da laje; 121 testes.
- **2026-10-25**: Flecha das lajes (etapa 5): módulo `calculo/flecha.py`, seção "Flecha" na tela da laje, validação com a tabela 19 e os itens 3.18.6.1 a 3.18.6.3 de Bastos (2005); 159 testes. Renomear a pasta para `Pystruct` ficou para quando o Claude Code estiver fechado.
- **2026-12-07**: Commit da flecha das lajes e README atualizado. Panorama geral do app: lacunas registradas na seção 7 (cisalhamento, armadura dupla, flecha da viga, ρmín, memória para todas as estruturas).
- **2026-12-07**: Cisalhamento da viga (Modelo I) no cálculo, na análise (cortantes nos apoios) e na tela, validado com três vigas de Bastos (2024); 180 testes.
- **2026-12-07**: Armadura mínima padronizada em ρmín·bw·h, com ρmín da tabela 17.3 da NBR 6118 conforme o fck, em rampa, escada, laje e viga. Barras de rampa, escada e viga pelo As adotado e rampa adotando As,mín em vez de recusar; 195 testes.
- **2026-12-07**: Altura útil da rampa calculada com a espessura da laje, como na escada; 196 testes.
- **2026-12-07**: Armadura dupla na viga (x limitado a 0,45d, binário A's/As2, verificação de As + A's ≤ 4% Ac); 205 testes.
- **2026-12-07**: Bibliografia nova: Bastos, *Flexão Normal Simples* (2 versões) e *Força Cortante*; Carvalho e Figueiredo, *Cálculo e detalhamento* (4. ed.); Pinheiro, *Fundamentos do concreto* (2007). Armadura dupla validada com Bastos e Carvalho; Pinheiro confirma que as tabelas de lajes vêm da mesma origem; 209 testes.
- **2026-12-07**: Modelo de Cálculo II (θ de 30° a 45°) e redução do cortante junto aos apoios, validados com Bastos, *Força Cortante* (2023); 226 testes.
- **2026-12-07**: Flecha da viga por vão (quase permanente, Branson com A's, linha elástica exata), validada com Bastos, *Vigas* 16.12 e 19.8; 241 testes.
- **2026-12-07**: d da viga medido até o CG das camadas de barras, com redimensionamento; 244 testes.
- **2026-12-07**: φl unificado com a bitola das barras; memória de cálculo em todas as telas de dimensionamento; 249 testes.
- **2026-12-07**: Diagrama de forças cortantes na análise da viga; 251 testes.
- **2026-12-07**: Laje com uma borda livre pelas tabelas de Rocha/Hahn (A-21 a A-27), validada com o exemplo 3.17.2 de Bastos; valores longos no cartão de resultados quebram linha; 271 testes.
- **2026-12-09**: Carga linear na ponta do balanço e parede sobre a laje (distribuída na área em duas direções; região de 2/3·lx em uma direção), validadas com as lajes L1 e L4 do exemplo 3.18 de Bastos; reações escalonadas na planta de lajes estreitas; 283 testes.
- **2026-12-09**: Pavimento com várias lajes e compatibilização dos momentos negativos e positivos (Bastos, Eq. 66), vizinhas detectadas pela posição, tela "Pavimento" com a planta compatibilizada e o exemplo 3.18 completo; 329 testes.
- **2026-12-09**: Detalhamento da armação da laje (posições, comprimentos com lb da NBR 6118, quadro de barras e massa de aço), planta da armação na tela e script do AutoCAD; 346 testes.
- **2026-12-10**: Histórico de cálculo passo a passo, expansível dentro do cartão de resultados de cada aba e incluído na memória .txt; 372 testes.
- **2026-12-10**: Armação do pavimento (negativas comuns no arranjo 3, balanço até a ponta, barras iguais com o mesmo número, quadro somado, plantas de positivas/negativas, script do AutoCAD e histórico); 385 testes.
- **2026-12-10**: Interface tkinter removida; `python -m pystruct` abre o Flet; salvamento continua com a pasta escolhida pelo usuário; 372 testes.
- **2026-12-10**: Versão web estática (Pyodide) com script de geração e publicação automática no GitHub Pages.
- **2026-12-10**: Site no ar no GitHub Pages; aba "Referências" no formato ABNT, também usada nas memórias; 389 testes.
- **2026-12-27**: Login com Google pelo Supabase, desligado enquanto não houver configuração; viabilidade no Pyodide confirmada com Supabase local e provedor simulado; 403 testes.
- **2026-12-27**: Projeto `pystruct` criado no Supabase; login com o Google real testado pelo usuário no site local.
- **2026-12-27**: Termos de uso e política de privacidade (`web/termos.html` e `web/privacidade.html`), pedidos na publicação do login no Google, com links na barra superior; contato pelas issues do GitHub. Atualizar a página antes de salvar projetos na conta.
- **2026-12-27**: Login no ar (PR #7); proposta de plano grátis com 5 projetos salvos, a confirmar.
- **2026-12-29**: Projetos salvos na conta e planos grátis (5 projetos) e pago (sem limite), testados no Supabase local e no site gerado; login no site publicado confirmado pelo usuário; painel do usuário entra nos planos futuros; 434 testes.
- **2026-12-29**: Projetos salvos e planos no ar (PR #8). Painel "Minha conta", com exportação dos dados e exclusão da conta; 441 testes e 26 no banco.
