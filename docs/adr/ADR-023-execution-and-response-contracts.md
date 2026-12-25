# ADR-023 — Contratos de execução e construção de Response

**Status:** Aceita; assinatura de Executor parcialmente substituída pela ADR-024
**Data:** 2026-12-24

**Evolução:** A assinatura síncrona de Executor descrita neste registro foi substituída pela assinatura assíncrona da [ADR-024](ADR-024-async-core-execution.md). As decisões de `Result`, ResponseBuilder e Response permanecem vigentes. A assinatura abaixo registra a decisão original e deve ser lida com essa evolução.

## Contexto

O fluxo do Core precisa de contratos explícitos entre a estratégia de execução e o mecanismo que constrói a resposta. Esses contratos devem manter `Result` no Core e separar a classificação interna do resultado da resposta entregue ao Adapter.

## Decisão

### Executor

Uma estratégia de execução implementa o contrato:

```python
execute(request: Request, context: Context) -> Result
```

O contrato recebe `Request` e `Context` como argumentos separados e retorna `Result`.

### Result

`Result` permanece um conceito do Core. Existem quatro variantes: `SuccessResult`, `NegativeResult`, `NeedsInputResult` e `ControlledFailureResult`.

As propriedades comuns e específicas aprovadas são:

- `content` é obrigatório e não pode ser vazio;
- `data` utiliza tipagem genérica;
- `ControlledFailureResult` exige `code: str`.

Esta decisão não atribui semânticas adicionais às variantes além de sua classificação e das propriedades registradas acima.

### ResponseBuilder

O ResponseBuilder recebe `Result`, utiliza somente `Result.content` e produz `Response`. Não recebe `Context` como entrada desse contrato e não interpreta `Result.data`.

### Response e Adapter

`Response` não transporta a classificação interna da variante de `Result`. O Adapter recebe `Response` e não conhece as variantes de `Result`.

Necessidades futuras de comportamento específico de canais devem ser avaliadas em decisão separada.

## Consequências

### Positivas

- Mantém o contrato de execução independente do contrato de comunicação.
- Preserva `Result` no Core e limita o ResponseBuilder ao conteúdo necessário para construir `Response`.
- Mantém o Adapter independente das variantes internas de `Result`.

### Limitações

- As classes e contratos descritos não estão implementados integralmente no código atual.
- Esta decisão não especifica comportamentos específicos de canais nem acrescenta semânticas às variantes de `Result`.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-010 — Tools as Capabilities](ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-015 — Business Modules como estratégias de execução](ADR-015-business-modules-as-executors.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
- [Tool Result Contract](../architecture/10-tool-result-contract.md)
