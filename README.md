# Scientific Plot Studio — especificação do projeto

Editor desktop de figuras científicas a partir de CSV, com composição visual de camadas e painéis, sem exigir programação do usuário. Nome provisório. Estado atual: etapas 0 a 5 do roadmap, validadas em Linux (ver [docs/STATUS.md](docs/STATUS.md)).

## Objetivo
Abrir um ou mais CSVs, visualizar os dados, escolher colunas, compor gráficos complexos por cliques e arrastar/soltar, ajustar a aparência com prévia imediata, salvar projetos/templates e exportar figuras reproduzíveis. Priorizar a simplicidade de uso sobre a quantidade de comandos expostos.

**Para usar o programa, leia o [manual](docs/MANUAL.md).** Para usar com Claude Code, Codex ou pela linha de comando, veja [agentes e MCP](docs/MCP.md). Para mexer no código, o [guia de desenvolvimento](docs/DESENVOLVIMENTO.md). O que mudou está no [CHANGELOG](CHANGELOG.md).

## Executar

Requer [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run scientific-plot-studio                                          # janela vazia
uv run scientific-plot-studio tests/fixtures/r04_sintetico.splot.json  # exemplos: r01–r09
uv run pytest && uv run ruff check src tests installer
```

Uso: **Abrir CSV** (ou arraste o arquivo), confira a prévia e importe; escolha o eixo X, selecione as colunas Y e clique em **Adicionar camada(s)**; ajuste nas abas **Camada**, **Painel** e **Figura**; salve o projeto e exporte em PNG, SVG, PDF, TIFF ou EPS.

- **Referências e faixas:** escolha o tipo, clique em adicionar e digite o valor na aba Camada.
- **Barras empilhadas:** dê o mesmo nome em **Pilha** às camadas.
- **Eixo direito, hachura, filtro:** na aba Camada.
- **Templates:** *Arquivo → Salvar como template*; abra outro CSV e use *Aplicar template* para mapear as colunas.
- **Vários painéis:** em **Figura** escolha linhas e colunas; o menu **Gráfico → Painel** copia, move e replica painéis.
- **Texto e estatísticas:** adicione uma camada de texto para a caixa de resumo.
- **Cálculos (envelope, soma, normalização, derivada, integral, junção, pivot):** botão **+ Calcular…**, em três passos e com várias fontes; o CSV não é alterado.
- **Script Python:** *Arquivo → Exportar script Python* (precisa deste pacote instalado).
- **Ponto de interesse:** botão direito sobre o dado → *Anotar este ponto*.
- **Zoom:** use a lupa e clique em **Criar caixa de zoom**.
- **Várias camadas:** Ctrl+clique ou Shift+clique na lista e edite todas juntas.
- **Mais espaço para a figura:** os ícones no fim da barra de ferramentas recolhem os painéis; Ctrl+Shift+F mostra só a figura.
- **Ctrl+Z / Ctrl+Y** desfazem e refazem.

No Linux/X11 o Qt precisa de `libxcb-cursor0`, `libxkbcommon-x11-0`, `libegl1` e `libgl1` (pacotes do sistema, não instalados pelo projeto).

## Gerar o arquivo para distribuir

Cada sistema gera o seu: `uv run --group build python installer/build.py` produz o AppImage no Linux e o `.exe` no Windows, em `dist/`. Pelo GitHub: aba **Actions → Distribuição → Run workflow** e baixe os artefatos. Antes de entregar a terceiros, veja [as licenças](docs/LICENCAS.md).

## Licença

[MIT](LICENSE). As bibliotecas usadas têm licenças próprias, listadas em [docs/LICENCAS.md](docs/LICENCAS.md).

## Ordem de leitura para o agente

1. [AGENTS.md](AGENTS.md): regras obrigatórias de trabalho.
2. [Produto e experiência](docs/01_produto_ux.md): comportamento esperado.
3. [Catálogo gráfico](docs/02_graficos.md): tipos, exemplos e nove referências fornecidas.
4. [Dados e persistência](docs/03_dados.md): importação, transformações, esquema.
5. [Arquitetura e ambiente](docs/04_arquitetura.md): Python, uv, Git, VS Code.
6. [Implementação](docs/05_roadmap.md): fases e entregáveis.
7. [Testes e aceite](docs/06_testes.md): critérios verificáveis.
8. [Prompt inicial](docs/07_prompt_agente.md): instrução para iniciar o repositório.

## Prioridades
- P0: obrigatório para versão utilizável; P1: obrigatório para produto completo pretendido; P2: melhoria opcional, sujeita a justificativa.
- O MVP não é o produto final: os nove exemplos gráficos constituem a meta funcional completa.
- As imagens em `docs/referencias/` são referências de capacidade gráfica, não dados originais nem exigência de copiar problemas de legibilidade.

## Decisões propostas
Aplicativo local multiplataforma (Windows/Linux), Python 3.12 como baseline inicial, PySide6, Pandas, NumPy e Matplotlib; uv para ambiente e lockfile; Git para rastreabilidade. Interface em português inicialmente, preparada para tradução; textos das figuras livres, inclusive inglês e LaTeX matemático do Matplotlib. Essas decisões são propostas de projeto, não escolhas previamente ratificadas pelo usuário. Verificar compatibilidade das versões efetivamente resolvidas no ambiente antes de congelá-las.

Não há CSV real neste pacote. Fixtures sintéticas devem ser produzidas e identificadas como tais. Não se presume o esquema dos CSVs de pesquisa do usuário.
