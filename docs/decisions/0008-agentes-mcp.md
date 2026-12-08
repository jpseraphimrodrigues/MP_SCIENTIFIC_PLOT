# 0008 — Agentes por MCP e linha de comando

## Decisão
- Sem janela: cada operação abre o projeto, altera, desenha para conferir e salva. O autor decidiu que não precisa ver o agente mudando a tela; o chat embutido foi abandonado.
- `service.py` concentra as operações; `cli.py` e `mcp_server.py` só as expõem. Usa o mesmo modelo, leitura de dados, renderer e persistência da janela.
- Sem CommandBus nem EventBus: não há janela a avisar, e o desfazer é uma pilha de cópias do projeto em um arquivo ao lado dele.
- Trava com `QLockFile` (já presente no PySide6).
- Transporte só stdio: nenhuma porta aberta.

## Dependência nova
SDK oficial `mcp` 2.x (MIT), como extra opcional `mcp` (e no grupo de desenvolvimento, para os testes). Traz 28 pacotes, entre eles um servidor web e `opentelemetry-api`; este último não envia nada sem um exportador, que não é instalado nem configurado. O programa de janela não importa o SDK, então AppImage e `.exe` não mudam.

## Limites
- A janela não atualiza sozinha; ao salvar, pergunta antes de substituir alterações feitas por fora.
- A figura continua única por projeto; templates não têm operação própria.
