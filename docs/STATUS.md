# Estado do projeto

| Etapa | Estado | Evidência |
|---|---|---|
| 0 Fundação | Validado (somente Linux) | seção "Evidências" |
| 1 Importação e gráfico | Validado (somente Linux), com limitações abaixo | seção "Evidências" |
| 2 Composição P0 | Pendente | — |
| 3 Layouts P1 | Pendente | — |
| 4 Transformações e especiais | Pendente | — |
| 5 Robustez | Pendente | — |

Próxima ação: Etapa 2 (referências, hachura, empilhamento, área entre curvas, eixo direito, duplicar/ordenar camadas, undo/redo, filtros, templates).

## Evidências
Ambiente: Debian, Linux 6.12, 4 núcleos, 15 GB; uv 0.13.10; Python 3.12.16; PySide6 6.12.1; Matplotlib 3.11.2; pandas 3.1.2; NumPy 2.5.5.

| Comando | Resultado |
|---|---|
| `uv sync --locked` | ambiente consistente com `uv.lock` |
| `uv run pytest` | 78 passed |
| `uv run ruff check .` / `ruff format --check .` | sem erros |
| `QT_QPA_PLATFORM=xcb timeout 6 uv run scientific-plot-studio tests/fixtures/r01_sintetico.splot.json` | janela aberta até o timeout (exit 124), sem erros |
| `uv run python tests/bench.py` | importação 100 mil × 20: 4,5 s (alvo < 5 s); desenho de 6 séries × 10 mil pontos aleatórios: 1,4 s (**alvo < 1 s não atingido**); pico 298 MB |

Capturas offscreen da janela (1280×720), do diálogo de importação e do PNG exportado foram inspecionadas durante o desenvolvimento (não versionadas).

## Critérios de `06_testes.md`
| ID | Estado | Observação |
|---|---|---|
| D01, D02 | validado | `tests/test_importer.py` |
| G01 | parcial | seis séries conferidas com o CSV; as três referências são da Etapa 2 |
| G12 | validado para linha e área | `tests/test_renderer.py` |
| P01, P03, S01 | validado | `tests/test_persistence_export.py` |
| P02 | parcial | arquivo movido: relocalização; coluna ausente: erro explícito e escolha manual |
| E01 | validado | dimensões, DPI e SVG vetorial; legenda externa sem corte |
| S02 | validado | exportação recusa sobrescrever sem confirmação |
| U01, U03 | validado | `tests/test_ui_window.py` |
| U02 | parcial | undo/redo é da Etapa 2 |
| U04, U05 | pendente | teclado não auditado; sem worker/cancelamento |

## Não verificado
- Windows (nenhum teste) e CI (sem repositório remoto, nunca executada).
- Checklist manual de usabilidade, HiDPI, tema escuro e arrastar arquivos para a janela.

## Limitações conhecidas
| Limitação | Impacto | Alternativa | Resolve quando |
|---|---|---|---|
| Importação e desenho na thread da interface | janela congela ~4,5 s com 100 mil linhas | aguardar | Etapa 5: worker com progresso e cancelamento |
| Várias camadas de barra se sobrepõem | valores podem ficar escondidos (há aviso) | usar linhas | Etapa 2: agrupar e empilhar |
| Sem undo/redo, duplicar ou reordenar camadas | refazer ajustes à mão | salvar antes de mudanças grandes | Etapa 2 |
| Não remove fonte nem altera opções de importação já feita | fonte errada fica na lista | novo projeto | Etapa 2 |
| Limites manuais de X só para eixo numérico | datas não podem ser recortadas | — | Etapa 2 (filtros) |
| Editar a figura desfaz zoom/pan | vista volta ao automático | usar limites manuais | Etapa 5 |
| Dicas da barra de zoom em inglês | texto do Matplotlib | — | Etapa 5 |
| Códigos com zero à esquerda (`007`) viram número | zeros somem na tabela; arquivo intacto | — | opção "importar como texto" |
