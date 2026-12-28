# ADR-024 — Modelo de execução assíncrona do Core

**Status:** Aceita  
**Data:** 2026-12-25

## Contexto

A ADR-023 definiu `Executor.execute(request, context) -> Result` como operação síncrona. A Sprint 3 requer que `IAIProvider.generate` e o Adapter OpenAI usem I/O assíncrono. Um Executor síncrono não pode aguardar essa operação de forma natural sem bloquear o fluxo ou introduzir uma ponte de execução que ocultaria o modelo real da dependência.

O Orchestrator coordena a invocação do Executor e precisa aguardar seu resultado. A Sprint 5 introduz também acesso assíncrono ao Memory Provider dentro do Pipeline, cujo contrato exige recuperação por PipelineStep conforme ADR-019.

## Alternativas consideradas

### 1. Manter Executor síncrono e usar um provider síncrono

Evitaria alterar o contrato geral, mas não atenderia ao requisito aprovado de usar a interface assíncrona do SDK OpenAI.

### 2. Manter Executor síncrono e adaptar a chamada assíncrona por bloqueio ou loop auxiliar

Preservaria superficialmente o contrato, mas esconderia I/O assíncrono atrás de uma chamada síncrona, poderia bloquear o loop da aplicação e criaria complexidade de composição e ciclo de vida.

### 3. Tornar assíncronos Executor, Orchestrator e Pipeline

Permite que operações de I/O assíncronas atravessem suas fronteiras naturais, mantendo síncronos os componentes cuja responsabilidade não exige I/O assíncrono.

## Decisão

O contrato geral de Executor é assíncrono:

```python
async def execute(
    request: Request,
    context: Context,
) -> Result:
    ...
```

O Orchestrator coordena a execução de forma assíncrona e aguarda a execução do Executor antes de encaminhar `Result` ao ResponseBuilder. O chamador do método `process` deve aguardar essa operação.

O `IAIProvider.generate` também é assíncrono. As operações de I/O da porta `IMemoryProvider` são assíncronas.

O Pipeline e seus PipelineSteps são assíncronos:

```python
async def execute(context: Context) -> Context:
    ...
```

O contrato aplica-se tanto a `PipelineStep.execute` quanto a `Pipeline.execute`. Ambos recebem/propagam somente `Context`, conforme ADR-008. O Pipeline aguarda cada Step antes de iniciar o próximo e encaminha o Context retornado à etapa seguinte. A execução é estritamente sequencial; não se usa `asyncio.gather` nem paralelismo implícito.

ContextBuilder, Decision Engine e ResponseBuilder permanecem síncronos. O Orchestrator chama essas operações normalmente e aguarda somente Pipeline, Executor e Recorder quando aplicável.

Async não implica concorrência, paralelismo, execução simultânea de Executors ou paralelização do Pipeline. A execução sequencial do Pipeline não estabelece, por si só, ordenação entre requisições distintas para a mesma conversa.

## Justificativa

O contrato assíncrono no Executor e no Orchestrator mantém explícito o modelo de I/O do provider até o limite que coordena a execução. Tornar Pipeline e PipelineSteps assíncronos permite que o Step de recuperação aguarde o Memory Provider sem bloquear o event loop ou criar uma ponte artificial. Manter síncronos ContextBuilder, Decision Engine e ResponseBuilder limita a mudança aos componentes que precisam aguardar I/O assíncrono.

## Limites de responsabilidade

- O Decision Engine continua selecionando exatamente uma estratégia e permanece síncrono.
- O Orchestrator coordena o fluxo e aguarda Pipeline e Executor; não seleciona estratégia nem conhece providers concretos.
- O Pipeline executa Steps sequencialmente, sem conhecer o Orchestrator.
- Cada PipelineStep recebe somente Context, executa uma responsabilidade técnica e retorna Context.
- O Executor selecionado implementa a operação assíncrona e retorna `Result`.
- O AI Engine aguarda `IAIProvider`; o Adapter implementa a porta assíncrona e trata I/O com o provider externo.
- O MemoryRetrievalStep pode aguardar `IMemoryProvider`, encapsulando falhas conhecidas conforme ADR-027.
- ResponseBuilder recebe `Result` e constrói `Response` de forma síncrona.

## Consequências

### Positivas

- Operações de I/O assíncronas podem ser aguardadas sem bloqueio oculto.
- Orchestrator e Pipeline expressam explicitamente suas fronteiras assíncronas.
- Componentes sem I/O assíncrono não recebem complexidade adicional.
- A execução interna do Pipeline continua sequencial e previsível, sem paralelismo implícito.

### Custos e limitações

- Implementações e chamadores de Executor, Orchestrator, Pipeline e PipelineSteps deverão usar `await` em suas fronteiras assíncronas.
- Estratégias atuais e futuras devem implementar Executor assíncrono mesmo quando sua lógica interna for síncrona.
- Testes e integrações precisarão executar e aguardar a fronteira assíncrona.
- A conversão do Pipeline exige atualizar Steps, composição, testes, logging e tratamento de exceções.
- O modelo não garante ordenação de requisições concorrentes da mesma conversa; a política da Sprint 5 é definida na ADR-027.

## Relação com ADR-023

Esta ADR evolui a assinatura de Executor registrada na [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md) e complementa a sincronidade do Pipeline anteriormente descrita. As decisões da ADR-023 sobre variantes de `Result`, ResponseBuilder, `Response` e a fronteira com Adapter permanecem vigentes. O histórico da ADR-023 não é apagado.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-004 — Abstração de Provedores de Inteligência Artificial](ADR-004-ai-provider.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-019 — Memory Retrieval as Pipeline Step](ADR-019-memory-retrieval-as-pipeline-step.md)
- [ADR-021 — Propriedade dos contratos do AI Provider](ADR-021-ai-provider-contract-ownership.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-026 — Contrato de seleção de Executor](ADR-026-executor-selection-contract.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
