# Manual de uso — como gerar os seus gráficos

Nenhum passo exige escrever código. O programa **nunca altera o seu CSV**.

## 1. Abrir o programa

Há três formas. Em todas aparece a tela de abertura enquanto o programa carrega.

**Linux, pelo AppImage** (não precisa instalar nada):

```bash
chmod +x ScientificPlotStudio-0.1.0-x86_64.AppImage   # só na primeira vez
./ScientificPlotStudio-0.1.0-x86_64.AppImage
```

**Windows, pelo `.exe`:** dê dois cliques. A primeira abertura demora alguns segundos, e o Windows pode avisar que o editor é desconhecido, porque o arquivo não é assinado.

**Pelo código-fonte**, num terminal, na pasta do projeto:

```bash
cd ~/DEV_Projects/MP_SCIENTIFIC_PLOT
uv run scientific-plot-studio
```

Se o terminal responder que `uv` não existe, use `~/.local/bin/uv` no lugar de `uv`.

## 2. A janela

| Onde | O que há |
|---|---|
| Barra de ferramentas | abrir, salvar, desfazer, navegação da figura, caixa de zoom e exportar. Tema claro ou escuro em **Visualizar → Tema** |
| Barra de ferramentas | abrir, salvar, desfazer, navegar na figura e exportar; à direita, **Gráfico**, **Dados**, **Lado a lado** (F5, F6, F7) e três ícones que recolhem **Fonte de dados** (F8), **Camadas e avisos** (F4) e **Propriedades** (F9) |
| Esquerda | **Fonte de dados**, **Eixo X**, **Colunas Y**, **Tipo**, **Separar por** e o botão **Adicionar camada(s)** |
| Centro | a figura, a tabela ou as duas |
| Direita | abas **Camada** (a série selecionada), **Painel** (eixos), **Figura** (tamanho e grade) e **Legenda**; em **Camada**, clique em **Filtros** ou **Avançado** para abrir. Só aparecem as opções que têm efeito |
| Embaixo | listas de **Painéis** e **Camadas** e os **Avisos** |

Uma **camada** é uma coisa desenhada: uma linha, um conjunto de barras, uma área, uma referência ou um texto. Um gráfico é uma pilha de camadas.

**Olhe os Avisos** quando algo não aparecer: o programa explica por que não desenhou.

### Clicar na figura

Clique numa linha, barra ou área: ela fica **destacada em amarelo** (só na tela, nunca na figura exportada), as propriedades aparecem na aba **Camada** e a tabela vai para a linha daquele ponto. Se houver coisas sobrepostas, **clique de novo no mesmo lugar** para passar à de baixo. Clique num espaço vazio para tirar o destaque. Duplo clique na legenda abre a aba **Legenda**.

### Anotar um ponto

Clique com o **botão direito** sobre uma linha, ponto ou barra e escolha **Anotar este ponto**. Sai uma caixa com os valores daquele ponto e uma seta até ele. Arraste a caixa para ajustar; o texto se edita na aba **Camada**. O texto é fixo: se os dados mudarem, anote de novo.

### Editar várias camadas de uma vez

Na lista **Camadas**, use Ctrl+clique ou Shift+clique. A aba **Camada** mostra só o que vale para todas (cor, traço, espessura, eixo etc.). **(vários)** indica que elas diferem; só muda o campo em que você mexer. Os ícones de **duplicar**, **remover**, colar estilo e a caixa de visibilidade também valem para todas as selecionadas.

### Caixa de zoom

1. Clique na **lupa** da barra de ferramentas e desenhe um retângulo sobre a região de interesse.
2. Clique em **Criar caixa de zoom** (à direita da lupa).

A figura volta ao normal e ganha uma caixa ampliada, ligada à região original, que sai na exportação. Se você levar a caixa (ou um texto, ou a legenda) para fora do gráfico, o gráfico encolhe para tudo caber; o tamanho da figura não muda. Arraste a caixa para movê-la; na aba **Camada** ajuste os limites (X e Y), o tamanho, a cor e a ligação. Sem usar a lupa antes, a caixa começa no terço central do eixo X. Ela mostra as camadas do mesmo eixo Y, sem as anotações.

## 3. O primeiro gráfico

1. **Abrir CSV** (ou arraste o arquivo para a janela).
2. Na janela de importação, confira a prévia. Se as colunas ou os números estiverem errados, ajuste **Delimitador**, **Decimal** (vírgula para CSV brasileiro) ou **Codificação**. Clique em **Importar**.
3. Escolha o **Eixo X** (por exemplo, a hora).
4. Selecione uma ou várias **Colunas Y** (Ctrl+clique ou Shift+clique).
5. Escolha o **Tipo** e clique em **Adicionar camada(s)**.
6. Na aba **Painel**, escolha o eixo em **Eixo a editar** e escreva o **Rótulo** (ex.: `Tensão (pu)`). Mínimo e máximo ficam automáticos se você deixar em branco.
7. Na aba **Camada**, mude cor, traço e marcador. Na aba **Legenda**, dê os nomes.
8. **Salvar** (Ctrl+S) guarda o projeto. **Exportar figura** (Ctrl+E) gera PNG, SVG, PDF, TIFF ou EPS.

Para artigos, prefira **PDF** ou **SVG**. Para Word ou apresentação, **PNG**.

### Formato esperado do CSV

Uma linha de cabeçalho e uma coluna por grandeza:

```text
hora;PV1;PV2
0;1,001;0,998
1;1,003;1,000
```

Datas no formato `AAAA-MM-DD HH:MM` são reconhecidas sozinhas. Para outros, preencha **Formato de data** na importação (ex.: `%d/%m/%Y %H:%M`).

Para exercitar sem dados seus, abra os exemplos `tests/fixtures/r01_sintetico.splot.json` até `r09_sintetico.splot.json` (**Abrir projeto**).

## 4. Receitas

| Quero | Como fazer |
|---|---|
| Linha de limite (ex.: 1,05 pu) | **Tipo** → *Referência horizontal* → adicionar → aba **Camada**, **Valor** `1,05` |
| Faixa sombreada | *Faixa horizontal* ou *vertical* → preencha início e fim |
| Área entre duas curvas | *Área / entre curvas* → em **Segunda curva** escolha a outra coluna |
| Hachurar só onde passa do limite | área com **Linha de base** = limite e **Preencher** = *onde Y > base* |
| Barras empilhadas | adicione as barras e escreva o **mesmo nome** em **Pilha** em cada uma |
| Segundo eixo Y | aba **Camada**, **Eixo Y** = *direito* (ou arraste a coluna para *Solte aqui: Y direito*) |
| Escala log | aba **Painel**, **Escala** = *logarítmica* |
| Uma linha para cada PV, barra ou cenário | em **Separar por**, escolha a coluna antes de adicionar: sai uma camada por valor, filtrada e com o nome certo (até 32) |
| Mostrar só parte dos dados | aba **Camada**: **Filtrar coluna**, **Condição**, **Valor** (a lista traz os valores que existem), **Adicionar filtro** |
| Mudar um filtro já feito | clique nele na lista, altere os campos e use **Atualizar filtro selecionado** |
| Mesmo filtro em várias camadas | **Copiar filtros para…** (substitui os filtros das camadas marcadas, no mesmo painel) |
| Renomear, esconder ou mover a legenda | aba **Legenda**: marque o que aparece, duplo clique no nome para mudar; **Posição** e **Colunas**. A ordem é a da lista de camadas |
| Ampliar um trecho dentro do gráfico | lupa, depois **Criar caixa de zoom** |
| Texto, ou caixa com média e energia | **Tipo** → *Anotação / estatísticas* → adicionar → **Adicionar estatística…** |
| Vários gráficos na mesma figura | aba **Figura**, **Grade pronta**; selecione o painel na lista antes de adicionar camadas |
| Mesma escala e uma legenda só | aba **Figura**: **compartilhar X/Y** e **Legenda única** |
| Repetir um painel para várias unidades | menu **Gráfico → Painel** → *Copiar para…* e depois *Remapear colunas…*; se os dados têm uma coluna "unidade", use *Replicar por valores de uma coluna…* |
| Tamanho de coluna de artigo | aba **Figura**, **Tamanho pronto**; confira o resultado exportado |
| Figura em preto e branco | aba **Figura**, **Paleta** = *Monocromática* |
| Mesma aparência em outro CSV | **Arquivo → Salvar como template**; abra o outro CSV e use **Aplicar template** |

**Energia a partir de potência:** use a estatística *integral no tempo*, não *soma*. Escolha o **Método** conforme a medida (valor médio do intervalo = retângulo; leitura instantânea = trapézio) e informe a **Duração da amostra aberta** quando a última amostra também vale por um intervalo.

## 5. Cálculos com os dados

Clique em **+ Calcular…** no painel Dados (ou Ctrl+T) e siga os três passos:

1. **O que fazer:** escolha o cartão (*Resumir linhas*, *Combinar colunas*, *Transformar uma coluna*, *Juntar ou reorganizar*) e a operação.
2. **Com quais dados:** responda só o que aquela operação precisa. Em *Subtrair* e *Dividir* você escolhe a ordem.
3. **Conferir:** compare o **Antes** e o **Depois**, leia os avisos, dê o nome e clique em **Criar**.

Cada cálculo vira uma **fonte de dados nova** com o nome que você deu. O CSV não é alterado.

**Envelope (faixa menor–maior):** *Resumir linhas → Faixa menor–maior*, marque as colunas e diga *para cada* o quê (ex.: `hora`). **Criar e desenhar a faixa** já coloca a área no painel. Vale para dados com uma linha por barra ou uma coluna por barra.

**Vários CSV:** em somar, subtrair, multiplicar, dividir, menor/maior/média por linha e na faixa, marque colunas de arquivos diferentes. O programa pergunta **qual coluna casa as linhas** em cada um; nunca casa pela posição. Fora da faixa, essa coluna não pode se repetir dentro do arquivo: filtre ou resuma antes.

**Editar ou remover:** em **Cálculos do projeto**, no fim do painel Dados (Enter edita, Delete remove). Um cálculo **em uso** por uma curva ou por outro cálculo nunca muda: você pode **salvar como cópia** ou cancelar. Para o gráfico passar a usar a cópia, troque a **Fonte** na curva. Para remover, retire antes o que o usa.

## 6. Barras flutuantes (gráfico de "tanques")

1. No CSV, tenha uma linha por segmento: categoria, **base**, **altura** e, se quiser cor, um valor (ex.: hora).
2. Adicione camadas do tipo *Barra* com a altura em Y.
3. Na aba **Camada**: **Base por coluna**, **Cor por coluna** e **Título da barra de cores**.
4. Na aba **Painel**, desmarque **Grupos de barras: lado a lado**.

O programa só desenha os segmentos que você fornece; ele não decide qual energia saiu primeiro.

## 7. Script Python

**Arquivo → Exportar script Python** gera um arquivo que refaz a figura:

```bash
uv run python caminho/figura.py figura.pdf
```

Rode a partir da pasta do código-fonte: o script precisa do pacote instalado, o que o AppImage e o `.exe` não oferecem. Deixe os CSVs na pasta do script, como indicado ao exportar.

## 8. Se algo der errado

| Problema | O que fazer |
|---|---|
| Tudo numa coluna só ao importar | troque o **Delimitador** |
| Números viraram texto | troque **Decimal** ou **Milhar**; veja qual valor o aviso cita |
| Acentos estranhos | **Codificação** = Windows-1252 |
| Códigos como `007` viraram `7` | o aviso indica a coluna; o programa ainda não importa a coluna como texto |
| "Não foi possível carregar" ao abrir projeto | o CSV mudou de lugar: **Dados → Localizar arquivo da fonte** |
| A camada não aparece | veja a aba **Avisos** e se a caixa da camada está marcada |
| "O layout não coube" | aumente a figura ou reduza legenda e textos |
| Errei | **Ctrl+Z** desfaz; **Ctrl+Y** refaz (menu **Editar**) |
| Sumiu um painel da janela | clique no ícone dele no fim da barra de ferramentas (ou F8, F4, F9), ou **Visualizar → Restaurar layout padrão**; o programa lembra o layout ao reabrir |
| O AppImage não abre | rode pelo terminal para ver a mensagem; pode faltar `libfuse2` (alternativa: acrescente `--appimage-extract-and-run`) |

Para pedir figuras a um agente (Claude Code, Codex) ou gerá-las pelo terminal, veja [MCP.md](MCP.md).

## 9. Atalhos

Ctrl+O abrir CSV · Ctrl+Shift+O abrir projeto · Ctrl+S salvar · Ctrl+E exportar · Ctrl+T calcular · Ctrl+1/2/3/4 camada, painel, figura e legenda · F5/F6/F7 gráfico, dados e lado a lado · F8/F4/F9 recolher fonte de dados, camadas e propriedades · Ctrl+Shift+F modo de foco (só a figura) · Ctrl+D duplicar camada · Delete remover camada · Ctrl+↑/↓ mover camada ou painel.
