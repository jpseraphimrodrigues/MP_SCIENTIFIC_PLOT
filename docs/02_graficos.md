# 02 — Motor gráfico e catálogo de referências

## Princípio fundamental: composição
Uma figura contém painéis. Um painel contém eixos e camadas. Cada camada tem tipo, dados e estilo próprios. Não criar uma classe de tela rígida para cada imagem. Usar primitivas combináveis; presets específicos apenas configuram essas primitivas.

| Primitiva | Dados necessários | Matplotlib | Prioridade |
|---|---|---|---|
| Linha / marcadores / degraus | X,Y | plot/step | P0 |
| Dispersão | X,Y | scatter | P0 |
| Área até baseline | X,Y,base | fill_between | P0 |
| Área entre curvas / envelope | X,Y1,Y2 | fill_between | P0 |
| Barra simples/agrupada | X,Y,grupo | bar | P0 |
| Barra empilhada | X,Y múltiplos | bar(bottom=...) | P0 |
| Hachura de áreas/barras | estilo + geometria | hatch | P0 |
| Linha horizontal/vertical | valor, eixo | axhline/axvline | P0 |
| Faixa horizontal/vertical | dois limites | axhspan/axvspan | P0 |
| Eixo Y secundário | eixo associado | twinx | P0 |
| Texto/anotação/seta | posição, conteúdo | text/annotate | P1 |
| Barra flutuante/segmentada | X,base,altura | bar | P1 |
| Retângulo/contorno | posição, dimensões | patches.Rectangle | P1 |
| Escala cromática | valores + normalização | ScalarMappable/colorbar | P1 |
| Subplots/layout variável | painéis | GridSpec | P1 |

## Regras de desenho
- Hachuras: `/`, `\\`, `|`, `-`, `+`, `x`, `o`, `.`, `*`, densidade por repetição; permitir sem preenchimento sólido, cor de borda, opacidade. Testar saída vetorial e raster; não confundir hachura com gradiente.
- Área entre curvas: escolher ambas fontes, baseline constante ou coluna, condição opcional (Y1 > Y2, intervalo X); não cruzar lacunas; interpolação de cruzamento opcional e explícita.
- Barras empilhadas: acumular valores positivos e negativos separadamente por grupo/eixo; suportar barras flutuantes com base manual ou coluna; não empilhar unidades incompatíveis sem conversão explícita. Grupos lado a lado devem ter offsets determinísticos.
- Sobreposição: barras, áreas e curvas coexistem com ordem visual (zorder) ajustável; por padrão áreas ao fundo, barras no meio, linhas e textos à frente. Permitir inverter quando desejado.
- Eixos duplos: uma camada pertence a exatamente um eixo Y; legenda pode combinar handles dos dois eixos sem duplicatas indevidas; rótulos e unidades independentes.
- Séries com lacunas: linha interrompida; preenchimento não deve ligar pontos inexistentes. Alinhamento de X explícito conforme documento de dados.
- Legenda: posição interna/externa, colunas, tamanho, borda e opacidade; não cortar legenda no export; opção de remover itens individuais; símbolos representativos das camadas.
- Anotações: coordenadas em dados ou fração do painel/figura; texto manual ou estatística vinculada; arredondamento configurável sem modificar valores.

## Casos de referência obrigatórios

### R01 — Tensões de múltiplos barramentos
![R01](referencias/01_tensao_barramentos_pv.webp)
Seis linhas com marcador; X hora; Y tensão; três referências horizontais com estilos distintos. Controle de sobreposição, legenda multicoluna e limites. Usar valores 1,05/0,93/0,90 como referências configuráveis, não como regras universais de qualidade de energia.

### R02 — Envelope de tensão
![R02](referencias/02_envelope_tensao_rede.webp)
Duas curvas Vmax/Vmin, área preenchida entre elas e referências horizontais. Área deve aceitar hachura, cor e transparência; não preencher até zero. Caso adicional: derivar máximo/mínimo por linha a partir de várias colunas explicitamente selecionadas.

### R03 — Irradiância e geração normalizada
![R03](referencias/03_irradiancia.webp)
Curva com área até zero no eixo esquerdo e curva tracejada no direito, unidades diferentes. A normalização pelo máximo diário é uma transformação explícita, não consequência de escolher o eixo secundário.

### R04 — Balanço agregado PV–BESS
![R04](referencias/06_balanco_pv_bess.webp)
Dois painéis verticais com alturas diferentes e X compartilhado; primeiro com barras empilhadas de FV injetada, descarga BESS, carga BESS e corte, curvas FV disponível e injeção líquida; segundo com energia armazenada e referências. Caixa de resumo com estatísticas energéticas. A pilha pode representar fluxos distintos: não impor que sua soma seja a curva FV disponível durante descarga. O template deve permitir configuração da ordem e das bases. Energia em kWh exige integração temporal coerente, não soma genérica de kW.

### R05 — Controle proporcional / tensão / fatores / iterações
![R05](referencias/07_consenso_proporcional.webp)
Quatro painéis verticais com X compartilhado: tensão comparativa, fator rho por agente, fator sigma por agente, barras de iterações. Legendas locais, ticks X só no último painel quando solicitado, rótulos Y próprios. Curvas iguais podem se sobrepor; não deslocar valores para torná-las visíveis sem indicação.

### R06 — Balanço individual de seis unidades
![R06](referencias/08_balanco_por_unidade.webp)
Grade 2x3; seis painéis com composição repetida de barras e curvas; escalas comuns opcionais; títulos por unidade; resumo local; legenda global. Duplicação de painel e remapeamento de séries. P1: criação em lote por grupos de colunas ou valores de uma coluna de unidade.

### R07 — Tanques BESS
![R07](referencias/09_tanques_bess.webp)
Seis barras categóricas segmentadas/flutuantes com contorno de 0–100%, reserva hachurada, faixa superior hachurada, energia utilizável, energia descarregada, segmentos coloridos por hora, linha indicadora do nível e colorbar. Labels por categoria com resumo. Não é um simples gráfico empilhado: requer bases independentes, retângulos, segmentos com metadados e escala cromática. Evitar textos sobrepostos visíveis na referência. A procedência temporal da energia remanescente depende de uma convenção de contabilização (FIFO/LIFO/outra) ou dados explícitos; não deduzir a partir do SOC final. Não embutir balanço físico arbitrário. P1: primitives e template com dados de segmentos fornecidos.

### R08 — Potências PV/PCC/BESS por unidade
![R08](referencias/13_unidades_pqs.webp)
Grade 2x3 com área PV, linha PCC e barras BESS positivas/negativas em torno de zero; linha zero, eixos comuns opcionais. Não inverter sinal automaticamente: convenção de carga positiva/descarga negativa deve ser configurável ou vir dos dados.

### R09 — Consenso de rampa
![R09](referencias/14_consenso_rampa.webp)
Quatro painéis: estado u, inclinação com linhas ±0,005 pu/h e curva comparativa, potências com limite variável, barras de iterações. Permitir referências negativas e linhas auxiliares com estilo independente. Limites e horizonte são parâmetros de exemplo, não parâmetros fixos do software.

## Exemplos adicionais de configuração
- Comparar T_ref 4/6/8 h: três CSVs, uma linha de potência por fonte, mesmo eixo e alinhamento temporal validado.
- Faixa de SOC: linha por BESS, axhspan de 20 a 80 ou 90 conforme dados, limites manuais 0–100.
- Hachurar somente violações: camada de área entre V e 1,05 condicionada a V > 1,05; não alterar curva original.
