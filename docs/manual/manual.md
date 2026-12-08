# 1. Antes de começar

O **Scientific Plot Studio** faz figuras científicas a partir de arquivos CSV, sem programar. Você escolhe as colunas, ajusta a aparência e exporta a figura para o artigo, a dissertação ou a apresentação.

Três garantias valem em todo o programa:

- **O seu CSV nunca é alterado.** O programa só lê o arquivo.
- **Nada é feito escondido.** Os dados não são ordenados, interpolados, normalizados ou convertidos sem você pedir. Um valor que falta continua faltando.
- **Tudo fica no seu computador.** Não há login, nuvem nem envio de dados.

## Cinco palavras que aparecem sempre

| Palavra | O que é |
| **Fonte de dados** | um CSV aberto, ou o resultado de um cálculo |
| **Camada** | uma coisa desenhada: uma curva, um conjunto de barras, uma linha de limite, um texto |
| **Painel** | um par de eixos com as suas camadas |
| **Figura** | a imagem inteira, com um ou vários painéis |
| **Projeto** | o arquivo `.splot.json` que guarda tudo para você continuar depois |

> Dica: pense num gráfico como uma pilha de camadas. Para mudar uma coisa, selecione a camada dela.

## Os arquivos de exemplo

Junto com este manual há a pasta `exemplos`, com três CSVs de **dados fictícios** usados em todas as telas:

| Arquivo | Conteúdo |
| `tensoes.csv` | tensão de três barras (PV1, PV2, PV3), uma coluna por barra |
| `barras.csv` | uma linha por barra e por hora: máximo e mínimo de quatro barras |
| `energia.csv` | geração e carga, em kW, ao longo de um dia |

Abra um deles e repita os passos enquanto lê.

# 2. Instalar e abrir

## Windows

Extraia o arquivo `.zip` e dê dois cliques no `.exe`. Não há instalação.

- A primeira abertura demora alguns segundos.
- O Windows pode mostrar o aviso do SmartScreen, porque o arquivo não é assinado: clique em **Mais informações** e em **Executar assim mesmo**.
- Se for passar o programa para outra pessoa, envie junto a pasta `licencas`.

## Linux

Use o AppImage. Na primeira vez, dê permissão de execução:

```
chmod +x ScientificPlotStudio-0.1.0-x86_64.AppImage
./ScientificPlotStudio-0.1.0-x86_64.AppImage
```

Se não abrir, falta provavelmente a biblioteca `libfuse2`. Como alternativa, acrescente `--appimage-extract-and-run` ao comando.

## A partir do código-fonte

Para quem tem o repositório e a ferramenta `uv`, na pasta do projeto:

```
uv run scientific-plot-studio
```

# 3. Conhecendo a janela

![As seis áreas da janela](shot:janela)

| Nº | Área | Para que serve |
| 1 | Barra de ferramentas | abrir, salvar, desfazer, navegar na figura, exportar; à direita, os modos de visualização e os botões que recolhem os painéis |
| 2 | **Dados** | escolher a fonte, o eixo X, as colunas Y e o tipo; botão **+ Calcular…** |
| 3 | Figura | a prévia, do jeito que vai sair |
| 4 | **Propriedades** | abas **Camada**, **Painel**, **Figura** e **Legenda** |
| 5 | **Camadas e avisos** | a lista de painéis e de camadas, e a aba **Avisos** |
| 6 | Barra de status | coordenadas sob o mouse, número de linhas e de avisos, escala da prévia |

> Atenção: quando algo não aparecer na figura, **abra a aba Avisos**. O programa escreve ali por que não desenhou. Ela também informa coisas normais, como "filtro ativo: 24 de 96 linhas".

## Arrumar a janela

- **F8**, **F4** e **F9** mostram ou escondem os painéis Dados, Camadas e Propriedades.
- **Ctrl+Shift+F** é o modo de foco: só a figura.
- Você pode arrastar os painéis para outros lados. O programa lembra o arranjo.
- Perdeu alguma coisa? **Visualizar → Restaurar layout padrão**.
- Tema claro, escuro ou o do sistema: **Visualizar → Tema**. O tema muda só a janela, nunca a figura.

# 4. Abrir os seus dados

## Como deve ser o CSV

Uma linha de cabeçalho com os nomes e uma coluna para cada grandeza:

```
hora;PV1;PV2
0;1,001;0,998
1;1,003;1,000
```

São aceitos arquivos `.csv`, `.tsv` e `.txt`, de até 500 MB.

## A janela de importação

Clique em **Abrir CSV** (Ctrl+O) ou arraste o arquivo para dentro da janela.

![Janela de importação](shot:importar){85%}

1. **Delimitador** e demais opções: o programa tenta adivinhar; confira.
2. Relatório: tipo de cada coluna, quantos valores faltam e os problemas encontrados.
3. Prévia das primeiras 200 linhas. A importação lê o arquivo todo.
4. **Importar** conclui.

| Opção | Quando mexer |
| **Delimitador** | tudo apareceu numa coluna só |
| **Decimal** | os números viraram texto (CSV brasileiro usa vírgula) |
| **Milhar** | números como 1.234,5 |
| **Codificação** | acentos estranhos: experimente Windows-1252 |
| **Linha do cabeçalho** | o arquivo começa com linhas de explicação, ou não tem cabeçalho |
| **Linhas a ignorar após o cabeçalho** | há uma linha de unidades logo abaixo dos nomes |
| **Valores ausentes** | o seu arquivo marca falhas com outro texto, como `-999` |
| **Formato de data** | datas que não são `AAAA-MM-DD HH:MM`; por exemplo `%d/%m/%Y %H:%M` |

Se alguma linha não puder ser lida, o programa mostra quais são e **pergunta antes de continuar**.

> Atenção: códigos com zeros à esquerda, como `007`, são lidos como o número `7`. O programa avisa, mas ainda não permite importar a coluna como texto.

## Unidades

Clique com o botão direito numa coluna e escolha **Definir unidade…** (ou menu **Dados**). A unidade é só uma informação: **nenhum valor é convertido**. Ela ajuda o programa a recusar contas sem sentido, como somar kW com pu.

## Ver a tabela

**F5** mostra o gráfico, **F6** os dados e **F7** os dois lado a lado.

![Gráfico e tabela lado a lado](shot:lado_a_lado)

## Mudou o arquivo de lugar ou a importação ficou errada?

No menu **Dados**, com a fonte escolhida:

- **Localizar arquivo da fonte…**: aponta o projeto para o CSV no lugar novo.
- **Opções de importação da fonte…**: refaz a leitura com outras opções.
- **Remover fonte**: só funciona se nenhuma camada ou cálculo a usar.

# 5. O primeiro gráfico, passo a passo

Vamos usar `exemplos/tensoes.csv`.

## Passo 1: escolher o que desenhar

![Do arquivo às curvas](shot:escolher)

1. **Fonte de dados**: o arquivo aberto.
2. **Eixo X**: escolha `hora`.
3. **Colunas Y**: marque PV1, PV2 e PV3 com Ctrl+clique ou Shift+clique. Há um campo para procurar colunas pelo nome.
4. **Tipo**: Linha.
5. **Adicionar camada(s)**.

> Dica: você também pode **arrastar colunas** para a figura. Aparecem três alvos: *X*, *Y esquerdo* e *Y direito*.

## Passo 2: uma curva para cada coluna

![Três camadas criadas](shot:linhas)

Cada coluna virou uma camada, com cor própria, e já aparece na lista **Camadas**.

## Passo 3: uma linha de limite

Em **Tipo**, escolha **Referência horizontal** e clique em **Adicionar camada(s)**.

![Linha de limite em 1,05 pu](shot:referencia)

1. Na aba **Camada**, dê o **Nome na legenda**.
2. Em **Valor / início**, escreva `1,05`.
3. A referência entra na lista como qualquer camada.

## Passo 4: título e eixos

Na aba **Painel**:

![Aba Painel](shot:painel)

1. Abas das propriedades (atalhos Ctrl+1 a Ctrl+4).
2. **Eixo a editar**: X, Y esquerdo ou Y direito.
3. **Rótulo**: o nome do eixo, por exemplo `Tensão (pu)`.
4. **Mínimo** e **Máximo**: em branco, ficam automáticos.

## Passo 5: salvar e exportar

- **Ctrl+S** salva o projeto, para você continuar depois.
- **Ctrl+E** exporta a figura em PNG, SVG, PDF, TIFF ou EPS.

# 6. Os tipos de camada

Escolha o **Tipo** antes de adicionar, ou troque depois na aba **Camada**.

## Curvas e pontos

::grade fig:t_linha|Linha fig:t_degraus|Degraus fig:t_dispersao|Dispersão fig:t_eixo_direito|Eixo_Y_direito

- **Linha**: o caso comum, uma grandeza ao longo do tempo.
- **Degraus**: para valores que valem por um intervalo. Em **Degrau**, diga se o valor vale *após o ponto*, *antes* ou *centrado*.
- **Dispersão**: só os pontos. Em **Cor por coluna**, a cor passa a representar uma terceira grandeza, com barra de cores.

## Barras

::grade fig:t_barras|Lado_a_lado fig:t_empilhadas|Empilhadas

- Várias camadas de **Barra** ficam lado a lado.
- Para **empilhar**, escreva o mesmo nome no campo **Pilha** de cada uma.
- **Largura da barra** e **Hachura** ficam na parte *Aparência*.

**Barras flutuantes** (gráfico de "tanques"): tenha no CSV uma linha por segmento, com a categoria, a **base** e a **altura**. Adicione barras com a altura em Y; na aba **Camada** escolha **Base por coluna** e, se quiser, **Cor por coluna**. Na aba **Painel**, desmarque **Grupos de barras: lado a lado**.

## Áreas

::grade fig:t_area|Entre_curvas fig:t_hachura|Hachura_condicional

- **Área**: preenche da **Linha de base** até a curva.
- **Entre curvas**: escolha a outra coluna em **Segunda curva**. As duas precisam estar na mesma fonte.
- **Destacar só o que passa de um limite**: ponha o limite em **Linha de base**, escolha **Preencher: onde Y > base** e uma **Hachura**. Em *Avançado*, **interpolar** leva o preenchimento até o ponto exato do cruzamento.

## Referências, faixas e retângulo

![](fig:t_referencias){60%}

| Tipo | O que preencher |
| Referência horizontal ou vertical | **Valor** |
| Faixa horizontal ou vertical | **Valor / início** e **Fim** |
| Retângulo | X inicial, X final, Y inicial e Y final |

Com datas no eixo X, digite como `2026-01-31 18:00`.

## Anotação e estatísticas

![](fig:t_estatisticas){60%}

Escolha **Anotação / estatísticas** e adicione. Escreva o **Texto** ou clique em **Adicionar estatística…** para o programa calcular a partir dos dados.

![Escolhendo uma estatística](shot:estatistica){60%}

As opções são média, mínimo, máximo, soma, desvio padrão, RMSE (erro em relação a uma coluna de referência) e **integral no tempo**.

Na integral, o **método** muda o resultado. Escolha o que corresponde à sua medição:

| Método | Use quando |
| Trapézio | cada linha é uma leitura instantânea |
| Retângulo à esquerda | o valor vale até a próxima linha |
| Retângulo à direita | o valor vale desde a linha anterior |

Nos dois métodos de retângulo, uma amostra fica sem intervalo: a última (à esquerda) ou a primeira (à direita). Se ela também vale por um tempo, informe a **Duração da amostra aberta**. Em potência média de hora em hora, por exemplo, com duração 1 a energia cobre 24 horas, e não 23.

> Atenção: a **Unidade mostrada** é só o texto que acompanha o número. Nada é convertido.

As estatísticas respeitam os **filtros** da camada de anotação.

Para fórmulas no texto, rótulos e legenda, use a notação do Matplotlib entre cifrões, como `$V_{max}$`.

## Caixa de zoom

![](fig:t_zoom){60%}

1. Clique na **lupa** da barra e desenhe um retângulo sobre o trecho.
2. Clique em **Criar caixa de zoom**, o botão ao lado da lupa.

A figura volta ao normal e ganha a caixa ampliada, ligada à região original. Arraste a caixa para posicioná-la; na aba **Camada** ajuste limites, tamanho, cor e ligação. Ela mostra as camadas do mesmo eixo Y, sem as anotações.

# 7. Ajustar as camadas

## A aba Camada

![Aba Camada](shot:camada){45%}

Só aparecem as opções que têm efeito no tipo escolhido. Elas se dividem em **Dados**, **Aparência**, **Avançado** e **Filtros**: clique no título para abrir ou fechar.

## Selecionar

- Clique na lista **Camadas** ou **diretamente na figura**. A camada fica destacada em amarelo (só na tela) e a tabela vai até o ponto clicado.
- Com coisas sobrepostas, **clique de novo no mesmo lugar** para passar à de baixo.

![Camada destacada](shot:destaque)

## Esconder, ordenar, duplicar, remover

- A caixinha ao lado do nome **esconde** a camada sem apagar.
- A ordem da lista é a ordem do desenho e da legenda. Use as setas ou **Ctrl+↑ / Ctrl+↓**.
- **Ctrl+D** duplica; **Delete** remove.

## Várias camadas de uma vez

Selecione com Ctrl+clique ou Shift+clique. A aba **Camada** mostra o que vale para todas. **(vários)** indica valores diferentes; só muda o campo em que você mexer.

## Copiar estilo

Selecione uma camada, **Ctrl+Shift+C**; selecione as outras, **Ctrl+Shift+V**. Vão cor, espessura, traço, marcador, opacidade, hachura, contorno, preenchimento e ordem.

## Uma curva para cada barra, cenário ou unidade

Quando o CSV tem uma coluna que diz a quem cada linha pertence, como `pv` em `barras.csv`, use **Separar por**.

![Separar por](shot:separar)

1. Escolha a coluna em **Separar por** antes de adicionar.
2. Sai uma camada para cada valor, já com o nome certo (até 32 de uma vez).
3. Cada uma tem o seu filtro, que pode ser visto e mudado.

## Filtros

Na aba **Camada**, abra **Filtros**:

1. **Filtrar coluna**, **Condição** (igual, diferente, maior, menor) e **Valor**. A lista traz os valores que existem.
2. **Adicionar filtro**. Vários filtros valem juntos.
3. Para mudar, clique no filtro, altere e use **Atualizar filtro selecionado**.
4. **Copiar filtros para…** leva os mesmos filtros a outras camadas do painel.

O filtro vale só para aquela camada. Os dados continuam inteiros.

# 8. Eixos e escalas

Tudo na aba **Painel**; escolha antes o **Eixo a editar**.

| Opção | Efeito |
| Mínimo e Máximo | limites; em branco, automáticos |
| Escala | linear ou logarítmica |
| Sentido: invertido | o eixo cresce ao contrário |
| Passo das marcas | de quanto em quanto aparecem os números |
| Casas decimais | quantas casas nos números do eixo |
| Formato de data | por exemplo `%H:%M` ou `%d/%m` |
| Rotação | inclina os textos quando não cabem |
| Grade e Grade menor | linhas de fundo |

Os campos numéricos aceitam vírgula. Um campo com borda vermelha tem um valor inválido; passe o mouse para ver o motivo.

## Segundo eixo Y

Para grandezas de unidades diferentes, como potência e tensão: na aba **Camada**, escolha **Eixo Y: direito**, ou arraste a coluna para o alvo *Y direito*.

> Atenção: **cada eixo tem a sua escala.** Uma linha de limite vale só para o eixo em que foi colocada. Se uma curva da mesma grandeza for parar no eixo direito, ela pode parecer passar do limite sem ter passado. Antes de concluir algo, confira o campo **Eixo Y** da curva.

> Atenção: nesta versão, **rolar a roda do mouse sobre uma lista ou um campo numérico muda o valor**, mesmo sem clicar. Ao rolar o painel de propriedades, deixe o ponteiro sobre os nomes à esquerda. Se mudar algo sem querer, use **Ctrl+Z**.

# 9. Legenda

![Aba Legenda](shot:legenda){45%}

- Marque o que deve aparecer. **Duplo clique** (ou F2) muda o nome.
- **Posição**: automática, os cantos, o centro, fora à direita, fora abaixo.
- **Colunas** e **Tamanho** da letra.
- Você pode **arrastar a legenda** na figura.
- Duplo clique na legenda, na figura, abre esta aba.

# 10. A figura: tamanho, cores e vários painéis

![Aba Figura](shot:figura){45%}

## Tamanho

Defina largura e altura **em centímetros**, como a figura vai entrar no documento. Assim o tamanho da letra sai correto.

| Tamanho pronto | Medidas | Letra |
| Coluna simples | 85 × 62 mm | 8 pt |
| Coluna dupla | 180 × 100 mm | 9 pt |
| Apresentação | 254 × 143 mm | 14 pt |

São pontos de partida; confira as regras da revista. O **DPI** vale para PNG e TIFF (300 é o usual para impressão).

## Paleta

- **Padrão**: as cores usuais.
- **Distinguível (Okabe-Ito)**: legível para quem não distingue certas cores.
- **Monocromática**: tons de cinza, com traços, marcadores e hachuras diferentes, para impressão em preto e branco.

A paleta é aplicada às séries de dados; séries de mesmo nome recebem o mesmo estilo em todos os painéis.

## Vários painéis

![Quatro painéis com eixos compartilhados](fig:paineis)

1. Na aba **Figura**, escolha uma **Grade pronta** (ou informe linhas e colunas, até 8 × 8).
2. Na lista **Painéis**, selecione um painel **antes** de adicionar camadas.
3. Ajuste **Alturas** e **Larguras relativas**, por exemplo `2 1`.
4. **Compartilhar X** ou **Y** usa a mesma escala; **Rótulos só nas bordas** evita repetição.
5. **Legenda única** põe uma só legenda para a figura toda.

## Repetir um painel

Botão direito na lista **Painéis** (ou **Gráfico → Painel**):

- **Copiar para…**: copia o painel atual para outro.
- **Remapear colunas…**: troca as colunas de um painel copiado.
- **Replicar por coluna…**: cria um painel para cada valor de uma coluna (até 64). Painéis como os quatro acima saem assim, a partir de `barras.csv`.
- **Mover antes/depois** e **Esvaziar**.

# 11. Trabalhar direto na figura

| Gesto | O que faz |
| Clique numa curva | seleciona a camada e mostra o ponto na tabela |
| Botão direito num ponto | **Anotar este ponto**: caixa com os valores e uma seta |
| Botão direito no fundo do gráfico | atalhos para painel, figura e caixa de zoom |
| Arrastar legenda, texto ou caixa de zoom | muda a posição |
| Duplo clique na legenda | abre a aba Legenda |

O texto de **Anotar este ponto** é fixo: se os dados mudarem, anote de novo.

Se você levar uma caixa, um texto ou a legenda para fora do gráfico, o gráfico encolhe para tudo caber; o tamanho da figura não muda.

## Navegar

Na barra de ferramentas: **casa** (vista original), **setas** (vista anterior e próxima), **cruz** (mover) e **lupa** (ampliar). A navegação serve para olhar: editar a figura volta à vista automática. Para fixar um recorte, use os limites na aba **Painel** ou uma caixa de zoom.

> Dica: com a lupa ou a cruz ligadas, o clique não seleciona camadas. Clique no botão de novo para desligar.

# 12. Calcular

O botão **+ Calcular…** (Ctrl+T) faz contas com os dados sem planilha e sem tocar no CSV. **Cada cálculo vira uma fonte de dados nova**, com o nome que você der.

![Onde fica](shot:botao_calcular)

## Passo 1: o que fazer

![Os quatro cartões](shot:calcular1){80%}

## Passo 2: com quais dados

![Marcar as colunas](shot:calcular2){80%}

O programa pergunta só o que aquela operação precisa.

## Passo 3: conferir

![Antes e depois](shot:calcular3){80%}

1. **Antes**: os dados que entram.
2. **Depois**: o resultado.
3. Dê um nome. Leia também os avisos, que dizem, por exemplo, quantos valores faltavam.
4. **Criar**, ou **Criar e desenhar a faixa**.

## O resultado

![O envelope desenhado](shot:envelope)

1. O cálculo fica em **Cálculos do projeto**, no fim do painel Dados.

## Todas as operações

| Grupo | Operação | O que faz |
| Resumir linhas | Faixa menor–maior | o envelope: menor e maior valor para cada hora |
|  | Média, soma… por grupo | um valor para cada grupo de linhas |
|  | Resumir por intervalo de tempo | por exemplo, a média a cada hora |
|  | Filtrar linhas | só as linhas que atendem uma condição |
| Combinar colunas | Somar, multiplicar | a + b + …; a × b × … |
|  | Subtrair, dividir | a − b; a ÷ b, na ordem que você escolher |
|  | Menor, maior, média de cada linha | compara as colunas linha a linha |
| Transformar uma coluna | Mudar a escala | multiplica e soma um valor |
|  | Normalizar | divide pelo máximo ou por um valor nominal |
|  | Acumular | soma acumulada |
|  | Derivar no tempo | quanto muda por unidade de tempo |
|  | Integrar no tempo | por exemplo, potência vira energia |
| Juntar ou reorganizar | Alinhar duas fontes | põe lado a lado, casando uma coluna |
|  | Longo → largo | uma coluna para cada nome |
|  | Largo → longo | várias colunas viram linhas |

## Como os valores ausentes são tratados

- Em contas **entre colunas**, se faltar um valor na linha, o resultado daquela linha fica vazio.
- Em **resumos** (grupo, intervalo, faixa), os ausentes ficam de fora e o programa avisa quantos.
- Em **acumular** e **integrar**, a conta para na primeira lacuna.
- **Derivar** e **integrar** exigem um tempo estritamente crescente.
- No resumo por intervalo, cada linha é identificada pelo **início** do intervalo.

## Dados de vários arquivos

Em somar, subtrair, multiplicar, dividir, menor, maior, média e faixa, você pode marcar colunas de **arquivos diferentes**. O programa pergunta **qual coluna casa as linhas** em cada um (por exemplo, `hora`). Ele nunca casa pela posição. Fora da faixa, essa coluna não pode se repetir dentro de um arquivo: filtre ou resuma antes.

## Editar e remover

Em **Cálculos do projeto**, **Enter** edita e **Delete** remove.

Um cálculo que está **em uso** nunca muda, para uma figura pronta não se alterar sem você ver. Escolha **Salvar como cópia** e, se quiser, troque a **Fonte** da curva para a cópia. Para remover um cálculo, retire antes o que o usa.

# 13. Guardar e reaproveitar o trabalho

## Projeto

**Ctrl+S** salva e **Ctrl+Shift+O** abre um projeto. O arquivo `.splot.json` guarda as escolhas e **o caminho** dos CSVs, não os dados. Ao mover ou enviar um projeto, leve os CSVs junto. Não há salvamento automático.

## Desfazer

**Ctrl+Z** desfaz e **Ctrl+Y** refaz. Dentro de um campo de texto, Ctrl+Z desfaz só o texto; use **Editar → Desfazer** para o restante.

## Templates

Quando quiser a mesma figura para outros dados:

1. **Arquivo → Salvar como template…**
2. Abra o CSV novo.
3. **Arquivo → Aplicar template…** e diga qual coluna corresponde a qual.

Templates não levam tabelas criadas por junção ou reorganização.

## Script Python

**Arquivo → Exportar script Python…** gera um arquivo que refaz a figura. Para rodá-lo é preciso ter o código-fonte do programa instalado; o AppImage e o `.exe` não servem para isso.

# 14. Exportar a figura

**Ctrl+E**, escolha o formato e o nome.

| Formato | Melhor para | Observação |
| PDF | artigos e LaTeX | vetorial: não perde qualidade ao ampliar |
| SVG | editar em programas de desenho, páginas web | vetorial |
| PNG | Word, apresentações | use 300 DPI para impressão |
| TIFF | revistas que o exigem | imagem em pontos |
| EPS | fluxos antigos | sem transparência: o que é translúcido sai opaco |

Se houver problemas na figura, o programa mostra e pergunta antes de exportar. O destaque amarelo e a navegação não saem na imagem.

## Lista de conferência antes de enviar

- Cada eixo tem rótulo **com unidade**.
- Cada curva está no eixo certo (esquerdo ou direito).
- A legenda tem nomes que o leitor entende.
- O tamanho em centímetros é o do documento final.
- A aba **Avisos** foi lida.
- A figura exportada foi aberta e conferida.

# 15. Receitas rápidas

| Quero | Como fazer |
| Linha de limite | Tipo: Referência horizontal; preencha o Valor |
| Sombrear um horário | Tipo: Faixa vertical; início e fim |
| Envelope de tensão | Calcular → Resumir linhas → Faixa menor–maior |
| Área entre duas curvas | Tipo: Área; escolha a Segunda curva |
| Hachurar o que passa do limite | Área com Linha de base = limite e Preencher = onde Y > base |
| Energia a partir da potência | Anotação com a estatística integral, ou Calcular → Integrar |
| Uma curva por barra | Separar por |
| Um painel por barra | Gráfico → Painel → Replicar por valores de uma coluna |
| Ampliar um trecho | lupa e depois Criar caixa de zoom |
| Preto e branco | aba Figura, Paleta: Monocromática |
| Comparar dois arquivos | Calcular → Subtrair, casando pela coluna de tempo |

# 16. Se algo der errado

| Problema | O que fazer |
| Tudo numa coluna só ao importar | troque o Delimitador |
| Números viraram texto | troque Decimal ou Milhar; o aviso cita o valor |
| Acentos estranhos | Codificação: Windows-1252 |
| A camada não aparece | veja a aba Avisos e se a caixa da camada está marcada |
| Uma curva parece fora de escala | confira o campo Eixo Y: esquerdo ou direito |
| Um valor mudou sozinho | roda do mouse sobre o campo; use Ctrl+Z |
| "Não foi possível carregar" ao abrir o projeto | o CSV mudou de lugar: Dados → Localizar arquivo da fonte |
| "O layout não coube" | aumente a figura ou reduza legenda e textos |
| Não consigo editar um cálculo | ele está em uso: salve como cópia |
| Sumiu um painel da janela | F8, F4, F9 ou Visualizar → Restaurar layout padrão |
| O programa fica lento | filtre os dados ou resuma por intervalo |

# 17. Atalhos de teclado

| Atalho | Ação |
| Ctrl+N | novo projeto |
| Ctrl+O | abrir CSV |
| Ctrl+Shift+O | abrir projeto |
| Ctrl+S / Ctrl+Shift+S | salvar / salvar como |
| Ctrl+E | exportar figura |
| Ctrl+Z / Ctrl+Y | desfazer / refazer |
| Ctrl+T | calcular |
| Ctrl+1, 2, 3, 4 | propriedades de camada, painel, figura, legenda |
| F5, F6, F7 | gráfico, dados, lado a lado |
| F8, F4, F9 | painéis Dados, Camadas, Propriedades |
| Ctrl+Shift+F | modo de foco |
| Ctrl+D / Delete | duplicar / remover camada |
| Ctrl+↑ / Ctrl+↓ | mover camada ou painel |
| Ctrl+Shift+C / Ctrl+Shift+V | copiar / colar estilo |

A lista também está em **Ajuda → Atalhos de teclado**.

# 18. Limites desta versão

- Os painéis formam uma grade regular; um painel não ocupa duas posições.
- Cada projeto tem uma figura.
- A legenda única não pode ser arrastada.
- Camadas do eixo direito ficam sempre por cima das do esquerdo.
- Não há exportação das tabelas calculadas em CSV.
- Editar um filtro de um cálculo com várias condições mostra só a primeira.
- O programa foi pouco usado no Windows até agora.

## Pedir figuras a um assistente de IA

Para quem usa o código-fonte, um agente (como o Claude Code) pode criar e editar projetos e exportar figuras. Veja o arquivo `docs/MCP.md`. **O que o agente lê é enviado ao fornecedor do modelo**: não use com dados que não possam sair do computador.
