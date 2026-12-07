# 0003 — Composição (Etapa 2)

- **Esquema 2**: só acrescenta campos opcionais; projetos v1 abrem direto e, ao serem regravados, o original é copiado para `*.v1.bak`.
- **Área e "área entre curvas" são o mesmo tipo**: `y2` vazio preenche até a linha de base.
- **Ordem da lista = ordem da legenda e do empilhamento**; `zorder` muda apenas o desenho.
- **Pilhas partem de zero**, positivos e negativos acumulados separadamente. Se um componente falta numa posição, a coluna inteira fica vazia e há aviso (nunca zero implícito).
- **Pilha exige X idêntico e unidades declaradas compatíveis**; senão a camada é recusada com erro.
- **Filtro seleciona linhas antes do desenho**; a linha liga os pontos selecionados (necessário em CSV formato longo). Valor ausente nunca satisfaz um filtro.
- **Undo/redo por instantâneos do modelo declarativo** (200 passos); os dados ficam em memória por (caminho, opções), sem reler o CSV.
- **Template não leva dados nem caminhos**: fontes viram `fonte1`, `fonte2`…; só nomes idênticos de coluna são sugeridos.
- **Legenda "fora" pertence à figura**, para o layout reservar espaço também ao lado do eixo direito.
