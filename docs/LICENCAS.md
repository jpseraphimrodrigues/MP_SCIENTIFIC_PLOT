# Licenças

## Do projeto
O Scientific Plot Studio é distribuído sob a licença **MIT** ([LICENSE](../LICENSE)): pode ser usado, modificado e redistribuído, mantendo o aviso de autoria, sem garantia. A licença vale para o código deste repositório; as dependências abaixo continuam com as delas.

## Das dependências

Revisão feita a partir dos metadados dos pacotes instalados (`uv.lock`). Não é parecer jurídico.

| Pacote (execução) | Licença declarada |
|---|---|
| PySide6 Essentials, shiboken6 6.12.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| Matplotlib 3.11.2 | licença do Matplotlib (estilo PSF) |
| NumPy 2.5.5 | BSD-3-Clause e outras permissivas |
| pandas 3.1.2, contourpy, python-dateutil | BSD-3-Clause |
| cycler, kiwisolver | BSD |
| fonttools, pyparsing, pillow | MIT / MIT-CMU |
| packaging | Apache-2.0 OR BSD-2-Clause |
| tzdata | Apache-2.0 |

Ferramentas de desenvolvimento (não distribuídas): pytest, pytest-qt, pluggy, iniconfig, Ruff (MIT), Pygments (BSD-2-Clause), typing_extensions (PSF-2.0).

Ferramentas de empacotamento: PyInstaller 6.22.3 (GPL-2.0-ou-posterior com exceção que permite distribuir os programas gerados; o *bootloader* dele vai dentro do pacote), setuptools (MIT) e appimagetool 1.9.1 (usado só para montar o AppImage).

## Nos arquivos distribuídos
`installer/build.py` inclui a licença do projeto, esta página, os textos da LGPL-3.0 e GPL-3.0, a licença do Python e as licenças que os pacotes Python trazem (no AppImage, em `usr/share/licenses/`; no Windows, na pasta `licencas/` que acompanha o `.exe` — entregue as duas coisas juntas).

O Qt e o PySide6 são usados sob a LGPL-3.0, sem modificação; o código-fonte deles está em <https://download.qt.io/official_releases/>. Para trocar essas bibliotecas: extraia o AppImage (`--appimage-extract`) e substitua os arquivos, ou gere o programa de novo a partir deste repositório com a versão desejada (também no Windows).

## Pendência
- **Faltam no pacote os avisos das bibliotecas do sistema** que o PyInstaller recolhe (GLib, ICU, xcb, xkbcommon e outras) e dos componentes de terceiros embutidos no Qt. Completar antes de uma distribuição ampla ou comercial.
- Fontes embutidas em PDF vêm do Matplotlib (DejaVu).
