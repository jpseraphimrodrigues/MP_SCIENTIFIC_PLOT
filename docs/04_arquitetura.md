# 04 — Arquitetura, stack e ambiente de desenvolvimento

## Stack proposta
Python 3.12, PySide6/Qt Widgets, Matplotlib (QtAgg no desktop, Agg nos testes headless), pandas, numpy. Modelos tipados com dataclasses e validação explícita ou Pydantic se justificado. pytest, pytest-qt, Ruff; mypy opcional com adoção gradual. uv para resolver dependências e executar. Evitar frameworks web, Electron, dois motores de renderização e abstrações prematuras. PyQtGraph somente se benchmark demonstrar necessidade e sem divergência científica da prévia.

## Estrutura sugerida
```text
scientific-plot-studio/
  README.md
  AGENTS.md
  pyproject.toml
  uv.lock
  .python-version
  .gitignore
  .vscode/launch.json
  .vscode/settings.json
  src/scientific_plot_studio/
    __init__.py
    __main__.py
    app.py
    models/          # FigureSpec, PanelSpec, AxisSpec, LayerSpec, DataSource
    data/            # import, registry, validation, transform, alignment
    rendering/       # renderer, layers, layout, styles, export
    persistence/     # JSON, templates, migrations
    commands/        # undo/redo e operações editáveis
    ui/              # main_window, canvas, data_panel, inspector, dialogs
    resources/       # ícones, temas, exemplos
  tests/
    unit/
    integration/
    ui/
    fixtures/        # CSV sintético, JSON e casos de referência
  docs/
  CHANGELOG.md
```
Não criar arquivos vazios apenas para cumprir árvore. Começar pelo núcleo mínimo modular; nomes de módulos podem evoluir com justificativa.

## Fluxo de responsabilidade
```mermaid
flowchart LR
 A[CSV local] --> B[Importador e registro]
 B --> C[Dados e transformações]
 D[Interface Qt] --> E[Comandos e FigureSpec]
 E --> F[Renderer Matplotlib]
 C --> F
 F --> G[Canvas QtAgg]
 F --> H[Exportação]
 E --> I[Projeto JSON e template]
 I --> E
```
Renderer recebe especificação validada e data resolver, retorna Figure e diagnóstico; não depende de widgets. Usar API orientada a objetos do Matplotlib, não estado global de pyplot. Um único caminho de render para exportação e preview, com diferenças somente de tamanho/resolução/interação explícitas. Não reconstruir tabela ou reler CSV a cada ajuste de cor. Cache com invalidação baseada em fonte/transformação. Atualizar preview com debounce (proposta 150 ms) e cancelar resultados obsoletos. Qt GUI somente na thread principal; importações e cálculos pesados em worker; não manipular artistas Matplotlib do canvas em thread concorrente. Exportação bloqueante com progresso inicialmente ou processo separado seguro se necessário.

## Ambiente inicial (comandos propostos)
Se repositório ainda não existe, iniciar Git e criar `pyproject.toml` com build backend para pacote src-layout e entry point `scientific-plot-studio`. Não executar init por cima de projeto existente.
```bash
uv python install 3.12
uv python pin 3.12
uv add pyside6 matplotlib pandas numpy
uv add --dev pytest pytest-qt ruff
uv sync --locked
uv run python -m scientific_plot_studio
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
Antes do primeiro `uv add`, garantir `pyproject.toml` válido (pode usar `uv init --package` em diretório novo). Definir `requires-python` coerente. Versionar lockfile; atualizar dependências deliberadamente com testes. Comandos são orientações, não foram executados neste pacote documental. VS Code: Python extension, interpreter `.venv` (selecionar por plataforma), debug via módulo `scientific_plot_studio`, terminal padrão, pytest habilitado, Ruff opcional. Não fixar caminhos absolutos de máquina. No Linux, documentar dependências do Qt/Wayland/X11 se necessárias; não instalar bibliotecas de sistema automaticamente.

## Git e CI
Versionar documentação, código, testes, fixtures pequenas, configurações compartilháveis e lockfile. Ignorar `.venv/`, caches, builds, logs, dados reais de pesquisa, exports locais e segredos. Branches curtas por etapa; mensagens claras. CI GitHub Actions sugerida: Windows e Ubuntu, setup uv, sync locked, Ruff, pytest; ambiente headless `QT_QPA_PLATFORM=offscreen` quando compatível, smoke test visual manual em cada SO. Não presumir disponibilidade de runner gráfico. Não publicar artefatos que contenham CSV privado.

## Desempenho e segurança
Meta inicial proposta em máquina de referência documentada: CSV 100 mil linhas × 20 colunas, importação e primeira renderização sem congelamento prolongado; medir tempo e RSS, alvo de importação <5 s e atualização simples <1 s para 6 séries de 10 mil pontos, sem tratar metas como garantias universais. Para milhões de pontos, decimação apenas visual e indicada, preservando picos/lacunas quando possível; export integral ou escolha expressa. Cancelamento de worker, limites para tamanho/complexidade de JSON, validação de caminhos, nenhum download automático, erros com contexto sem conteúdo sensível. Se exportar CSV derivados, avisar sobre células textuais potencialmente interpretadas como fórmulas por planilhas e oferecer modo seguro sem alterar os dados-fonte.

## Distribuição (P2)
Primeiro executar por uv. Depois avaliar PyInstaller ou alternativa, build independente por SO, licenças de dependências, avisos e fontes; smoke test do pacote em máquina limpa. Não prometer um executável universal Windows/Linux. Sem instalador obrigatório para validar MVP.
