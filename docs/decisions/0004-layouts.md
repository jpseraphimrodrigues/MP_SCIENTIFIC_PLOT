# 0004 — Layouts e publicação (Etapa 3)

- **Grade regular linha a linha** (`rows`, `cols`, pesos de altura/largura), sem painéis que ocupam várias células: nenhum dos exemplos R04–R09 exige.
- **Reduzir a grade nunca apaga painel preenchido**: a mudança é recusada.
- **Estatísticas são declarativas** (operação + coluna), calculadas no desenho; nenhuma fórmula digitada é avaliada.
- **Integral** exige método e, quando o último valor também vale um intervalo, a duração dele; recusa lacunas e tempo não crescente.
- **Legenda única** junta itens de mesmo nome e estilo.
- **Replicar painel** troca só o que o usuário mapear; nada é inferido por posição.
- **EPS** torna opacos os elementos translúcidos e avisa; **TIFF** usa compressão LZW (sem perdas).
- **Esquema 3** só acrescenta campos opcionais; mesma política de migração e backup de [0003](0003-composicao.md).
