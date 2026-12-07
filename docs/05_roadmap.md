# 05 — Roadmap de implementação

## Etapa 0 — Fundação
Criar estrutura, pyproject/lockfile, entry point, Gitignore, CI básica, janela Qt com canvas Matplotlib e fixture sintética. Modelos declarativos e validação mínima. Aceite: execução via uv e teste headless do renderer. Não começar por tema visual elaborado.

## Etapa 1 — Importação e gráfico básico
Importador configurável, preview, registro de fontes, seleção X/Y, linhas/marcadores/barras/área, limites/legenda/grade, edição de estilo. Aceite: importar CSV decimal vírgula e reproduzir R01 (com referências na etapa seguinte); dados intactos. Salvar/exportar PNG/SVG/PDF básicos.

## Etapa 2 — Composição e MVP P0
Modelo de camadas independentes, ordem, visibilidade, hachura, barras empilhadas positivas/negativas, área entre curvas, referências, eixo direito, persistência e templates básicos. Undo/redo das alterações principais, filtros e múltiplas fontes. Aceite: R01–R03 integralmente e painel principal de R04/R08; exportar e reabrir projeto. Esta etapa não conclui o escopo completo.

## Etapa 3 — Layouts e figuras de publicação P1
Subplots, GridSpec, compartilhamento X/Y, proporções, legendas globais, anotações e estatísticas, copiar painel e remapear fontes. Drag/drop e seleção contextual, presets de publicação, exportação TIFF/EPS com limitações documentadas. Aceite: R04–R06, R08–R09 completos usando dados sintéticos; nenhuma sobreposição/corte de texto nos exemplos de publicação.

## Etapa 4 — Transformações e gráficos especiais P1
Grafo de transformações, alinhamento, derivadas, integrais, pivot, segmentos flutuantes, retângulos, hachuras e colorbar. Implementar R07 com fixture explícita de segmentos e convenção declarada. Exportação de script Python independente da UI, reproduzindo figura e transformações; dependências e dados necessários documentados; script gerado não deve depender de paths secretos nem executar automaticamente. Aceite: os nove casos, round-trip e comparação de exportação com script.

## Etapa 5 — Robustez e entrega
Benchmarks, acessibilidade por teclado, testes nos dois SOs, tratamento de arquivos ausentes, migrações, documentação de uso, revisão de licenças, regressões. P2: lote automatizado, histograma/boxplot/heatmap, empacotamento. Processamento em lote deve usar template validado, prévia de mapeamento e nomes sem sobrescrever arquivos existentes sem autorização.

## Gestão de escopo
Não desenvolver todas as etapas em uma única alteração. Cada etapa tem checkpoint executável e testes. Priorizar capacidades gráficas sobre animações, temas e recursos periféricos. Se uma tarefa falhar, registrar exatamente o que falhou e resolver antes de declarar etapa concluída. `docs/STATUS.md` deve conter tabela de requisito, estado (pendente/em execução/validado/bloqueado), evidência e próxima ação. Não usar porcentagem de progresso arbitrária.
