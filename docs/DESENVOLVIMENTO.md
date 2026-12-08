# Guia de desenvolvimento

Como o código está organizado **hoje**. O que o produto deve fazer está em `01` a `07`; por que cada escolha foi feita, em [decisions/](decisions/).

## Ambiente

Requer [uv](https://docs.astral.sh/uv/). Python 3.12 (`.python-version`).

```bash
uv sync --locked
uv run scientific-plot-studio [projeto.splot.json | dados.csv]
uv run pytest
uv run ruff check src tests installer
uv run ruff format --check src tests installer
uv run python tests/bench.py            # tempos de importação e desenho
```

Se houver uma pasta local com scripts seus (ignorada pelo Git ou não), `ruff check .` também a verifica; por isso os comandos acima citam as pastas.

No Linux o Qt precisa de `libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1` e `libgl1`.

## Organização

Pacote em `src/scientific_plot_studio/`:

| Pasta | Responsabilidade | Depende de Qt? |
|---|---|---|
| `models/` | modelo declarativo da figura (`spec.py`) e validação; presets | não |
| `data/` | importação, filtros, transformações, estatísticas | não |
| `rendering/` | o único caminho de desenho (prévia, exportação e script) | não |
| `persistence/` | projeto, template, script exportado, escrita atômica | não |
| `commands/` | desfazer/refazer por cópias do modelo | não |
| `service.py`, `cli.py`, `mcp_server.py` | operações sem janela, para linha de comando e agentes ([MCP.md](MCP.md)) | só a trava de arquivo (`QtCore`) |
| `ui/` | janela, inspetores, diálogos, mouse sobre a figura | sim |

Fluxo: **a interface altera o modelo → o renderer lê o modelo e as tabelas → a mesma figura vai para a tela e para o arquivo.** A interface nunca desenha por conta própria; a exceção é o destaque amarelo da seleção (`ui/canvas.py`), que é só de tela.

A janela (`ui/main_window.py`) monta o layout e os menus. As ações estão em módulos separados: `source_actions`, `transform_actions`, `layer_actions`, `panel_actions`, `file_actions`.

## Regras que o código garante

- O CSV nunca é escrito. `window.raw` guarda o importado; `window.tables`, o resultado com as transformações.
- Nada vindo de arquivo é executado (sem `eval`, `exec` ou `pickle`). O JSON é decodificado campo a campo: campo desconhecido ou tipo errado é erro.
- Na dúvida, recusar e avisar, em vez de adivinhar.
- Arquivos são gravados de forma atômica.

## Formato do projeto

JSON `.splot.json` com `schema_version` (atual: **5**), `sources`, `transforms` e `figure` (painéis → camadas). As versões 1 a 4 abrem e são convertidas; ao salvar por cima, o original fica em `<nome>.v<N>.bak`. Versão mais nova que a do programa é recusada.

| Versão | Acrescentou |
|---|---|
| 2 | composição de camadas |
| 3 | grade de painéis e estatísticas |
| 4 | transformações |
| 5 | caixa de zoom |

Ao acrescentar campos: dar valor padrão, aumentar `SCHEMA_VERSION` e validar em `_validate_layer` ou equivalente. Renomear ou mudar o significado de um campo exige uma conversão em `from_dict` e em `persistence/template.py`.

## Acrescentar um tipo de camada

Pontos a rever (a caixa de zoom, `zoom`, é o exemplo mais recente):

1. `models/spec.py`: família de tipos e validação.
2. `rendering/renderer.py` (`_draw_panel`) e `layers.py`.
3. `ui/fields.py` (`KINDS`), `ui/layer_inspector.py` (`FIELDS_BY_KIND`) e `ui/layer_actions.py` (criação e nome na lista).
4. `ui/legend_inspector.py` e `models/presets.py`, se o tipo não for de dados.
5. `ui/interaction.py`, se puder ser clicado ou arrastado.

## Testes

pytest e pytest-qt; a interface roda com `QT_QPA_PLATFORM=offscreen` (definido em `tests/conftest.py`). Os dados em `tests/fixtures/` são **sintéticos** (`gerar_exemplos.py`); não usar dados reais como fixture sem autorização. `UserWarning` conta como falha.

Diálogos modais travam os testes: substitua a função que os abre. As ações de menu guardam o método no momento da construção, então substitua o que o método chama.

## Integração contínua e distribuição

- `.github/workflows/ci.yml`: lint e testes no Ubuntu e no Windows a cada envio. Cada teste que falha aparece como anotação na execução.
- `.github/workflows/release.yml`: gera os arquivos para distribuir; **só manual** (Actions → Distribuição → Run workflow).
- Local: `uv run --group build python installer/build.py` gera o AppImage (Linux) ou o `.exe` (Windows) em `dist/`.
- Conferir um pacote: `./ScientificPlotStudio-*.AppImage --selftest` abre a janela, exporta os cinco formatos e sai com código 0.

O AppImage gerado numa distribuição nova só roda em sistemas com glibc igual ou mais nova. Para distribuir, use o do workflow, feito no Ubuntu 22.04.

Antes de entregar a terceiros, veja [LICENCAS.md](LICENCAS.md).
