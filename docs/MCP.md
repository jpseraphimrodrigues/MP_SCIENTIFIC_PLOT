# Agentes (MCP) e linha de comando

Um agente (Claude Code, Codex ou outro cliente MCP) pode criar e editar projetos `.splot.json` e exportar figuras. A janela do programa não é controlada: depois, abra o projeto gerado.

Funciona pelo código-fonte. O AppImage e o `.exe` não incluem esta parte.

## Instalar

```bash
cd /caminho/para/MP_SCIENTIFIC_PLOT
uv sync --locked              # para quem desenvolve (já inclui o SDK MCP)
uv sync --extra mcp --no-dev  # só para usar
```

## Conectar o agente

`--root` é a pasta que o agente pode ler e gravar. É obrigatório e pode ser repetido. **Inclua também a pasta onde estão os CSVs.** Use caminhos absolutos.

**Claude Code**

```bash
claude mcp add --scope user scientific-plot-studio -- \
  /caminho/MP_SCIENTIFIC_PLOT/.venv/bin/scientific-plot-studio-mcp \
  --root /caminho/das/figuras --root /caminho/dos/resultados
```

Confira com `/mcp` dentro do Claude Code.

**Codex**

```bash
codex mcp add scientific-plot-studio -- \
  /caminho/MP_SCIENTIFIC_PLOT/.venv/bin/scientific-plot-studio-mcp \
  --root /caminho/das/figuras
```

Confira com `codex mcp list`. No Windows o executável é `.venv\Scripts\scientific-plot-studio-mcp.exe`.

Depois peça em linguagem comum, por exemplo: *"com o CSV resultados/dia.csv, faça um gráfico da potência no tempo, a tensão no eixo direito e hachure das 15h às 18h; salve em figuras/dia.splot.json e exporte em PDF"*.

## Ferramentas

| Ferramenta | O que faz |
|---|---|
| `catalog` | tipos de camada, transformações e todas as opções, com os padrões |
| `inspect_csv` | colunas, tipos, vazios e intervalo; linhas só com `sample_rows` (máximo 20) |
| `describe_project` | fontes, colunas, figura e avisos |
| `create_project`, `add_data` | projeto novo e ligação com um CSV (o ID da fonte vem do nome do arquivo) |
| `add_layer`, `update_layer`, `remove_layer` | séries, referências, faixas, textos e caixa de zoom |
| `configure_panel`, `configure_figure` | eixos, legenda, tamanho e grade de painéis |
| `add_transform`, `remove_transform` | cálculos declarados. `new_table: true` cria uma fonte nova; `sources` (uma por coluna) e `keys` (coluna que casa as linhas em cada fonte) combinam arquivos; `op: "range"` é a faixa menor–maior |
| `preview_figure` | imagem da figura, para o agente conferir (só no MCP) |
| `export_figure` | PNG, SVG, PDF, TIFF ou EPS |
| `undo`, `redo` | desfaz e refaz o que foi feito por estas ferramentas (30 passos) |

Também há o recurso `splot://catalog`.

## Linha de comando

As mesmas operações, sem agente. Os nomes usam hífen; a ajuda é `--help`.

```bash
s() { uv run scientific-plot-studio-cli --root . "$@"; }   # atalho para bash e zsh
s create-project fig.splot.json
s add-data fig.splot.json dia.csv
s add-layer fig.splot.json line --x hora --y potencia
s add-layer fig.splot.json line --x hora --y tensao --options '{"axis": "right"}'
s add-layer fig.splot.json vspan --options '{"value": "2026-01-01 15:00", "value2": "2026-01-01 18:00", "hatch": "//"}'
s configure-panel fig.splot.json p1 '{"y_axis": {"label": "kW"}}'
s export-figure fig.splot.json fig.pdf
```

Datas em `value`, `value2` e `arrow_x` são escritas como `AAAA-MM-DD HH:MM`. Se o eixo X for numérico (hora 0 a 23), use números.

## Segurança e privacidade

- **O que o agente lê vai para o provedor do modelo** (Anthropic, OpenAI): nomes de arquivos e colunas, intervalos mínimo e máximo, textos da figura, a imagem de pré-visualização e as linhas pedidas com `sample_rows`. Não use com dados que não possam sair do computador.
- Só são acessados arquivos dentro das pastas `--root`, inclusive os CSVs citados por um projeto. Links e `..` são resolvidos antes da verificação.
- Não há execução de código nem de comandos: só os campos do modelo da figura.
- CSVs nunca são alterados. Nada é substituído sem `overwrite`.
- Um pedido que quebre a figura (coluna inexistente, cálculo impossível) é recusado e nada é gravado.
- Duas alterações simultâneas no mesmo projeto são feitas uma de cada vez.
- A restrição de pastas vale para estas ferramentas. Um agente com permissão de terminal tem os próprios acessos, controlados por ele.

## Com o programa aberto

A janela não recarrega sozinha. Se o agente alterar um projeto aberto, **reabra-o**. Ao salvar por cima de uma alteração feita por fora, o programa pergunta antes.

O histórico do `undo` fica em `.<projeto>.history`, ao lado do projeto, e pode ser apagado. Se o projeto for salvo pelo programa, o `undo` das ferramentas é recusado, para não apagar o seu trabalho.
