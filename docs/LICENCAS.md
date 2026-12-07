# Licenças das dependências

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

## Pendências antes de distribuir
- **O projeto ainda não tem licença própria.** Sem um arquivo `LICENSE`, ninguém além do autor tem permissão de uso. Decisão do autor.
- O AppImage e o `.exe` precisam cumprir a LGPL do Qt/PySide6 (permitir trocar as bibliotecas, incluir os textos de licença e os avisos). Rodar pelo `uv` não redistribui nada.
- `installer/build.py` copia só as licenças que os pacotes Python trazem. **Faltam no pacote os textos da LGPL/GPL do Qt e do PySide6, a licença do Python e as das bibliotecas do sistema** que o PyInstaller recolhe (GTK, GLib, ICU e outras). Completar antes de entregar a terceiros.
- Fontes embutidas em PDF vêm do Matplotlib (DejaVu).
