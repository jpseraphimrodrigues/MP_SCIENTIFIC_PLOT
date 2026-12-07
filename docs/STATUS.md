# Estado do projeto

| Etapa | Estado | Evidência |
|---|---|---|
| 0 Fundação | Validado (somente Linux) | seção "Evidências" |
| 1 Importação e gráfico | Validado (somente Linux) | seção "Evidências" |
| 2 Composição P0 | Validado (somente Linux), com limitações abaixo | `tests/test_references.py`, `tests/test_composition.py`, `tests/test_ui_composition.py` |
| 3 Layouts P1 | Pendente | — |
| 4 Transformações e especiais | Pendente | — |
| 5 Robustez | Pendente | — |

Próxima ação: Etapa 3 (subplots/GridSpec, eixos compartilhados, legenda global, anotações e estatísticas, copiar painel, arrastar e soltar, presets, TIFF/EPS).

## Evidências
Ambiente: Debian, Linux 6.12, 4 núcleos, 15 GB; uv 0.13.10; Python 3.12.16; PySide6 6.12.1; Matplotlib 3.11.2; pandas 3.1.2; NumPy 2.5.5.

| Comando | Resultado |
|---|---|
| `uv sync --locked` | ambiente consistente com `uv.lock` |
| `uv run pytest` | 140 passed |
| `uv run ruff check .` | sem erros |
| `QT_QPA_PLATFORM=xcb timeout 6 uv run scientific-plot-studio tests/fixtures/r03_sintetico.splot.json` | janela aberta até o timeout (exit 124) |
| 2500 ações aleatórias na interface (offscreen, script não versionado) | nenhuma exceção |
| `uv run python tests/bench.py` (várias execuções) | importação 100 mil × 20: 4,5–6,3 s (**alvo < 5 s nem sempre atingido**); desenho 6 × 10 mil pontos aleatórios: 1,4–1,6 s (**alvo < 1 s não atingido**); pico 298 MB |

Aceite da Etapa 2: R01–R03 e painel principal de R04 e R08 como projetos de exemplo em `tests/fixtures/` (dados sintéticos, gerados por `gerar_exemplos.py`), inspecionados visualmente, reabertos e exportados em teste.

## Critérios de `06_testes.md`
| ID | Estado | Observação |
|---|---|---|
| D01, D02 | validado | importação |
| D03–D05 | pendente | alinhamento, integral e derivada são da Etapa 4 |
| D06 | validado | pilha com unidades conflitantes bloqueada; mesmo eixo com unidades diferentes avisa (sem conversão) |
| G01–G03, G08, G10, G12 | validado | |
| G04 | parcial | painel principal; segundo painel na Etapa 3 |
| G05–G07, G09 | pendente | Etapas 3 e 4 |
| G11 | pendente | escala log não implementada |
| P01, P03, P04, S01, S02 | validado | |
| P02 | validado | relocalização; coluna ausente gera erro e escolha manual |
| E01 | validado | |
| E02 | pendente | Etapa 4 |
| U01–U03 | validado | |
| U04, U05 | pendente | teclado não auditado; sem worker/cancelamento |

## Não verificado
- Windows (nenhum teste) e CI (sem repositório remoto, nunca executada).
- Checklist manual de usabilidade, HiDPI, tema escuro, arrastar arquivos para a janela e menu de contexto com o mouse.
- Nenhum CSV real do usuário.

## Limitações conhecidas
| Limitação | Impacto | Alternativa | Resolve quando |
|---|---|---|---|
| Área entre curvas usa duas colunas da mesma fonte | não cruza CSVs diferentes | juntar as colunas num CSV | Etapa 4: alinhamento explícito |
| Máximo/mínimo por linha (caso extra de R02) não é calculado | envelope exige colunas prontas | calcular antes | Etapa 4 |
| Caixa de resumo (R04) e anotações | figura sem texto estatístico | editar depois | Etapa 3 |
| Referência vertical só em X numérico | não marca instantes em eixo de data | X em horas | Etapa 3 |
| Camadas do eixo direito ficam sempre acima das do esquerdo | `zorder` não cruza eixos; legenda "automática" ignora o eixo esquerdo | escolher a posição da legenda | sem solução simples no Matplotlib |
| Sem escala log, formato de ticks, grade menor, tamanho da legenda | ajustes finos indisponíveis | — | Etapa 3 |
| Ctrl+Z dentro de campo de texto desfaz só o texto | pode confundir | usar o botão Desfazer | Etapa 5 |
| Importação e desenho na thread da interface | janela congela alguns segundos em arquivos grandes | aguardar | Etapa 5: worker com cancelamento |
| Editar a figura desfaz zoom/pan | vista volta ao automático | limites manuais | Etapa 5 |
| Nomes de fonte no template são genéricos (`fonte1`) | menos legível | editar o JSON | Etapa 3 |
| Dicas da barra de zoom em inglês | texto do Matplotlib | — | Etapa 5 |
| Códigos com zero à esquerda (`007`) viram número | zeros somem na tabela; arquivo intacto | — | opção "importar como texto" |
