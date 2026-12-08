# 0009 — Interface V2

## Decisão
- Continua em Qt Widgets. Estilo **Fusion** em todos os sistemas: desenho igual no Linux e no Windows, e obedece à paleta.
- Cores só em `ui/theme.py`. O renderer não as lê: a figura e a exportação não mudam com o tema.
- Texto secundário e erro ficaram um pouco mais escuros no tema claro (`#4E555E`, `#9B2730`) que a proposta, para passar de 4,5:1 também sobre a barra de ferramentas.
- **Ícones:** desenhos próprios em SVG (`ui/icons.py`), recoloridos pelo tema. Lucide (ISC) e Tabler (MIT) foram considerados: exigiriam baixar, versionar e manter licenças para cerca de 20 ícones, e não têm os símbolos científicos pedidos.
- A barra de ferramentas volta (a decisão 0007 a tinha removido); a nova especificação a pede. Os botões de visão e de recolher painéis passaram do canto do menu para o fim dela.
- Os alvos "Solte aqui" aparecem só durante o arraste.
- Painéis laterais e inferior são `QDockWidget` sem botão de fechar: quem mostra e esconde são os ícones da barra, que ficam sempre coerentes. Layout salvo por usuário com `QSettings` (nada é gravado nos testes).
- A tabela de dados não voltou para a área inferior (decisão do autor); fica nos modos Dados e Lado a lado.
- Combos acompanham a largura do painel em vez do item mais longo, e o painel Dados rola em telas baixas.
- Campos sem efeito são escondidos, não desabilitados; um valor já gravado nunca é apagado por estar escondido.
