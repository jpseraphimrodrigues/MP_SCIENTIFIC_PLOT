# Estado do projeto

| Etapa | Estado | Evidência |
|---|---|---|
| 0 Fundação | Validado (Linux; testes automáticos também no Windows) | seção "Evidências" |
| 1 Importação e gráfico | Validado (Linux; testes automáticos também no Windows) | seção "Evidências" |
| 2 Composição P0 | Validado (Linux; testes automáticos também no Windows) | `tests/test_references.py`, `tests/test_composition.py`, `tests/test_ui_composition.py` |
| 3 Layouts P1 | Validado (Linux; testes automáticos também no Windows), com limitações abaixo | `tests/test_references.py`, `tests/test_layouts.py`, `tests/test_statistics.py`, `tests/test_ui_layouts.py` |
| 4 Transformações e especiais | Validado (Linux; testes automáticos também no Windows), com limitações abaixo | `tests/test_transforms.py`, `tests/test_special.py`, `tests/test_script.py`, `tests/test_ui_transforms.py`, `tests/test_references.py` |
| 5 Robustez | Parcial: Windows sem uso manual; itens P2 não feitos | `tests/test_background.py`, `tests/test_ui_robustness.py`, `docs/MANUAL.md`, `docs/LICENCAS.md` |

2026-12-08: CI aprovado no Ubuntu e no Windows em `9ea7f94` (execução 48090338683). AppImage gerado localmente (Debian 13, 105 MB) com `--selftest` saindo com 0 e licenças em `usr/share/licenses/`. Workflow Distribuição aprovado em `0176f1e` (execução 48093707507): `.exe` e AppImage gerados, com o `--selftest` dos dois aprovado.

Próxima ação: baixar o artefato `ScientificPlotStudio-windows` e usar o programa num Windows de verdade. Licença do projeto: MIT (2026-12-08); nos pacotes ainda faltam os avisos das bibliotecas do sistema ([LICENCAS.md](LICENCAS.md)).

Manual de uso: [MANUAL.md](MANUAL.md) (ainda não seguido por outra pessoa).

## Evidências
Ambiente: Debian, Linux 6.12, 4 núcleos, 15 GB; uv 0.13.10; Python 3.12.16; PySide6 6.12.1; Matplotlib 3.11.2; pandas 3.1.2; NumPy 2.5.5.

| Comando | Resultado |
|---|---|
| `uv sync --locked` | ambiente consistente com `uv.lock` |
| `uv run pytest` | 518 passed |
| `uv run ruff check src tests installer tools` e `ruff format --check src tests installer tools` | sem erros |
| CI no GitHub, commit `42f1aa0` (Ubuntu e Windows) | lint e testes aprovados nos dois |
| `ScientificPlotStudio-0.1.0-x86_64.AppImage --selftest` (offscreen) | exit 0: janela criada e PNG, SVG, PDF, TIFF e EPS exportados |
| AppImage aberto em X11 com o exemplo R07 | janela aberta até o timeout (exit 124) |
| `QT_QPA_PLATFORM=xcb timeout 6 uv run scientific-plot-studio tests/fixtures/r07_sintetico.splot.json` | janela aberta até o timeout (exit 124) |
| captura offscreen 1280×720, abas Camada, Painel e Figura | inspecionada, sem controles cortados na horizontal (script não versionado) |
| 4000 ações aleatórias na interface, com seleção múltipla, zoom e botão direito (offscreen, script não versionado) | nenhuma exceção após as correções |
| `uv run python tests/bench.py` (2 execuções) | importação 100 mil × 20: 4,2 s (alvo < 5 s); desenho/exportação 6 × 10 mil: 0,5 s em curvas suaves e **1,2 s em ruído puro** (alvo < 1 s); pico 300 MB |

Aceite da Etapa 4: os nove casos como exemplos, reabertos, exportados e comparados com o script exportado. R07 inspecionado visualmente.

Aceite da Etapa 3: R01–R06, R08 e R09 como projetos de exemplo em `tests/fixtures/` (dados sintéticos, gerados por `gerar_exemplos.py`), reabertos e exportados em teste; um teste verifica que nenhum título, rótulo, marca, legenda ou anotação é cortado ou sobreposto no tamanho de cada exemplo. R04–R06, R08 e R09 também foram inspecionados visualmente.

## Agentes (MCP) e linha de comando
Validado em Linux por `tests/test_service.py` e `tests/test_cli_mcp.py`: leitura de colunas, gráfico temporal com eixo direito e hachura entre horas, exportação PNG/SVG/PDF, desfazer, reabertura, bloqueio de caminhos externos, escritas simultâneas e protocolo MCP por stdio com o cliente do próprio SDK. **Não testado com um agente real** (Claude Code 2.1.339 e codex-cli 0.172.0 instalados) nem uso manual no Windows (os testes automáticos passam lá). Fora do escopo, por decisão do autor: janela atualizada ao vivo e chat embutido.

## Interface V2
Etapas 1 a 6 na branch `feature/ui-ux-desktop-v2`, validadas em Linux offscreen (testes, capturas, escalas 125–200 % e comparação das exportações). Falta uso manual, inclusive no Windows; ver [UI_UX.md](UI_UX.md).

## Calcular (três passos)
Branch `feature/calcular-passo-a-passo`; desenho e plano em `docs/superpowers/`. Validado em Linux offscreen: `tests/test_calc_engine.py`, `tests/test_calc_consumers.py`, `tests/test_ui_calc.py`, `uv run pytest` (518 passed), `--selftest` (exit 0), exportações R01–R09 idênticas. **Não verificado:** uso por uma pessoa, Windows e CI desta branch.

## Manual em PDF
`docs/manual/Manual-Scientific-Plot-Studio.pdf` (31 páginas), gerado de `docs/manual/manual.md` por `QT_QPA_PLATFORM=offscreen uv run --with reportlab python tools/manual/build.py`. As telas são capturas da janela real em Linux offscreen, tema claro, com dados fictícios; as páginas foram conferidas visualmente. **Não verificado:** leitura por um usuário novo, impressão em papel e telas no Windows. Ao mudar a interface, gerar de novo.

## Critérios de `06_testes.md`
| ID | Estado | Observação |
|---|---|---|
| D01, D02 | validado | importação |
| D03, D05 | validado | junção explícita com relatório; derivada recusa Δt ≤ 0 |
| D04 | validado | integral com último intervalo explícito (estatística de anotação) |
| D06 | validado | pilha com unidades conflitantes bloqueada; mesmo eixo com unidades diferentes avisa (sem conversão) |
| G01–G06, G08–G12 | validado | |
| G07 | validado | segmentos fornecidos como dados |
| P01, P03, P04, S01, S02 | validado | |
| P02 | validado | relocalização; coluna ausente gera erro e escolha manual |
| E01 | validado | |
| E02 | validado | imagem do script igual, pixel a pixel, à do programa nos nove exemplos |
| U01–U03 | validado | |
| U04 | validado por eventos simulados | falta conferência humana, leitor de tela não testado |
| U05 | validado, com limite | leitura em thread com cancelamento; o desenho continua na thread da interface |

## Não verificado
- `.exe` para Windows: gerado e com `--selftest` aprovado no GitHub (execução 48093707507), mas nunca aberto por uma pessoa.
- Windows: só os testes automáticos; ninguém usou a janela nele.
- AppImage: o do GitHub é gerado no Ubuntu 22.04; o local (`dist/`, Debian 13) exige glibc 2.39 ou mais nova. Nenhum dos dois foi testado em máquina limpa.
- Checklist manual de usabilidade; HiDPI e tema escuro em tela real (só capturas offscreen).
- Arrastar e soltar (arquivos, colunas, legenda, anotações, caixa de zoom), lupa e menus de contexto com mouse real; só testados por eventos simulados.
- EPS e TIFF abertos em outros programas.
- Nenhum CSV real do usuário.

## Limitações conhecidas
| Limitação | Impacto | Alternativa | Resolve quando |
|---|---|---|---|
| Painéis não ocupam várias linhas/colunas | só grade regular (alturas e larguras relativas) | ajustar proporções | se algum caso exigir |
| Uma figura por projeto (sem abas) | uma figura por arquivo | vários projetos | se pedido |
| Legenda "fora" de um painel, em figura com vários painéis, pode cobrir o eixo direito | sobreposição | usar legenda única da figura ou dentro do painel | sem solução simples |
| Legenda única não pode ser arrastada | só abaixo, à direita ou acima | — | se pedido |
| Ao arrastar, só um contorno acompanha o mouse; a figura é redesenhada ao soltar | o gráfico pode se reacomodar e o item mudar um pouco de lugar | arrastar de novo | se incomodar |
| Com caixa de zoom, texto ou legenda movida, o layout é medido uma ou duas vezes a mais | redesenho do projeto de teste do usuário passou de cerca de 0,5 s para 0,8 s | — | se incomodar |
| EPS não tem transparência | itens translúcidos ficam opacos (com aviso) | exportar PDF ou SVG | limitação do formato |
| Área entre curvas usa duas colunas da mesma tabela | CSVs diferentes precisam de junção | *Calcular → Faixa menor–maior* ou *Alinhar duas fontes* | comportamento previsto |
| Script exportado precisa do pacote instalado | não roda só com Matplotlib | instalar o pacote | se for preciso compartilhar sem ele |
| Templates não levam tabelas derivadas | junção/pivot refeitos à mão | usar o projeto | se pedido |
| Cálculo em uso não pode ser alterado (decisão do autor) | é preciso copiar e trocar a fonte nas curvas | salvar como cópia | se incomodar |
| Editar um filtro com várias condições mostra só a primeira | as demais são mantidas sem edição | criar outro filtro | se pedido |
| Texto de "Anotar este ponto" é fixo | não acompanha mudança nos dados | anotar de novo | se pedido |
| Caixa de zoom não repete anotações nem faz a legenda desviar | pode haver sobreposição | arrastar a caixa ou a legenda | se pedido |
| Sem exportação de dados derivados em CSV | não dá para salvar a coluna calculada | — | se pedido (opcional na especificação) |
| Camadas do eixo direito ficam sempre acima das do esquerdo | `zorder` não cruza eixos; legenda "automática" ignora o eixo esquerdo | escolher a posição da legenda | sem solução simples no Matplotlib |
| Ctrl+Z dentro de campo de texto desfaz só o texto | pode confundir | usar Editar → Desfazer | se pedido |
| Desenho e transformações na thread da interface | pausa em arquivos muito grandes (sem decimação) | filtrar ou reamostrar | se medido como problema |
| Editar a figura desfaz zoom/pan | vista volta ao automático | limites manuais | se pedido |
| Sem salvamento automático (opcional na especificação) | queda do programa perde o não salvo | Ctrl+S | se pedido |
| Itens P2: lote, histograma/boxplot/heatmap | não existem | um projeto/template por figura | se pedido |
| Em 1366×768 a 125 %, a figura ocupa 49 % da largura | prévia menor | F8, F9 ou Ctrl+Shift+F | se incomodar |
| `.exe` e AppImage sem assinatura | o sistema pode avisar que o autor é desconhecido | — | se for distribuir |
| Script exportado não roda a partir do AppImage/`.exe` | precisa do código-fonte | exportar PDF/SVG | se pedido |
| Códigos com zero à esquerda (`007`) viram número | zeros somem na tabela, com aviso; arquivo intacto | — | opção "importar como texto" |
