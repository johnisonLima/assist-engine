# AI Provider Contracts

**Status:** Propriedade e fronteira aprovadas; esquemas e implementação pendentes  
**Escopo:** contratos da fronteira `IAIProvider` pertencentes à arquitetura do Core

Este documento é a referência normativa para propriedade e responsabilidade dos contratos `AIProviderRequest` e `AIProviderResponse`. A decisão arquitetural está registrada na [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md). Esta especificação não afirma que os contratos ou o AI Provider estejam implementados.

## 1. Fronteira e responsabilidades

```text
AI Engine → AIProviderRequest → IAIProvider → AIProviderResponse
                                  │
                                  ▼
                         Adapter implementador
                                  │ traduz
                                  ▼
                         Provedor externo
```

- `AIProviderRequest` e `AIProviderResponse` são contratos da fronteira `IAIProvider` e pertencem à arquitetura do Core.
- O AI Engine constrói `AIProviderRequest`.
- `IAIProvider` recebe `AIProviderRequest` e retorna `AIProviderResponse`.
- O Adapter implementador traduz os contratos do Core para o provedor externo e encapsula os formatos específicos desse provedor.
- Construir `AIProviderRequest` não torna o AI Engine proprietário documental dos contratos. A definição normativa de ambos reside neste documento.

## 2. Distinção dos contratos de execução

`AIProviderRequest` não é sinônimo de `Request` nem de `Context`, definidos em [Core Execution Contracts](09-core-execution-contracts.md). `AIProviderResponse` não é sinônimo de `Result` desse documento.

Esta especificação não define como `AIProviderResponse` se relaciona com ou é transformado em `Result`.

## 3. Limites e pendências

Este documento formaliza localização normativa e responsabilidades, não o conteúdo dos esquemas. Permanecem pendentes de decisão campos obrigatórios ou opcionais, tipos, estrutura, mensagens, parâmetros de geração, metadados, validação, tratamento de erros e comportamento específico de provedores. Nenhum desses elementos deve ser inferido desta definição de propriedade.

## Referências

- [ADR-004 — Abstração de Provedores de Inteligência Artificial](../adr/ADR-004-ai-provider.md)
- [ADR-021 — Propriedade dos contratos do AI Provider](../adr/ADR-021-ai-provider-contract-ownership.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
- [AI Engine](04-components/09-ai-engine.md)
