# 0006 — Anotar ponto, edição múltipla e caixa de zoom

## Anotar um ponto
Botão direito num dado cria uma anotação comum (texto, posição, seta). O texto é **fixo**: se o CSV mudar, os números escritos não se atualizam. Só o ponto existente é anotado; nada é interpolado.

## Edição de várias camadas
Aparecem apenas propriedades de estilo que todas aceitam. Valor diferente é marcado como "(vários)" e só o campo mexido é gravado em todas. Nome, colunas, filtros e texto continuam individuais.

## Caixa de zoom
- É uma camada (`zoom`, schema 5) com a região em dados e a posição em fração do painel. Redesenha as camadas de dados e de referência do **mesmo eixo Y**; não copia os dados.
- Por quê uma camada e não um painel: aproveita lista, desfazer, template, exportação e script.
- Anotações não entram na caixa. A legenda não muda de posição para desviar dela: a caixa nasce no canto mais vazio e pode ser arrastada.
- Um zoom em painel separado já é possível copiando o painel e definindo os limites dos eixos.
