# Interface V2

Branch `feature/ui-ux-desktop-v2`, a partir de `ff2abed`. Estado: **etapas 1 a 6 prontas em Linux** (offscreen); uso manual pendente.

## Regressão (antes × depois)
Debian, offscreen, mesma máquina, execuções alternadas.

| Medida | Antes | Depois |
|---|---|---|
| Início até a janela, mediana de 15 | 1,71 s | 1,81 s (+6 %) |
| Redesenho do exemplo R04 | 0,52–0,56 s | 0,44–0,49 s |
| Memória de pico | 227 MB | 238 MB (+5 %) |
| Largura do canvas em 1366×768 | 58 % | 60 % |
| Altura mínima da janela | 547 px | 339 px |
| Impressão das exportações PNG R01–R09 | `1689c2c0b32153c6` | `1689c2c0b32153c6` (idênticas) |
| `uv run pytest` | 421 passed | 448 passed |

O início ficou 0,1 s mais lento: a construção da janela paga a folha de estilos e os painéis acopláveis; o perfil não mostrou trabalho desperdiçado. Medições soltas variam de 1,4 a 2,0 s.

Comandos: `uv run python tools/capture_ui.py PASTA [light|dark]`, `uv run scientific-plot-studio --selftest` (exit 0).

## Tamanhos e escalas
`QT_SCALE_FACTOR`, offscreen, exemplo R04, com o tamanho lógico que a escala deixa na tela.

| Tela e escala | Janela lógica | Canvas (largura) | Observação |
|---|---|---|---|
| 1366×768, 100 % | 1366×768 | 60 % | |
| 1366×768, 125 % | 1093×614 | 49 % | abaixo de 55 %; F8, F9 ou modo de foco liberam espaço |
| 1920×1080, 150 % | 1280×680 | 57 % | |
| 1920×1080, 200 % | 960×540 | 42 % | utilizável, com rolagem vertical nos painéis laterais |
| 4K, 200 % | 1920×1040 | 71 % | |

Em nenhum caso o inspetor exigiu rolagem horizontal.

## Capturas
| Tela | Antes | Claro | Escuro |
|---|---|---|---|
| Projeto vazio | ![](ui/antes/1-vazio-light.png) | ![](ui/depois/1-vazio-light.png) | ![](ui/depois/1-vazio-dark.png) |
| CSV carregado | ![](ui/antes/2-csv-light.png) | ![](ui/depois/2-csv-light.png) | ![](ui/depois/2-csv-dark.png) |
| Gráfico simples | ![](ui/antes/3-simples-light.png) | ![](ui/depois/3-simples-light.png) | ![](ui/depois/3-simples-dark.png) |
| Gráfico composto | ![](ui/antes/4-composto-light.png) | ![](ui/depois/4-composto-light.png) | ![](ui/depois/4-composto-dark.png) |
| Composto em 1280×720 | ![](ui/antes/5-composto-1280-light.png) | ![](ui/depois/5-composto-1280-light.png) | ![](ui/depois/5-composto-1280-dark.png) |

O protótipo aprovado na etapa 2 está em `ui/etapa2/`.

## Inventário de funções (todas mantidas)
| Área | Funções | Atalhos |
|---|---|---|
| Arquivo | novo; abrir CSV e projeto; salvar, salvar como; exportar figura e script; salvar e aplicar template; sair; arrastar arquivos para a janela | Ctrl+N, Ctrl+O, Ctrl+Shift+O, Ctrl+S, Ctrl+Shift+S, Ctrl+E, Ctrl+Q |
| Editar | desfazer, refazer; propriedades de camada, painel, figura e legenda | Ctrl+Z, Ctrl+Y, Ctrl+1 a 4 |
| Dados | nova transformação, remover; unidade; localizar arquivo; opções de importação; remover fonte | Ctrl+T |
| Gráfico (menu novo) | adicionar camadas, caixa de zoom, comandos de camada; submenu **Painel** (copiar, remapear, replicar, mover, esvaziar) | Ctrl+↑/↓ na lista |
| Visualizar | gráfico, dados, lado a lado; recolher fonte de dados, camadas e propriedades; **navegar na figura, modo de foco, restaurar layout e tema (novos)** | F5, F6, F7, F8, F4, F9, Ctrl+Shift+F |
| Ajuda (menu novo) | atalhos de teclado, sobre | — |
| Explorador | fonte, eixo X, colunas Y múltiplas, tipo, separar por, arrastar para X/Y1/Y2; **busca de coluna (nova)** | Alt+N, X, Y, R, C |
| Canvas | vista original, anterior, próxima, mover, lupa, caixa de zoom; clique seleciona; botão direito anota; arrastar legenda, texto e caixa | — |
| Camadas | duplicar, remover, mover, visibilidade, edição múltipla, copiar e colar estilo, reordenar painéis | Ctrl+D, Delete, Ctrl+↑/↓, Ctrl+Shift+C/V |

Mudaram de lugar: botões de visão e de painéis (canto do menu → fim da barra); navegação e caixa de zoom (acima da figura → barra principal); coordenadas do mouse (→ barra de status); menu **Painel** (barra de menus → **Gráfico → Painel**; Alt+G abre **Gráfico**, e os campos "Grade" e "Título geral" perderam o atalho de letra).

Passaram a aparecer só quando valem: no inspetor de camada, "Filtros" e "Avançado" começam fechados; no de figura, alturas, larguras, compartilhamento e colunas da legenda única dependem da grade; "Grupos de barras" exige barras; "Formato de data" é do eixo X; posição, colunas e tamanho da legenda somem sem legenda própria do painel.

## Diferenças em relação à especificação
- **Abas de figuras:** o programa tem uma figura por projeto; não foram criadas.
- **Tabela de dados na área inferior:** fica nos modos Dados e Lado a lado, por decisão do autor.
- **Margens e fundo da figura:** o modelo não tem; acrescentar mudaria o formato do projeto.
- **Hierarquia painel/camada:** duas listas lado a lado, não uma árvore.
- **Grupos recolhíveis:** só na aba Camada; Painel, Figura e Legenda são curtas e seguem em lista única.
- **Unidade no explorador:** aparece junto do nome (`coluna [unidade]`), não em coluna própria.

## Não testado
CI da correção de fontes (a primeira execução na `main` falhou por diferença de fonte; testado aqui com fontes de 9 a 13 pt), uso manual no Windows, tela real e HiDPI físico, uso com mouse e teclado por uma pessoa, arrastar painéis acopláveis, leitor de tela, troca do tema do sistema com o programa aberto.
