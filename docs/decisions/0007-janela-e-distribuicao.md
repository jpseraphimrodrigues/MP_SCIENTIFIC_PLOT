# 0007 — Janela, splash e distribuição

## Janela
- A barra de ferramentas saiu: repetia o menu. Modos de visualização e painéis recolhíveis são ícones no canto da barra de menus.
- Ícones, logotipo e splash são desenhados em código (`ui/icons.py`, `ui/branding.py`): iguais em qualquer sistema e sem arquivos de imagem.
- O splash aparece enquanto as bibliotecas carregam; não há espera artificial.

## Distribuição
- **PyInstaller** (grupo de dependências `build`, não vai para a execução normal). Não há compilação cruzada: o `.exe` é gerado no Windows e o AppImage no Linux.
- Windows: arquivo único. Linux: pasta dentro de um AppImage, gerado com `appimagetool` 1.9.1 (baixado pelo script, com SHA-256 conferido).
- O workflow `release.yml` é só manual: publicar binários é decisão do autor.
- `--selftest` abre a janela e exporta todos os formatos, para conferir se o pacote está completo.
- O AppImage da CI é feito no Ubuntu 22.04 para rodar em sistemas mais novos.

## Pendências antes de entregar a terceiros
Ver `docs/LICENCAS.md`: o projeto não tem licença própria e o Qt/PySide6 é LGPL.
