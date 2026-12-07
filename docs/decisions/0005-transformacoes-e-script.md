# 0005 — Transformações, segmentos e exportação de script

## Transformações
- Declaradas em `transforms` no projeto (schema 4). Nenhuma expressão digitada, nenhum `eval`.
- Operações de coluna acrescentam uma coluna à tabela **em memória**; as demais (filtro, grupo, reamostragem, junção, pivot, unpivot) criam uma tabela nova, usada como fonte por qualquer camada. O CSV nunca é escrito.
- A ordem da lista não importa: cada uma roda quando suas entradas existem. Ciclo ou entrada ausente gera aviso e o resultado não é criado.
- Na dúvida, recusa: Δt ≤ 0, chave de junção repetida ou ausente, tipos de chave diferentes, célula repetida no pivot e unidades diferentes numa soma. Para juntar chaves repetidas, agrupar antes (a agregação fica explícita).
- Ausência não vira zero: grupo ou intervalo vazio fica sem valor; acumulado e integral param na primeira lacuna.
- Templates levam as transformações de coluna. Camadas de tabela derivada são recusadas no template.

## Segmentos (R07)
Barra com base por coluna, cor por coluna com colorbar, retângulo e o marcador `_`. Qual energia saiu primeiro (FIFO, LIFO) vem pronta nos dados; o programa não deduz.

## Script exportado
O script traz o projeto como literal Python e chama o mesmo renderer do programa (`scientific_plot_studio.script`), sem Qt.
- Por quê: um segundo gerador de código Matplotlib duplicaria o renderer e divergiria dele.
- Consequência: o script **precisa deste pacote instalado**; não é Matplotlib puro. `build()` devolve a `Figure` para ajustes por código.
- Revisar se for preciso entregar um script a quem não pode instalar o pacote.
- Só caminhos relativos: dados fora da pasta do script são citados pelo nome do arquivo.
