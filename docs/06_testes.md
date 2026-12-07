# 06 — Testes e critérios de aceitação

## Estratégia
Testar modelo e dados isoladamente, renderer com Agg, integração projeto→figura→export, GUI com pytest-qt e teste manual. Fixtures sintéticas determinísticas, sem extrair dados das imagens. Comparar propriedades de artistas (dados, bases, unidades, eixos, estilos), não apenas pixels. Regressão visual com tolerância e ambiente/fontes fixados; diferenças de SO/backend documentadas. Não impor reprodução pixel a pixel das imagens fornecidas.

| ID | Cenário | Aceite verificável |
|---|---|---|
| D01 | CSV `;` e decimal `,`, BOM | valores numéricos corretos; original com hash inalterado |
| D02 | cabeçalhos repetidos, nulos, linhas inválidas | IDs únicos, avisos, cancelamento sem perda |
| D03 | chaves temporais distintas | nenhuma junção implícita; relatório de alinhamento |
| D04 | potência média 100 kW por 0,5 h | integral 50 kWh, último intervalo explícito |
| D05 | derivada com Δt zero e lacunas | diagnóstico, sem infinito silencioso |
| D06 | fontes com unidades conflitantes | alerta/conversão explícita; pilha inválida bloqueada |
| G01 | R01 seis linhas + referências | 6 séries e 3 referências, valores e estilos corretos |
| G02 | R02 envelope | polígonos entre limites, não até zero, hachura preservada |
| G03 | R03 eixo duplo | duas escalas e legendas combinadas |
| G04 | R04 barras + curvas + subplot | bases corretas, ordem de desenho e X compartilhado |
| G05 | R05 quatro painéis | eixos/legendas independentes e ticks compartilhados |
| G06 | R06 grade 2x3 | seis painéis com remapeamento correto e legenda global |
| G07 | R07 tanque | bases flutuantes e hachuras corretas, colorbar por hora e textos legíveis |
| G08 | R08 potência assinada | barras positivas/negativas preservadas |
| G09 | R09 rampa | referências ±0,005 e quatro painéis |
| G10 | pilha com [3,-2] e [4,-5] | totais +7/-7 nos X correspondentes, acumulação independente |
| G11 | log com valores não positivos | alerta e resolução explícita |
| G12 | lacunas | linha/área interrompidas; ausência não vira zero |
| P01 | salvar, fechar e reabrir | igualdade semântica do modelo e dos dados referenciados |
| P02 | CSV movido/coluna ausente | remapeamento explícito, nenhum fallback posicional |
| P03 | schema novo/inválido | erro compreensível, não sobrescreve projeto |
| P04 | template em outro CSV | estilo/layout mantidos, novas fontes mapeadas |
| E01 | PNG, SVG, PDF | arquivos válidos, tamanho/dpi e elementos esperados, sem cortes |
| E02 | script exportado | execução em ambiente documentado e figura semanticamente equivalente |
| U01 | editar cor/título | preview atualiza sem reler CSV |
| U02 | undo/redo, cancelar importação | estado restaurado sem mutar dados originais |
| U03 | fechar projeto modificado | salvar/descartar/cancelar funcionam |
| U04 | uso só por teclado | seleção, edição, exportação e menus acessíveis |
| U05 | arquivo grande | UI responsiva e cancelamento, métricas registradas |
| S01 | JSON com expressão maliciosa | rejeitado sem execução |
| S02 | export em caminho existente | confirmação ou novo nome, sem sobrescrita silenciosa |

## Testes específicos de exportação
PNG: verificar dimensões em pixels com tolerância de arredondamento e DPI. SVG/PDF: verificar abertura válida e elementos vetoriais onde aplicável; não rasterizar figura inteira por padrão. Opções de fonte editável ou convertida em caminho documentadas; transparência e hachura testadas. Exportar com layout ajustado sem alterar arbitrariamente tamanho físico; caixa apertada opcional e aviso de mudança de dimensões. Legendas, colorbar e textos não cortados. Comparar script exportado via inspeção de artistas e imagem quando possível.

## Checklist manual de usabilidade
Importar um CSV sem manual; criar duas linhas; adicionar referência 1,05; trocar uma série para barra; criar área hachurada; adicionar eixo direito; duplicar painel; ajustar layout 2x3; exportar e reabrir template com novo CSV. Avaliar erros e número de ações. Testar em janela 1280×720, zoom de interface/HiDPI, tema claro/escuro do sistema sem alterar fundo exportado automaticamente. Se não houver display disponível, declarar teste manual pendente.
