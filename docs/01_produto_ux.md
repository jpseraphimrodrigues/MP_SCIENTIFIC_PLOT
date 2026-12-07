# 01 — Produto, requisitos e experiência do usuário

## 1. Problema e objetivo
Excel e LabPlot apresentam curva de aprendizado excessiva para o fluxo pretendido. O usuário tem resultados em CSV e quer montar figuras por seleção visual de dados, tipos, eixos e estilos. Não é uma planilha generalista, IDE de Python, simulador elétrico ou pacote estatístico completo.

## 2. Jornada principal (P0)
1. Abrir CSV por menu, botão ou arrastar arquivo para janela.
2. Ver prévia da tabela, nomes, tipos e unidades quando fornecidas.
3. Selecionar eixo X e uma ou várias colunas Y.
4. Clicar em adicionar camada; escolher linha, barra, área etc.
5. Visualizar imediatamente; ajustar estilos, limites e referências.
6. Salvar projeto e exportar a figura sem capturas de tela.

Meta de usabilidade proposta: um gráfico de duas séries em até cinco ações principais após importar (excluindo escolhas de estilo). Nunca exigir digitação de nome exato de coluna ou expressão Python.

## 3. Layout da janela

```text
┌ Arquivo  Editar  Dados  Figura  Exibir  Ajuda ──────────────────────┐
│ Abrir | Salvar | Desfazer | Refazer | Exportar | Layout | Template  │
├ Dados / Colunas ───────┬ Canvas / Figura ──────┬ Propriedades ─────┤
│ CSV A                  │                       │ Camada selecionada │
│  hora                  │   prévia da figura    │ Tipo / X / Y        │
│  V_PV1                 │   painel ativo        │ Cor / traço / eixo  │
│  V_PV2                 │                       │ Preenchimento       │
│ CSV B                  │                       │ Avançado ▸          │
├ Prévia tabular ────────┴───────────────────────┴────────────────────┤
│ Painéis / Camadas: [1] linha PV1 | linha PV2 | limite | envelope    │
└ Status: linhas, alertas de dados, alterações não salvas ────────────┘
```

Painéis redimensionáveis e recolhíveis. Canvas central deve ocupar maior área. Propriedades contextuais: selecionar camada mostra estilo; selecionar painel mostra eixos; selecionar figura mostra tamanho/layout. Não mostrar todos os controles simultaneamente. Prévia tabular paginada ou virtualizada, não preencher milhares de widgets individuais.

## 4. Interações
- P0: seleção múltipla de colunas, combos de X/Y pesquisáveis, adicionar/duplicar/remover camada, ocultar por checkbox, ordem por setas; edição com preview; menu de contexto; zoom/pan e restaurar vista.
- P1: arrastar colunas para áreas explicitamente marcadas X/Y1/Y2; seleção de curva no canvas quando inequívoca; reordenar camadas e painéis por drag/drop; arrastar legenda e anotações; undo/redo de todas as alterações declarativas. Arrastar não é único caminho: sempre oferecer alternativa por menu.
- P0: confirmar descarte de projeto modificado, não confirmar cada ajuste trivial; Ctrl+O/S/Z/Y conforme plataforma, exportação acessível pelo menu.
- P1: tabs de figuras, copiar estilo, duplicar painel, criar grade 1x1/2x1/4x1/2x2/2x3, compartilhar eixo X e Y independentemente; tamanhos de painéis diferentes; legenda global; título global e títulos locais.
- P0: mensagens de validação locais, explicar por que camada não pode ser criada; nenhuma exceção técnica como única mensagem ao usuário.

## 5. Inspetor de camada
Campos básicos: nome na legenda, tipo, fonte, coluna X, coluna(s) Y, eixo primário/secundário, cor e visibilidade. Avançados conforme tipo: espessura, marcador, tamanho, traço, opacidade, preenchimento, hachura, contorno, ordem visual, largura e alinhamento de barra, baseline, grupo de empilhamento, condição de preenchimento.

O estilo é por camada, não somente por gráfico. Um painel pode conter linhas, barras, preenchimentos, referências e texto simultaneamente. Visibilidade da camada e participação na legenda são independentes. Ordem de desenho não deve mudar ordem matemática de empilhamento.

## 6. Inspetor de painel e figura
Eixos: rótulos, unidade declarada, escala linear/log (validar domínio), limites automáticos/manuais, inversão, ticks, formatação decimal/temporal, rotação, grade maior/menor. Eixo direito independente; eixo X compartilhável. Linhas e faixas de referência com rótulo e inclusão opcional na legenda.

Figura: tamanho em cm/pol, DPI de rasterização, margem/espaçamento, fundo, fontes, paleta, título, legenda global, layout; zoom da prévia não altera tamanho físico exportado. Permitir preset claro, monocromático e paleta distinguível; não depender só de cor.

## 7. Templates e exportação
Salvar figura editável (projeto JSON) e template reutilizável sem copiar dados por padrão. Ao substituir CSV, apresentar mapeamento de colunas faltantes e unidades divergentes; nunca selecionar coluna por posição automaticamente. Permitir exportar PNG, SVG e PDF (P0); TIFF/EPS (P1, com avisos de limitações, p.ex. transparência em EPS). Exportar código Python reproduzível P1; exportar conjunto de dados derivados opcional e explicitamente. Presets de dimensões de publicação configuráveis (ex.: 85/180 mm como valores iniciais ilustrativos, não garantia normativa IEEE/ABNT).

## 8. Fora do escopo
Não criar editor de células estilo Excel, macros, IDE, CAD, modelagem elétrica, rede social, serviço web, IA geradora de gráficos, integração obrigatória com cloud ou banco relacional. Não exigir assinatura ou conta. Não incluir dezenas de tipos gráficos raros sem caso de uso. Histograma, boxplot e heatmap são P2; não bloquear o editor de séries temporais por eles.
