# Estado do projeto

| Etapa | Estado | Evidência |
|---|---|---|
| 0 Fundação | Validado (Linux) | ver abaixo |
| 1 Importação e gráfico | Em execução | — |
| 2 Composição P0 | Pendente | requisitos documentados |
| 3 Layouts P1 | Pendente | referências fornecidas |
| 4 Transformações e especiais | Pendente | referências fornecidas |
| 5 Robustez | Pendente | critérios documentados |

## Etapa 0 — evidências (Debian, Linux 6.12, uv 0.13.10, Python 3.12.16)
- `uv run pytest`: 16 passed (modelo, renderer headless, canvas offscreen).
- `uv run ruff check .`: sem erros.
- `QT_QPA_PLATFORM=xcb timeout 6 uv run python -m scientific_plot_studio`: janela permaneceu aberta até o timeout (exit 124), sem mensagens de erro.
- CI (`.github/workflows/ci.yml`) **criada e não executada**: o repositório não tem remoto.
- Windows: **não testado**.

Próxima ação: Etapa 1.
