# 07 — Prompt inicial para agente no VS Code

Copie a instrução abaixo para o agente após extrair o pacote na raiz do repositório.

---

Atue como engenheiro de software sênior especializado em Python, Qt e visualização científica. Implemente o Scientific Plot Studio: aplicativo desktop local para transformar CSV em figuras científicas por interface visual, sem obrigar o usuário a escrever código.

Leia integralmente `README.md`, `AGENTS.md` e todos os Markdown em `docs/`, inclusive as nove referências visuais. Trate-as como especificação de capacidades; não reconstrua dados das imagens nem copie problemas de legibilidade. O objetivo central é simplicidade, composição por camadas, integridade dos dados e reprodutibilidade.

Inspecione o diretório e o estado Git. Preserve arquivos existentes. Caso ainda não exista projeto Python, inicialize uma estrutura src-layout com `uv`, `pyproject.toml`, `.python-version`, `uv.lock` e configuração VS Code. Use PySide6, Pandas, NumPy, Matplotlib. Proponha alterações de stack apenas com justificativa técnica documentada. Não instale dependências de sistema, publique código ou force push sem autorização.

Execute o roadmap incrementalmente. Nesta primeira execução, implemente a Etapa 0 e, se o ambiente permitir e o checkpoint estiver validado, a Etapa 1. Não pare apenas após apresentar um plano: produza código funcional, fixture sintética, testes e instruções de execução. Não crie funcionalidades fictícias ou botões decorativos. Faça primeiro o modelo e renderer independentes da UI; depois integre o canvas e os controles. O modelo de dados deve comportar futuramente camadas mistas, barras empilhadas, áreas hachuradas, eixos duplos, referências, anotações, subplots e templates, sem necessidade de reescrever o núcleo.

Use `uv run` para comandos, execute testes/lint e smoke test se possível. Registre evidências reais em `docs/STATUS.md`, atualize changelog e documentação, informe limitações e decisões. Se houver erro de ambiente, apresente diagnóstico e solução proposta; não declare teste executado se não o fez. Faça commits pequenos se autorizado no ambiente e preserve o histórico. Não use dados reais do usuário como fixture sem autorização.

Ao final informe: funcionalidades implementadas, arquivos alterados, comandos de execução, resultado dos testes, critérios de aceitação satisfeitos, pendências e próxima etapa. Continue somente dentro dos limites definidos pela tarefa corrente e pelo ambiente.

---

## Prompt de continuidade

Leia `AGENTS.md`, `docs/STATUS.md`, roadmap e testes; inspecione Git e alterações não commitadas. Identifique a primeira etapa incompleta. Implemente o próximo incremento funcional, sem reescrever componentes válidos nem ampliar escopo arbitrariamente. Execute testes e atualize evidências e documentação. Priorize regressões e critérios de aceitação pendentes antes de adicionar recursos opcionais.
