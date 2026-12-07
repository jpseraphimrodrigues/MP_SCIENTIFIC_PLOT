# 03 — Dados, transformações e persistência

## Importação (P0)
CSV local com delimitadores vírgula, ponto e vírgula, tabulação; detectar proposta e exibir prévia para confirmar. Suportar UTF-8, UTF-8 BOM e seleção explícita de codificação alternativa (Latin-1/Windows-1252); decimal ponto ou vírgula, separador de milhar configurável. Permitir cabeçalho em linha selecionada, linhas a ignorar, valores ausentes configuráveis. Não aceitar detecção ambígua sem aviso. Preservar cabeçalhos originais e identificadores únicos internos para nomes duplicados; unidades opcionais atribuídas pelo usuário. Importar datas somente com formato inferido sem ambiguidade ou informado; não presumir timezone. Avisar sobre linhas malformadas e permitir cancelar ou importar com relatório explícito das linhas rejeitadas. Nunca pular linhas silenciosamente.

P0: uma ou várias fontes independentes, preview, perfil de tipos e contagem de nulos; P1: XLSX e TXT tabular opcionais, CSV em formato longo/largo, filtro por coluna de agente/cenário/data, pivot/unpivot explícitos. Arquivos grandes: leitura fora da thread GUI, progresso e cancelamento; aviso de memória, amostragem somente no preview e identificada. Preservar dados integrais para exportação por padrão.

## Modelo de referência
Cada fonte tem ID estável, caminho, opções de importação, metadados e hash SHA-256 opcional/calculado ao salvar. Cada coluna tem ID estável, nome original, tipo e unidade declarada. Uma série aponta para fonte/coluna ou transformação identificada. Não usar posição da coluna como identificador persistente.

## Alinhamento e integridade
- Série independente usa seu próprio X/Y; não exige junção só para sobrepor linhas.
- Operações entre colunas de mesma fonte usam mesmas linhas; fontes distintas precisam de chave X explícita e política de join (inner/left/outer), com relatório de perdas. Duplicatas de chave em join devem bloquear até seleção de política. Não usar pareamento por índice silencioso.
- Ordenação temporal opcional e registrada; detectar X fora de ordem, duplicatas, NaN e infinito. Não interpolar, preencher zero, remover outliers ou extrapolar automaticamente.
- Empilhamento/envelope exigem X compatível; caso não seja, oferecer alinhamento explícito. Ausência em componentes de uma pilha deve gerar lacuna/aviso, não zero implícito.
- Unidades: alertar para incompatibilidade conhecida e permitir conversão declarada; unidade desconhecida nunca é garantia de compatibilidade. Não inferir fator 100 para SOC ou 1000 para potência pelo nome.

## Transformações (P1; filtros simples P0)
Interface de operações estruturadas, sem Python arbitrário: soma, diferença, produto, razão (divisão por zero gera nulo/aviso), escala/offset, normalização por máximo ou nominal declarado, mínimo/máximo/média por linha, acumulado, filtro, agrupamento, derivada, integral, resampling explícito. Mostrar expressão, entradas, unidade resultante, tratamento de nulos e preview; preservar grafo de dependências e detectar ciclos.

Derivada temporal: (y[k]-y[k-1])/(t[k]-t[k-1]), unidade por tempo escolhido, primeira amostra ausente, rejeitar Δt ≤ 0 até resolver. Integral: métodos retangular à esquerda, à direita ou trapezoidal; escolher de acordo com significado da amostra; unidades de tempo explícitas. Exemplo: 100 kW durante 0,5 h equivale a 50 kWh; 24 amostras pontuais não definem automaticamente 24 intervalos completos. Para intervalos de potência média, permitir duração informada (inclusive último intervalo). Não atravessar lacunas sem política explícita. Estatísticas de caixa: mínimo, máximo, média, soma, integral, desvio padrão (ddof configurável), RMSE com referência alinhada; registrar intervalo de cálculo. Não chamar soma de kW de energia.

## Persistência
Formato JSON UTF-8 versionado, extensão sugerida `.splot.json`; template `.splot-template.json`. Salvar de forma atômica (arquivo temporário no mesmo diretório e replace); paths relativos ao projeto quando possível; arquivo ausente abre com estado de remapeamento, não falha integral. Template usa aliases semânticos editáveis e não incorpora dados privados por padrão. Projeto pode referenciar fontes locais; cópia portátil de dados deve ser opção explícita P1. Não armazenar tokens, dados completos em logs ou executar código de projeto. Versão desconhecida mais nova: recusar edição destrutiva, explicar incompatibilidade. Migrações testadas, preservar backup. Autosave opcional local com recuperação e política de limpeza; não sobrescrever original automaticamente.

### Exemplo ilustrativo de modelo (não schema final)
```json
{
  "schema_version": 1,
  "sources": [{"id": "s1", "path": "dados.csv", "import": {"sep": ";", "decimal": ",", "encoding": "utf-8"}}],
  "transforms": [],
  "figure": {
    "width_in": 7.1, "height_in": 4.0, "dpi": 300,
    "layout": {"rows": 1, "cols": 1},
    "panels": [{"id": "p1", "row": 0, "col": 0,
      "x_axis": {"label": "Hora (h)"},
      "y_axis": {"label": "Tensão (pu)", "min": 0.9, "max": 1.06},
      "layers": [
        {"id": "a", "kind": "fill_between", "source": "s1", "x": "hora", "y": "vmin", "y2": "vmax", "axis": "left", "style": {"hatch": "//", "alpha": 0.25, "zorder": 1}},
        {"id": "b", "kind": "line", "source": "s1", "x": "hora", "y": "vmax", "axis": "left", "style": {"linewidth": 1.5, "zorder": 3}},
        {"id": "c", "kind": "hline", "value": 1.05, "axis": "left", "label": "Limite", "style": {"linestyle": "--"}}
      ]}]
  }
}
```
Implementar modelos discriminados por `kind` e validação de campos; campos de estilo não suportados devem gerar erro explícito, não ser ignorados. IDs de colunas no exemplo simplificados para leitura; implementação deve tratar duplicatas conforme acima.
