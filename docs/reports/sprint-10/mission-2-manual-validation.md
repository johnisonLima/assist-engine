# Sprint 10 — Roteiro de Validação Manual da Interface Web

A suíte verifica o conteúdo dos arquivos da interface, mas não executa o JavaScript. Este roteiro cobre o comportamento no navegador e deve ser repetido quando `app.js` mudar. As decisões estão na [ADR-037](../../adr/ADR-037-web-interface-delivery.md).

## Preparação

O servidor abaixo usa a aplicação e o Orchestrator reais, com um provider simulado, memória em processo e tempo máximo de 2,5 segundos. Não chama a OpenAI. Salve-o fora do repositório, como `demo.py`, e execute-o no ambiente virtual do projeto:

```python
import asyncio
from contextlib import asynccontextmanager

import uvicorn

from application.chat_service import ChatService
from composition_root import ConversationMemory, compose_application
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import AIProviderFinishReason, AIProviderResponse, IAIProvider
from core.ai.exceptions import AIProviderTimeoutError
from infrastructure.http.app import create_app
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider


class DemoProvider(IAIProvider):
    async def generate(self, request):
        text = request.messages[-1].content
        print("provider:", text[:40], flush=True)
        if text == "indisponível":
            raise AIProviderTimeoutError("SEGREDO")
        if text == "defeito":
            raise RuntimeError("SEGREDO")
        if text == "trave":
            await asyncio.Event().wait()
        if text == "lento":
            await asyncio.sleep(1.5)
        content = f"re: {text[:200]} (mensagens: {len(request.messages)})"
        if text == "html":
            content = "<img src=x onerror=alert(1)><script>alert(1)</script> **texto**"
        return AIProviderResponse(
            content=content, finish_reason=AIProviderFinishReason.COMPLETED
        )


@asynccontextmanager
async def opener():
    application = compose_application(
        fallback_executor=AIEngine(provider=DemoProvider()),
        memory=ConversationMemory(InMemoryMemoryProvider(), 20),
    )
    yield ChatService(application.orchestrator)


uvicorn.run(create_app(opener, request_timeout=2.5), host="127.0.0.1", port=8765)
```

Abra `http://127.0.0.1:8765/` com as ferramentas de desenvolvedor na aba de rede.

## Roteiro

| # | Ação | Resultado esperado |
|---|---|---|
| 1 | Abrir a página | Título, aviso de memória, conversa vazia e foco no campo. |
| 2 | Digitar `ola`, Shift + Enter, `dois`, Enter | Uma requisição. A quebra de linha aparece na mensagem e na resposta. |
| 3 | Enviar `lento` e pressionar Enter e o botão repetidamente | "Processando…", botão desabilitado e uma única requisição. A resposta informa 3 mensagens. |
| 4 | Comparar os corpos das requisições | O mesmo `conversation_id` em todas. |
| 5 | Enviar `html` | As marcas aparecem como texto. Nenhum alerta é aberto. |
| 6 | Enviar `indisponível` | Apresentado como resposta comum, com status 200. |
| 7 | Enviar `defeito` | Erro com aviso de duplicação, sem "SEGREDO". O texto volta ao campo. |
| 8 | Editar o texto e enviar outra mensagem | O erro desaparece, e a conversa continua. |
| 9 | Enviar `trave` | Após 2,5 segundos, erro de tempo máximo com aviso de duplicação. |
| 10 | Enviar somente espaços | "Digite uma mensagem.", sem requisição. |
| 11 | Colar 8.001 caracteres; depois, 8.000 emojis | O primeiro é recusado sem requisição. O segundo é aceito. |
| 12 | Compor texto por IME e confirmar com Enter | A confirmação não envia a mensagem. |
| 13 | Parar o servidor, enviar, reiniciá-lo e reenviar | Erro genérico com aviso de duplicação; depois, resposta normal. |
| 14 | Recarregar a página | Conversa e campo vazios, e outro `conversation_id`. |
| 15 | Reduzir a largura para 375 px | Sem rolagem horizontal, com o campo e o botão visíveis. |

## Execução de 2027-01-01

Todos os itens foram aprovados no navegador integrado do Claude, baseado em Chromium, com duas ressalvas:

- **Item 11:** o texto foi inserido por script, e não colado.
- **Item 12:** a composição foi simulada por eventos de teclado. Falta repeti-lo com um IME real.

Também foram simuladas respostas fora do contrato: status 200 sem JSON, sem `content`, nulo ou com `content` numérico; 502 em HTML; e 422 sem o envelope. Todas resultaram no erro genérico, sem o conteúdo recebido.

## Execução complementar de 2027-01-01, na Missão 3

O pacote foi instalado a partir do wheel em um ambiente temporário e iniciado pela entrada oficial, `main.py`, com o SDK real da OpenAI diante de um servidor local simulado e memória em SQLite.

- **Chromium:** itens 1, 3 a 6, 9, 13 e 14 aprovados, além da recusa 422. O item 9 usou o tempo máximo de produção, com o erro apresentado em 60,0 segundos. No item 13, o contexto foi mantido após o reinício. Duas abas mantiveram conversas isoladas.
- **Firefox 156, sem janela:** itens 2, 3, 5, 10 e 14 aprovados, com teclas enviadas pelo protocolo de automação do navegador.

Safari, leitores de tela e um IME real não foram verificados. No Firefox, os erros 4xx, 5xx e de rede também não.
