# Instruções permanentes ao agente de IA

## Missão
Implementar o Scientific Plot Studio conforme `README.md` e `docs/`. O usuário deve produzir figuras científicas complexas sem editar código. A interface não deve reproduzir a complexidade de LabPlot/Excel.

## Regras obrigatórias
- Ler toda a documentação antes de alterar código. Inspecionar arquivos e histórico existentes; nunca sobrescrever trabalho do usuário.
- Implementar incrementalmente conforme o roadmap, mantendo o aplicativo executável após cada etapa. Não criar apenas telas estáticas ou botões sem comportamento.
- Usar `uv`, `pyproject.toml`, `uv.lock`, ambiente local `.venv`; não depender de instalação global de pacotes. Não usar pip diretamente como fluxo principal.
- Usar arquitetura modular, tipagem nas interfaces públicas, nomes claros em inglês no código e mensagens úteis em português na UI. Não concentrar o produto final em um monolito.
- Separar UI, modelo declarativo de figura, dados, renderer e persistência. A UI altera o modelo; o renderer consome o modelo; exportação usa o mesmo renderer.
- Não alterar CSV original; não descartar, ordenar, interpolar, normalizar, agregar ou converter valores silenciosamente. Transformações explícitas e reversíveis.
- Proibido executar `eval`, `exec`, shell ou código arbitrário vindo de CSV, fórmulas, templates e projetos. Validar JSON, caminhos e limites de tamanho; não usar pickle para persistência.
- Sem telemetria, login, nuvem, publicidade, banco de dados servidor, IA embutida, backend web ou rede obrigatória. Não introduzir dependências sem justificativa.
- Preservar significado científico, unidade, sinal, escala, alinhamento temporal e ausência de dados. Nunca fabricar observações para preencher lacunas.
- Não prometer funcionalidades não testadas. Ao encontrar limitação, registrar com impacto, alternativa e critério de resolução.
- Não apagar histórico Git, não fazer force push, não publicar repositório ou dados privados sem autorização. Commits pequenos e descritivos; só declarar commit realizado se de fato existir.
- Não instalar dependências desnecessárias; não introduzir PyQtGraph no MVP. Não trocar stack sem registrar decisão e justificar.

## Definição de pronto
Código funcional, testes relevantes executados, critérios de aceite demonstrados, documentação atualizada, nenhum botão falso, erros tratados, `uv.lock` versionado, ausência de regressões conhecidas não documentadas. Registrar comandos executados e resultados reais. Usar imagens de referência como casos de teste, não como fonte de dados numéricos.

## Procedimento por tarefa
1. Ler escopo e critérios; identificar riscos e dependências.
2. Inspecionar estado Git e estrutura atual; propor alterações pequenas.
3. Implementar e testar modelo/serviços antes da integração visual quando possível.
4. Executar lint, testes e smoke test da interface quando ambiente gráfico permitir.
5. Atualizar `CHANGELOG.md` e `docs/STATUS.md` com evidências, pendências e próxima etapa.
6. Encerrar com resumo técnico, arquivos alterados, testes, limitações e comandos para executar.

Se uma decisão não estiver especificada, escolher a opção reversível mais simples, documentar em `docs/decisions/`; pedir intervenção apenas se houver risco material de perda de dados, mudança de escopo ou decisão irreversível.
