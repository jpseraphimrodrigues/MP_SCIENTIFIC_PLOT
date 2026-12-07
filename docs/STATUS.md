# Estado do projeto

| Etapa | Estado | Evidência |
|---|---|---|
| 0 Fundação | Validado (somente Linux) | seção "Evidências" |
| 1 Importação e gráfico | Validado (somente Linux) | seção "Evidências" |
| 2 Composição P0 | Validado (somente Linux) | `tests/test_references.py`, `tests/test_composition.py`, `tests/test_ui_composition.py` |
| 3 Layouts P1 | Validado (somente Linux), com limitações abaixo | `tests/test_references.py`, `tests/test_layouts.py`, `tests/test_statistics.py`, `tests/test_ui_layouts.py` |
| 4 Transformações e especiais | Validado (somente Linux), com limitações abaixo | `tests/test_transforms.py`, `tests/test_special.py`, `tests/test_script.py`, `tests/test_ui_transforms.py`, `tests/test_references.py` |
| 5 Robustez | Pendente | — |

Próxima ação: Etapa 5 (robustez, teclado, arquivos grandes, manual de uso).

**Pendência pedida pelo usuário:** manual de uso (como gerar os próprios gráficos), a escrever ao final do desenvolvimento.

## Evidências
Ambiente: Debian, Linux 6.12, 4 núcleos, 15 GB; uv 0.13.10; Python 3.12.16; PySide6 6.12.1; Matplotlib 3.11.2; pandas 3.1.2; NumPy 2.5.5.

| Comando | Resultado |
|---|---|
| `uv sync --locked` | ambiente consistente com `uv.lock` |
| `uv run pytest` | 304 passed |
| `uv run ruff check .` e `ruff format --check .` | sem erros |
| `QT_QPA_PLATFORM=xcb timeout 6 uv run scientific-plot-studio tests/fixtures/r07_sintetico.splot.json` | janela aberta até o timeout (exit 124) |
| captura offscreen 1280×720, abas Camada, Painel e Figura | inspecionada, sem controles cortados na horizontal (script não versionado) |
| 2400 ações aleatórias na interface (offscreen, script não versionado) | nenhuma exceção |
| `uv run python tests/bench.py` (várias execuções) | importação 100 mil × 20: 4,5–6,4 s (**alvo < 5 s nem sempre atingido**); desenho 6 × 10 mil pontos aleatórios: 1,4–1,8 s (**alvo < 1 s não atingido**); pico 298 MB |

Aceite da Etapa 4: os nove casos como exemplos, reabertos, exportados e comparados com o script exportado. R07 inspecionado visualmente.

Aceite da Etapa 3: R01–R06, R08 e R09 como projetos de exemplo em `tests/fixtures/` (dados sintéticos, gerados por `gerar_exemplos.py`), reabertos e exportados em teste; um teste verifica que nenhum título, rótulo, marca, legenda ou anotação é cortado ou sobreposto no tamanho de cada exemplo. R04–R06, R08 e R09 também foram inspecionados visualmente.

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
| U04, U05 | pendente | teclado não auditado; sem worker/cancelamento |

## Não verificado
- Windows (nenhum teste) e CI (sem repositório remoto, nunca executada).
- Checklist manual de usabilidade, HiDPI, tema escuro.
- Arrastar e soltar (arquivos, colunas, legenda, anotações) e menu de contexto com mouse real; só testados por eventos simulados.
- EPS e TIFF abertos em outros programas.
- Nenhum CSV real do usuário.

## Limitações conhecidas
| Limitação | Impacto | Alternativa | Resolve quando |
|---|---|---|---|
| Painéis não ocupam várias linhas/colunas | só grade regular (alturas e larguras relativas) | ajustar proporções | se algum caso exigir |
| Uma figura por projeto (sem abas) | uma figura por arquivo | vários projetos | se pedido |
| Legenda "fora" de um painel, em figura com vários painéis, pode cobrir o eixo direito | sobreposição | usar legenda única da figura ou dentro do painel | sem solução simples |
| Legenda única não pode ser arrastada | só abaixo, à direita ou acima | — | se pedido |
| Arrastar legenda/anotação só atualiza ao soltar | sem prévia durante o arraste | — | Etapa 5 |
| EPS não tem transparência | itens translúcidos ficam opacos (com aviso) | exportar PDF ou SVG | limitação do formato |
| Área entre curvas usa duas colunas da mesma tabela | CSVs diferentes precisam de junção | *Dados → Nova transformação → Alinhar* | comportamento previsto |
| Script exportado precisa do pacote instalado | não roda só com Matplotlib | instalar o pacote | se for preciso compartilhar sem ele |
| Templates não levam tabelas derivadas | junção/pivot refeitos à mão | usar o projeto | se pedido |
| Transformação não é editável | remover e criar de novo | — | se pedido |
| Sem exportação de dados derivados em CSV | não dá para salvar a coluna calculada | — | se pedido (opcional na especificação) |
| Camadas do eixo direito ficam sempre acima das do esquerdo | `zorder` não cruza eixos; legenda "automática" ignora o eixo esquerdo | escolher a posição da legenda | sem solução simples no Matplotlib |
| Ctrl+Z dentro de campo de texto desfaz só o texto | pode confundir | usar o botão Desfazer | Etapa 5 |
| Importação e desenho na thread da interface | janela congela alguns segundos em arquivos grandes | aguardar | Etapa 5: worker com cancelamento |
| Editar a figura desfaz zoom/pan | vista volta ao automático | limites manuais | Etapa 5 |
| Dicas da barra de zoom em inglês | texto do Matplotlib | — | Etapa 5 |
| Códigos com zero à esquerda (`007`) viram número | zeros somem na tabela; arquivo intacto | — | opção "importar como texto" |
