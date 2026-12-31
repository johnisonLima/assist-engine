# AI Provider Contracts

**Status:** Contratos aprovados para a primeira implementação textual; implementados em `system/src/core/ai/`
**Escopo:** fronteira agnóstica a providers do `IAIProvider` no Core

Este é o documento normativo para `AIProviderRequest`, `AIProviderResponse` e as exceções da fronteira `IAIProvider`. A propriedade dos contratos foi estabelecida pela [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md). A evolução que acrescenta o papel SYSTEM foi aprovada no escopo documental da Sprint 6, registrada nesta versão do contrato e implementada no Core e no `OpenAIProvider`, preservando a autoria da fronteira definida pela ADR-021. A interpretação de resposta e conversão para `Result` são responsabilidades do AI Engine, conforme [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md).

## 1. Assinatura e fronteira

```python
async def generate(
    request: AIProviderRequest,
) -> AIProviderResponse:
    ...
```

`IAIProvider` é um contrato do Core. O Composition Root seleciona e instancia o Adapter e injeta sua implementação no AI Engine. O Adapter implementa a porta, traduz o contrato para a API externa e retorna uma resposta normalizada. O Adapter não conhece `Result` e não determina a semântica funcional da resposta. `AIProviderRequest` não é `Request` nem `Context`; `AIProviderResponse` não é `Result`.

## 2. AIProviderRequest

`AIProviderRequest` contém um único campo:

| Campo | Tipo conceitual | Regra |
|---|---|---|
| `messages` | sequência ordenada de `AIProviderMessage` | Deve conter pelo menos uma mensagem. |

Cada `AIProviderMessage` contém:

| Campo | Tipo | Regra |
|---|---|---|
| `role` | enumeração `system`, `user` ou `assistant` | Obrigatório; nenhum outro valor é aceito. |
| `content` | `str` | Obrigatório e não vazio após remoção de espaços em branco. |

O AI Engine projeta os turnos anteriores de `Context.memory_entries`, preservando papéis, textos e ordem, e acrescenta a mensagem atual como `user`. Quando a capacidade Knowledge estiver habilitada, acrescenta no início uma única mensagem `system` com instruções confiáveis; depois do histórico, envia uma mensagem `user` com as evidências externas não confiáveis, quando existirem, e outra com a pergunta atual, conforme as ADRs [029](../adr/ADR-029-knowledge-integration-in-ai-engine.md), [031](../adr/ADR-031-rag-evidence-policy.md) e [032](../adr/ADR-032-rag-security-and-traceability.md). Sem Knowledge, a projeção permanece exatamente a definida pela ADR-027, sem SYSTEM nem fontes. `MemoryEntry.sequence` e a identidade da conversa não fazem parte do contrato.

`messages` vazio, role inválido ou conteúdo não textual/vazio são requests inválidos. Pode haver no máximo uma mensagem SYSTEM e, quando presente, ela deve ocupar a posição zero. Deve existir pelo menos uma mensagem não-SYSTEM. SYSTEM contém somente instruções confiáveis; dados recuperados de documentos não podem ser colocados nesse papel. Conteúdo não textual de origem deve ser rejeitado explicitamente pelo AI Engine com `ControlledFailureResult` de código `ai_unsupported_content`; não pode ser descartado nem convertido silenciosamente. Com Knowledge habilitado, o mesmo código se aplica ao texto sem representação em UTF-8 estrito, conforme a ADR-029.

## 3. AIProviderResponse

`AIProviderResponse` contém:

| Campo | Tipo conceitual | Regra |
|---|---|---|
| `content` | `str \| None` | Texto normalizado retornado pelo provider; pode ser ausente ou vazio quando não houve conteúdo. Se presente, deve ser texto. |
| `finish_reason` | `AIProviderFinishReason` | Obrigatório e deve ser um dos valores definidos abaixo. |

`AIProviderFinishReason` possui estes valores:

| Valor | Significado |
|---|---|
| `COMPLETED` | Geração concluída normalmente. |
| `OUTPUT_LIMIT_REACHED` | Geração interrompida pelo limite de saída do provider. |
| `CONTENT_FILTERED` | Provider bloqueou a resposta por filtro de conteúdo. |
| `OTHER` | Motivo não classificado nas categorias anteriores. |

O Adapter mapeia motivos específicos do provider para essas categorias. Uma resposta estruturalmente inválida do provider é tratada pelo Adapter como `AIProviderInvalidResponseError`, não como uma resposta normalizada incompleta.

Para determinar se uma geração concluída contém texto válido, o AI Engine aplica `content.strip()`. `None`, `""` e strings compostas somente por espaços em branco não são conteúdo textual válido e não podem produzir `SuccessResult`.

O contrato não inclui, nesta versão, nome/modelo utilizado, tokens, custo, metadados brutos ou campos específicos de um provider. O contrato não prevê conteúdo multimodal.

## 4. Exceções da fronteira

As exceções do contrato são independentes do SDK usado por qualquer Adapter. Todas herdam da base comum `AIProviderError`:

| Exceção | Significado |
|---|---|
| `AIProviderError` | Classe-base das falhas conhecidas na fronteira do provider. |
| `AIProviderAuthenticationError` | Autenticação ou autorização rejeitada pelo provider. |
| `AIProviderRateLimitError` | Limite de requisições ou cota do provider atingido. |
| `AIProviderTimeoutError` | A operação expirou aguardando o provider. |
| `AIProviderUnavailableError` | Provider indisponível ou falha de comunicação classificada como indisponibilidade. |
| `AIProviderInvalidResponseError` | Resposta externa não pôde ser traduzida para `AIProviderResponse` válido. |
| `AIProviderRequestError` | Provider rejeitou a requisição por erro conhecido que não se enquadra nas categorias anteriores. |

O Adapter traduz falhas conhecidas do SDK para a categoria correspondente, preserva a exceção original como causa e não deixa tipos de exceção do SDK atravessarem a porta. Exceções inesperadas não são convertidas em uma dessas categorias por captura genérica.

O AI Engine captura apenas as categorias específicas enumeradas, não a base genérica `AIProviderError`, e, conforme ADR-025, retorna `ControlledFailureResult` com códigos estáveis e mensagens seguras. Exceções desconhecidas propagam-se com sua causa, conforme as regras gerais de [Core Execution Contracts](09-core-execution-contracts.md).

| Exceção | Código do `ControlledFailureResult` |
|---|---|
| `AIProviderAuthenticationError` | `ai_provider_authentication_error` |
| `AIProviderRateLimitError` | `ai_provider_rate_limit` |
| `AIProviderTimeoutError` | `ai_provider_timeout` |
| `AIProviderUnavailableError` | `ai_provider_unavailable` |
| `AIProviderInvalidResponseError` | `ai_provider_invalid_response` |
| `AIProviderRequestError` | `ai_provider_request_rejected` |

## 5. Limites da primeira implementação

- Somente geração textual, uma geração por chamada e resposta completa aguardada de forma assíncrona.
- Sem streaming, múltiplas gerações, ranqueamento ou fallback entre providers.
- Sem `ContentPart` ou tipos de imagem, áudio, vídeo e arquivo.
- Cada Adapter deve mapear explicitamente SYSTEM, USER e ASSISTANT; papéis desconhecidos devem produzir falha clara, nunca fallback silencioso para assistant.
- Sem `temperature`, `top_p`, `max_output_tokens` ou `stop_sequences` no contrato comum.
- Modelo, credenciais e configurações próprias da OpenAI pertencem à configuração do Adapter; segredos não pertencem ao Core.
- O Adapter não aceita silenciosamente parâmetros ou conteúdo fora do contrato.
- Esses limites descrevem a primeira implementação. O estado de cada componente está em [Estado do Projeto](../project-status.md).

## Referências

- [ADR-004 — Abstração de Provedores de Inteligência Artificial](../adr/ADR-004-ai-provider.md)
- [ADR-021 — Propriedade dos contratos do AI Provider](../adr/ADR-021-ai-provider-contract-ownership.md)
- [ADR-024 — Modelo de execução assíncrona do Core](../adr/ADR-024-async-core-execution.md)
- [ADR-025 — Interpretação de respostas e falhas do AI Provider](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
- [ADR-029 — Integração de Knowledge no AIEngine](../adr/ADR-029-knowledge-integration-in-ai-engine.md)
- [ADR-031 — Política de Evidências e Ausência de Resultados](../adr/ADR-031-rag-evidence-policy.md)
- [ADR-032 — Segurança e Rastreabilidade de Evidências RAG](../adr/ADR-032-rag-security-and-traceability.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
- [AI Engine](04-components/09-ai-engine.md)
