# ADR-021 — Propriedade dos contratos do AI Provider

**Status:** Aceita
**Data:** 2026-12-16

**Evolução:** A transformação de `AIProviderResponse` em `Result`, pendente nesta decisão original, foi definida pela [ADR-025](ADR-025-ai-engine-response-interpretation-and-provider-failures.md). A assinatura assíncrona da porta está definida pela [ADR-024](ADR-024-async-core-execution.md).

## Contexto

A arquitetura nomeia `AIProviderRequest` e `AIProviderResponse` na fronteira `IAIProvider`, mas não determina onde suas definições normativas devem residir nem distingue a propriedade documental da responsabilidade de construir a requisição. Essa definição é necessária para manter a fronteira do Core independente dos formatos dos provedores externos.

## Decisão

`AIProviderRequest` e `AIProviderResponse` são contratos da fronteira `IAIProvider`, pertencentes à arquitetura do Core. Sua definição normativa fica centralizada em [AI Provider Contracts](../architecture/11-ai-provider-contracts.md).

O AI Engine constrói `AIProviderRequest`. `IAIProvider` recebe essa requisição e retorna `AIProviderResponse`. O Adapter que implementa `IAIProvider` traduz esses contratos para o provedor externo. A responsabilidade do AI Engine por construir a requisição não o torna proprietário documental dos contratos.

`AIProviderRequest` não é sinônimo de `Request` nem de `Context`; `AIProviderResponse` não é sinônimo de `Result`. Esta decisão não define transformação de `AIProviderResponse` em `Result`.

Os contratos da fronteira do Core não incorporam formatos proprietários de provedores externos. O Adapter mantém a tradução para esses formatos sob sua responsabilidade.

## Fora do escopo

Esta decisão não define campos, tipos, esquemas, mensagens, parâmetros de geração, metadados, validação, tratamento de erros ou comportamento específico de provedores. Esses detalhes permanecem pendentes de decisão.

## Consequências

### Positivas

- Estabelece uma fonte normativa única para os dois contratos.
- Distingue propriedade documental de construção e consumo em execução.
- Preserva a fronteira do Core frente a formatos de provedores externos.

### Custos e limitações

- A definição de conteúdo dos contratos permanece pendente e deverá ser decidida separadamente.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-004 — Abstração de Provedores de Inteligência Artificial](ADR-004-ai-provider.md)
- [ADR-009 — Utilizar IA apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [AI Provider Contracts](../architecture/11-ai-provider-contracts.md)


## Evolução do contrato — papel SYSTEM (Sprint 6)

A propriedade dos contratos continua pertencendo à fronteira `IAIProvider`, conforme esta ADR. A evolução aprovada para a Sprint 6 acrescenta `AIProviderMessageRole.SYSTEM` ao contrato `AIProviderRequest`, sem transferir a propriedade do contrato para Knowledge.

As regras normativas são:
- no máximo uma mensagem SYSTEM;
- SYSTEM, quando presente, ocupa a primeira posição;
- deve existir pelo menos uma mensagem não-SYSTEM;
- SYSTEM contém somente instruções confiáveis;
- evidências recuperadas de documentos nunca são inseridas em SYSTEM;
- cada Adapter mapeia explicitamente SYSTEM, USER e ASSISTANT; papéis desconhecidos falham explicitamente, sem fallback para assistant.

A especificação completa e as validações estão em [AI Provider Contracts](../architecture/11-ai-provider-contracts.md). A integração de Knowledge e a preparação de mensagens são definidas pelas ADRs [029](ADR-029-knowledge-integration-in-ai-engine.md), [031](ADR-031-rag-evidence-policy.md) e [032](ADR-032-rag-security-and-traceability.md).
