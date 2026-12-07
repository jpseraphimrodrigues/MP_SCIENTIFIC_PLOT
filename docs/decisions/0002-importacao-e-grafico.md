# 0002 — Importação e gráfico básico

- **Leitura com o módulo `csv` da biblioteca padrão** (modo estrito) e conversão com pandas: permite relatar cada linha rejeitada pelo número e recusa aspas não fechadas.
- **Coluna só vira número se todos os valores presentes forem números**; caso contrário permanece texto, com aviso. Nada é convertido em ausente.
- **Datas automáticas apenas em ISO 8601 sem fuso**; outros formatos precisam ser informados.
- **ID de coluna = cabeçalho original**; repetidos recebem `#2`, `#3` na ordem em que aparecem; sem cabeçalho, `coluna_N`.
- **Hash SHA-256 calculado na importação** (bytes efetivamente lidos) e conferido ao reabrir.
- **Eixo X de texto com valores repetidos é bloqueado**: o Matplotlib os juntaria numa só posição.
- **SVG usa texto convertido em caminhos** (padrão do Matplotlib); **PDF embute TrueType** (texto editável).
- **Salvar e exportar gravam em arquivo temporário e substituem o destino** só ao terminar.
