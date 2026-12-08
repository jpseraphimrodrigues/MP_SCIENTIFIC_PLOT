# Changelog

## Não lançado
- Especificação inicial do produto, arquitetura, requisitos científicos e UX.
- Catálogo de nove referências visuais fornecidas pelo usuário.
- Roadmap, regras de agente, critérios de aceite e prompt inicial.
- Etapa 0: projeto `uv` (src-layout), modelo declarativo validado, renderer independente da UI, janela Qt com canvas, testes headless e CI.
- Etapa 1: importação configurável com prévia e relatório de linhas rejeitadas; linha, dispersão, barra e área; edição de camada, eixos, legenda e tamanho; projeto `.splot.json`; exportação PNG, SVG e PDF; fixture sintética R01.
- Etapa 2: degraus, área entre curvas e condicional, barras agrupadas e empilhadas, hachura, referências e faixas, eixo direito, filtros, duplicar/ordenar camadas, desfazer/refazer, templates, remover fonte e alterar importação; esquema de projeto 2 com migração; exemplos R01–R04 e R08.
- Etapa 3: grade de painéis com proporções e eixos compartilhados, legenda única, anotações com estatísticas (inclusive integral com último intervalo explícito), copiar/mover/replicar painel, arrastar colunas para os eixos, seleção e arraste na figura, presets de tamanho e paleta, escala log, formato de marcas, exportação TIFF e EPS; esquema de projeto 3 com migração; exemplos R01–R06, R08 e R09.
- Etapa 4: transformações declaradas (operações entre colunas, escala, normalização, acumulado, derivada, integral, filtro, grupo, reamostragem, junção por chave, pivot e unpivot) com prévia; barras flutuantes, cor por coluna com colorbar e retângulo; exportação de script Python; esquema de projeto 4 com migração (templates antigos voltam a abrir); exemplo R07.
- Etapa 5: importação e desenho mais rápidos; leitura de arquivos fora da thread da interface, com cancelamento; ajustes para uso por teclado (Ctrl+1/2/3, atalhos sem conflito com os menus); dicas do zoom em português; aviso de zeros à esquerda; mensagem para erro inesperado; manual de uso (`docs/MANUAL.md`) e revisão de licenças.
- Uso: clique na figura destaca a camada, abre as propriedades e posiciona a tabela (cliques repetidos alternam entre sobrepostos); aba Legenda; modos Gráfico, Dados e Lado a lado (a aba Tabela inferior saiu); filtro editável com lista de valores e cópia entre camadas; "Separar por" cria uma camada por valor.
- Uso: botão direito → "Anotar este ponto"; edição, remoção, duplicação e visibilidade de várias camadas selecionadas; caixa de zoom dentro do gráfico (esquema de projeto 5, projetos antigos são migrados); botões de estatística logo abaixo da lista.
- Correção: em painel com eixo direito, a seta de uma anotação do eixo esquerdo apontava para a posição errada (usava a escala direita).
- Janela: sem a barra de ferramentas repetida; modos de visualização e painéis recolhíveis (fonte de dados, camadas, propriedades) como ícones no canto do menu; comandos de camada em ícones e área de camadas menor; ícone do programa e tela de abertura.
- Distribuição: script `installer/build.py` (AppImage e .exe com PyInstaller), workflow manual no GitHub e opção `--selftest`.
- Documentação: guia de desenvolvimento (`docs/DESENVOLVIMENTO.md`); manual com AppImage e `.exe`; pendências de licença para distribuição detalhadas.
- CI: primeira execução no Windows; corrigida a conversão de fim de linha que fazia os testes dos exemplos falharem nele; cada falha de teste aparece como anotação.
- Correção: caixas de zoom, textos e legenda colocados fora do gráfico saíam cortados na figura exportada; agora o gráfico recua para tudo caber, sem mudar o tamanho da figura (e há aviso quando não cabe). Ao arrastar, um contorno acompanha o mouse e o item não pode ser solto fora da figura.
- Correção: com casas decimais definidas no eixo, uma marca podia ser rotulada com um número diferente da posição dela (ex.: 0,925 escrito como 0,93). As marcas automáticas agora cabem no formato escolhido; quando o passo ou o intervalo não permitem, são mostradas mais casas, com aviso.
- Agentes e linha de comando: `scientific-plot-studio-mcp` (MCP por stdio) e `scientific-plot-studio-cli` criam, editam, desfazem e exportam projetos sem abrir a janela, restritos a pastas autorizadas (`docs/MCP.md`). A janela pergunta antes de salvar por cima de um projeto alterado por fora.
