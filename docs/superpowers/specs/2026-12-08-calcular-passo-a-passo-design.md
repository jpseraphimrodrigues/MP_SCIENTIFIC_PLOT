# Calcular: transformações passo a passo

Estado: **aprovado pelo autor** (2026-12-08).

## Por quê
A transformação é difícil de achar (só menu Dados ou Ctrl+T) e de preencher: um diálogo com 18 operações numa lista só e campos de nomes genéricos, sem mostrar o que está sendo feito. Para o envelope de tensão foram precisas três transformações (máximo por hora, mínimo por hora, alinhar as duas) e depois a área à mão.

## Objetivos
- Quem nunca usou consegue calcular lendo perguntas em português e conferindo o antes e o depois.
- A entrada é visível na tela principal.
- Um cálculo já feito pode ser editado.
- O envelope sai de uma vez, já desenhado.

- Um cálculo pode usar colunas de vários CSV abertos.

**Não faz parte:** fórmulas digitadas, operações novas além da faixa, outras mudanças no motor de cálculo.

**Seria um fracasso se:** alguma operação de hoje sumisse, um gráfico mudasse por causa da edição de um cálculo, ou o CSV original fosse alterado.

## Caminhos considerados
| Caminho | A favor | Contra |
|---|---|---|
| A. Frase guiada, uma tela | tudo à vista, poucos cliques | junções não cabem numa frase |
| **B. Passo a passo (escolhido)** | uma decisão por vez | mais cliques |
| C. Lista de objetivos e formulário | todas as operações visíveis | continua densa |

## Onde fica
No painel Dados: botão **+ Calcular…** e a lista **Cálculos do projeto**, cada item com uma frase ("menor e maior de v_min, v_max por hora"), **editar** e **remover**. Ctrl+T e o menu Dados abrem a mesma tela. A tela antiga sai.

## O que um cálculo gera
**Todo cálculo criado nesta tela gera uma fonte de dados nova**, com o nome dado pelo usuário. Os cálculos de projetos antigos (que criam coluna na própria fonte) continuam funcionando e podem ser editados sem mudar de tipo. O CSV nunca é escrito.

Com um arquivo só, a fonte nova leva todas as colunas dele mais o resultado, para continuar filtrando e separando.

## Vários CSV
No passo 2, as colunas podem vir de qualquer fonte aberta. Quando vêm de fontes diferentes (somar, subtrair, multiplicar, dividir e as contas por linha), a tela exige **a coluna que casa as linhas** em cada fonte; nunca se casa por posição. A fonte nova leva a chave, as colunas usadas e o resultado. Chaves sem par ficam com resultado vazio e viram aviso; chave repetida numa fonte é recusada, com a orientação de filtrar ou resumir antes.

A **faixa** aceita várias fontes sem chave única: junta todos os valores de cada chave, venham de onde vierem.

## Os três passos
Voltar e Avançar não apagam o que foi preenchido. Avançar só habilita quando o passo está completo, e diz o que falta.

**1. O que fazer:** um dos quatro cartões e, dentro dele, a operação, cada uma com uma frase.

| Cartão | Operações |
|---|---|
| Resumir linhas | **faixa menor–maior (nova)**, média/soma/… por grupo, por intervalo de tempo, filtrar |
| Combinar colunas | somar, subtrair, multiplicar, dividir, menor, maior e média por linha |
| Transformar uma coluna | escala, normalizar, acumulado, derivada, integral |
| Juntar ou reorganizar | alinhar duas fontes, longo → largo, largo → longo |

**2. Com quais dados:** a fonte e só as perguntas da operação, em forma de frase ("De [gerada] subtrair [injetada]"). Em subtrair e dividir o usuário escolhe a ordem.

**3. Conferir:** tabela **antes → depois** com as colunas envolvidas e o número de linhas; uma frase do que acontece; os avisos do cálculo (valores ausentes, chaves sem par etc.); nome já sugerido e unidade. Botão **Criar**; na faixa, também **Criar e desenhar a faixa**, que adiciona a área ao painel selecionado.

## Faixa menor–maior
Para cada valor da coluna escolhida (ex.: hora), o menor e o maior entre **todas as linhas e todas as colunas** marcadas. Gera uma tabela com a chave, `menor` e `maior`. Com várias fontes, cada uma informa sua coluna-chave. Serve para dados em linhas (uma por barra) e em colunas (PV1…PV6).

Valores ausentes ficam fora, com aviso; um grupo sem nenhum valor fica vazio, nunca zero. Colunas com unidades diferentes são recusadas. A ordem das chaves é a de aparição no arquivo.

## Editar
O **editar** abre direto no passo 3, preenchido.

- **Cálculo sem uso:** salvar altera o próprio cálculo.
- **Cálculo em uso** por curvas ou por outros cálculos: **nunca é alterado**. A tela abre com a ressalva e a lista de quem o usa, e as únicas saídas são:
  - **Salvar como cópia:** cria outro cálculo, com outro nome; o original e o que o usa ficam como estão.
  - **Cancelar:** nada muda.

Depois de copiar, as curvas continuam no original. Para usar a cópia, o usuário troca a fonte ou a coluna da curva, ou remove a curva e adiciona outra; na faixa, **Criar e desenhar a faixa** também vale para a cópia.

Remover continua como hoje: bloqueado enquanto houver uso, com a lista. Editar entra no desfazer.

## Restrições
- Nada de expressões digitadas, `eval` ou escrita no CSV.
- Um só motor de cálculo para a prévia, o gráfico, a exportação, o script, a CLI e o MCP.
- A operação nova sobe o formato do projeto para **6**: projetos antigos abrem igual; os salvos pela nova versão não abrem em versões anteriores.
- Segue o tema e o teclado da interface V2 e cabe em 1280×720.

## Como saber que está pronto
- Cada uma das 19 operações é criada pelos três passos em teste e dá o mesmo resultado de hoje (a faixa, o mesmo que as três transformações do envelope).
- Editar um cálculo sem uso altera o próprio; em uso, só há cópia ou cancelar, e o gráfico e o original ficam idênticos.
- Os exemplos R01–R09 exportam figuras idênticas.
- Manual atualizado; CI verde no Ubuntu e no Windows.

## A cargo de quem construir
Textos das frases, nomes sugeridos, organização dos arquivos e componentes Qt. Sem dependências novas.
