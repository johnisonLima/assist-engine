# ADR-024 — Modelo de execução assíncrona do Core

**Status:** Aceita  
**Data:** 2026-12-25

## Contexto

A ADR-023 definiu `Executor.execute(request, context) -> Result` como operação síncrona. A Sprint 3 requer que `IAIProvider.generate` e o Adapter OpenAI usem I/O assíncrono. Um Executor síncrono não pode aguardar essa operação de forma natural sem bloquear o fluxo ou introduzir uma ponte de execução que ocultaria o modelo real da dependência.

O Orchestrator coordena a invocação do Executor e precisa aguardar seu resultado. Ao mesmo tempo, ContextBuilder, Pipeline, Decision Engine e ResponseBuilder realizam responsabilidades síncronas e não precisam ser convertidos apenas por participarem do fluxo.

## Alternativas consideradas

### 1. Manter Executor síncrono e usar um provider síncrono

Evitaria alterar o contrato geral, mas não atenderia ao requisito aprovado de usar a interface assíncrona do SDK OpenAI.

### 2. Manter Executor síncrono e adaptar a chamada assíncrona por bloqueio ou loop auxiliar

Preservaria superficialmente o contrato, mas esconderia I/O assíncrono atrás de uma chamada síncrona, poderia bloquear o loop da aplicação e criaria complexidade de composição e ciclo de vida.

### 3. Tornar assíncronos Executor e Orchestrator

Permite que o modelo assíncrono atravesse a fronteira até o componente que coordena a execução, mantendo as etapas que não realizam I/O assíncrono síncronas.

## Decisão

O contrato geral de Executor é assíncrono:

```python
async def execute(
    request: Request,
    context: Context,
) -> Result:
    ...
```

O Orchestrator coordena a execução de forma assíncrona e aguarda a execução do Executor antes de encaminhar `Result` ao ResponseBuilder. Os nomes e responsabilidades existentes são preservados; esta decisão não introduz APIs adicionais.

O chamador do método `process` do Orchestrator deve aguardar essa operação. A função da Application Layer que invoca o Orchestrator deve, portanto, fornecer uma fronteira assíncrona nesse ponto; suas demais operações não se tornam assíncronas por esta decisão.

O `IAIProvider.generate` também é assíncrono. O AI Engine implementa Executor assíncrono e aguarda o provider.

ContextBuilder, Decision Engine, Pipeline, PipelineSteps e ResponseBuilder permanecem síncronos. O Orchestrator chama as operações síncronas normalmente e aguarda somente as operações assíncronas. A ordem de execução continua sequencial.

Async não implica concorrência, paralelismo, execução simultânea de Executors ou paralelização do Pipeline.

## Justificativa

O contrato assíncrono no Executor e no Orchestrator mantém explícito o modelo de I/O do provider até o limite que coordena a execução. Isso evita bloqueio implícito e evita adaptadores de sincronização que dificultariam compreender e testar o fluxo. Manter síncronos os componentes sem necessidade de I/O assíncrono limita a mudança ao que a dependência exige.

## Limites de responsabilidade

- O Decision Engine continua selecionando exatamente uma estratégia e permanece síncrono.
- O Orchestrator coordena o fluxo e aguarda o Executor; não seleciona estratégia nem conhece provider concreto.
- O Executor selecionado implementa a operação assíncrona e retorna `Result`.
- O AI Engine aguarda `IAIProvider`; o Adapter implementa a porta assíncrona e trata I/O com o provider externo.
- ResponseBuilder recebe `Result` e constrói `Response` de forma síncrona.
- Pipeline e seus Steps continuam sequenciais e síncronos.

## Consequências

### Positivas

- A assinatura do Executor acomoda operações externas assíncronas sem bloqueio oculto.
- O Orchestrator expressa explicitamente que aguarda a estratégia selecionada.
- Componentes sem I/O assíncrono não recebem complexidade adicional.
- A execução continua sequencial, preservando a ordem e sem introduzir concorrência.

### Custos e limitações

- Implementações e chamadores de Executor e Orchestrator deverão usar `await` e ambientes de execução assíncronos.
- O ponto da Application Layer que invoca o Orchestrator também deverá aguardar `process`; isso não torna síncronos ou assíncronos os demais componentes por si só.
- Estratégias atuais e futuras devem implementar o contrato assíncrono mesmo quando sua lógica interna for síncrona; a decisão não exige que cada operação interna se torne assíncrona.
- Testes e integrações precisarão executar e aguardar a fronteira assíncrona.
- A ADR-023 permanece vigente para `Result`, ResponseBuilder e Response. Sua assinatura síncrona de Executor foi substituída por esta decisão.

## Relação com ADR-023

Esta ADR evolui somente a assinatura do Executor registrada na [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md). As decisões da ADR-023 sobre variantes de `Result`, ResponseBuilder, `Response` e a fronteira com Adapter permanecem vigentes. A ADR-023 deve ser lida com esta evolução explícita; seu histórico não é apagado.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-004 — Abstração de Provedores de Inteligência Artificial](ADR-004-ai-provider.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-021 — Propriedade dos contratos do AI Provider](ADR-021-ai-provider-contract-ownership.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-026 — Contrato de seleção de Executor](ADR-026-executor-selection-contract.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
