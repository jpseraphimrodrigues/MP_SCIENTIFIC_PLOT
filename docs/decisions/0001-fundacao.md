# 0001 — Fundação

- **`pyside6-essentials` em vez de `pyside6`**: o app só usa Qt Widgets; evita baixar WebEngine e addons.
- **Dataclasses com validação própria, sem Pydantic**: decodificação estrita (campo desconhecido ou tipo errado é erro) em poucas linhas.
- **Estilo como campos da camada**, não objeto aninhado como no exemplo ilustrativo de `03_dados.md`.
- **Um painel por figura** até a Etapa 3; `FigureSpec.panels` já é lista, então subplots não mudam o esquema.
- **Renderer usa o estilo padrão do Matplotlib**, ignorando `matplotlibrc` do usuário (reprodutibilidade; também impede `usetex`).
- **Prévia mantém o tamanho físico da figura** e ajusta apenas o DPI de tela.
- **Python `>=3.12,<3.14`**, baseline 3.12 (`.python-version`).
