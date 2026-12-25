# ADR-026 — Contrato de seleção de Executor

**Status:** Aceita  
**Data:** 2026-12-25

## Contexto

As ADRs-009, 011 e 018 atribuem ao Decision Engine a seleção da estratégia e ao Orchestrator a coordenação. A documentação define que o Decision Engine recebe `Request` e `Context` e retorna um Executor selecionado, mas não formaliza o contrato de chamada entre esses componentes. A Sprint 3 precisa integrar o AI Engine ao Orchestrator sem antecipar a implementação completa da lógica de decisão.

## Alternativas consideradas

### 1. Orchestrator escolhe diretamente um Executor

Evitaria uma chamada de seleção, mas transferiria ao Orchestrator a responsabilidade do Decision Engine e contrariaria ADR-009 e ADR-011.

### 2. Implementar o Decision Engine completo nesta Sprint

Resolveria a seleção real, mas ampliaria o escopo da Sprint 3, que tem por objetivo validar o AI Engine e o provider.

### 3. Formalizar um contrato mínimo de seleção e usar um substituto de teste

Mantém a responsabilidade no Decision Engine e permite integrar o fluxo por contrato enquanto a política completa permanece fora do escopo da Sprint 3.

## Decisão

O Decision Engine expõe o contrato síncrono:

```python
def select_executor(
    request: Request,
    context: Context,
) -> Executor:
    ...
```

O contrato recebe `Request` e `Context` independentes e retorna exatamente um Executor pelo contrato geral. O Decision Engine não executa o Executor. A operação de Executor é assíncrona conforme a ADR-024; a operação de seleção permanece síncrona.

O Orchestrator depende desse contrato, chama `select_executor` durante a execução inicial e então aguarda `Executor.execute(request, context)`. O Orchestrator não escolhe ou substitui a estratégia. Na retomada de esclarecimento, a Application Layer fornece o Executor original já resolvido; o Orchestrator não chama o contrato de seleção.

Na Sprint 3, os testes de integração podem fornecer um substituto que implemente o mesmo contrato e retorne o AI Engine. Esse substituto testa a coordenação e não representa a implementação da política completa do Decision Engine. Não se introduz um registry, factory ou contrato genérico adicional.

Esta ADR aprova o contrato arquitetural e não afirma que o método ou o Decision Engine já estejam implementados.

## Justificativa

O contrato explicita a direção da responsabilidade já aprovada: seleção no Decision Engine e coordenação no Orchestrator. Um substituto de teste permite validar a integração do Executor assíncrono sem confundir teste de fluxo com a futura política de decisão. A assinatura síncrona de seleção permanece adequada porque a decisão não requer I/O assíncrono nesta definição.

## Limites de responsabilidade

- Decision Engine implementa `select_executor` e seleciona exatamente um Executor; não executa a estratégia.
- Orchestrator chama o contrato de seleção na execução inicial, aguarda o Executor e encaminha seu `Result` ao ResponseBuilder.
- Executor implementa `async execute(request, context) -> Result`.
- O substituto de Sprint 3 existe somente para representar a seleção no teste de integração enquanto a política real não estiver implementada.
- Nenhum dos contratos conhece implementação concreta do AI Engine ou do provider.

## Consequências

### Positivas

- O ponto de integração entre Orchestrator e Decision Engine é explícito e testável.
- A Sprint 3 pode demonstrar o fluxo sem antecipar a política completa de decisão.
- A seleção e a execução permanecem separadas; o contrato assíncrono de Executor não torna o Decision Engine assíncrono.

### Custos e limitações

- O Decision Engine real deverá implementar esse contrato quando entrar no escopo de sua Sprint.
- A assinatura estabelece entradas e retorno, mas não define critérios ou política de seleção; esses detalhes continuam pertencendo ao Decision Engine.

## Decisões relacionadas

- [ADR-009 — Utilizar Inteligência Artificial apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-018 — Identificação de Intenção no Decision Engine](ADR-018-intent-identification-in-decision-engine.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [Decision Engine](../architecture/04-components/06-decision-engine.md)
- [Orchestrator](../architecture/04-components/05-orchestrator.md)
