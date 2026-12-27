# ADR-026 — Contrato de seleção de Executor

**Status:** Aceita; evolução do contrato registrada em 2026-12-26  
**Data original:** 2026-12-25

## Contexto

As ADRs-009, 011 e 018 atribuem ao Decision Engine a seleção da estratégia e ao Orchestrator a coordenação. O contrato original formalizou que o Decision Engine recebe `Request` e `Context` e retorna um Executor. A evolução do reconhecimento de intenções tipadas exige transportar ao Executor os dados estruturados produzidos durante a seleção, sem modificar `Request`, introduzir estado mutável compartilhado ou fazer o Orchestrator conhecer detalhes de domínio.

## Alternativas consideradas

### 1. Armazenar a intenção em estado compartilhado do Decision Engine

Rejeitada porque criaria estado entre execuções, dificultaria concorrência e ocultaria dados necessários ao Executor.

### 2. Modificar Request para transportar dados de seleção

Rejeitada porque `Request` representa a solicitação recebida e não deve ser enriquecido com dados transitórios de decisão.

### 3. Retornar somente o Executor e compartilhar o Context por mutação

Rejeitada porque violaria a imutabilidade do Context e criaria dependência implícita entre Decision Engine e Executor.

### 4. Retornar o Executor e o Context resultante em um objeto de seleção

Adotada porque torna explícitos os dados produzidos durante a seleção e preserva os contratos independentes de Request e Context.

## Decisão

O Decision Engine expõe o contrato síncrono:

```python
@dataclass(frozen=True)
class ExecutorSelection:
    executor: Executor
    context: Context


def select_executor(
    request: Request,
    context: Context,
) -> ExecutorSelection:
    ...
```

O contrato:

- recebe `Request` e `Context` independentes;
- retorna exatamente um Executor;
- retorna o Context que deverá acompanhar a execução selecionada;
- permite retornar a mesma instância de Context quando nenhum enriquecimento for necessário;
- permite retornar um novo Context imutável quando a seleção produzir dados estruturados necessários ao Executor.

O Decision Engine não executa o Executor. A seleção permanece síncrona; a execução do Executor permanece assíncrona conforme ADR-024.

Quando necessário, o Decision Engine pode incluir no Context uma `CapabilityIntent` reconhecida por seus colaboradores, conforme ADR-018. O Orchestrator não interpreta essa intenção: apenas encaminha o Context retornado ao Executor selecionado.

O Orchestrator coordena o fluxo da seguinte forma:

```python
selection = decision_engine.select_executor(request, context)
result = await selection.executor.execute(request, selection.context)
```

Na retomada de esclarecimento, a Application Layer fornece o Executor original já resolvido e o Context preparado. O Decision Engine não é chamado novamente, conforme ADR-020.

`ExecutorSelection` não é uma variante de `Result`, não representa uma resposta e não introduz um segundo caminho de saída para esclarecimentos. A estratégia continua utilizando as variantes existentes de `Result`, inclusive `NeedsInputResult`.

## Justificativa

O objeto de seleção evita estado implícito e permite transportar dados tipados produzidos durante a identificação de intenção sem alterar o contrato geral do Executor. A imutabilidade do Context é preservada e o Orchestrator continua independente dos tipos semânticos transportados.

## Limites de responsabilidade

- Decision Engine identifica a intenção, seleciona exatamente um Executor e devolve o Context resultante da seleção.
- Reconhecedores fornecidos pela composição podem produzir intenções tipadas, mas não selecionam Executors nem executam capacidades.
- Orchestrator recebe `ExecutorSelection`, encaminha Request e o Context retornado ao Executor e aguarda sua execução.
- Executor implementa `async execute(request, context) -> Result`.
- Na retomada, Application Layer resolve a composição original e fornece Executor e Context preparados; não há nova seleção.

## Consequências

### Positivas

- Dados de seleção são transportados explicitamente, sem estado mutável compartilhado.
- Request permanece independente dos dados transitórios de decisão.
- Context continua imutável e representa o contexto da execução.
- O Decision Engine permanece responsável pela seleção, enquanto o Orchestrator permanece responsável pela coordenação.
- O contrato de execução assíncrona permanece inalterado.

### Custos e limitações

- Orchestrator e testes de integração precisam consumir `ExecutorSelection` em vez de receber diretamente um Executor.
- O Decision Engine real deverá implementar o contrato evoluído.
- A política de cardinalidade de recognizers de capacidade é complementada pela ADR-018; nenhuma capacidade é escolhida arbitrariamente.
- Esta decisão não afirma que o contrato ou o Decision Engine estejam implementados no código.

## Decisões relacionadas

- [ADR-009 — Utilizar Inteligência Artificial apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-018 — Identificação de Intenção no Decision Engine](ADR-018-intent-identification-in-decision-engine.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [Decision Engine](../architecture/04-components/06-decision-engine.md)
- [Orchestrator](../architecture/04-components/05-orchestrator.md)

## Consolidação da Sprint 4

O contrato de seleção permanece síncrono e retorna `ExecutorSelection`; não retorna `Result` diretamente. A integração do Tool Engine não altera o fluxo do Orchestrator. Para múltiplas intenções reconhecidas, o Decision Engine retorna o `AmbiguousIntentExecutor` fornecido pela Composition Root dentro de `ExecutorSelection`; esse Executor terminal produz `ControlledFailureResult(code="decision.ambiguous_intent")`. O Context retornado não contém uma das intenções ambíguas.

O estado atual de `system/src/core/application/decision_engine.py` ainda declara retorno `Executor`. A Sprint 4 deve alinhá-lo à ADR-026 e atualizar os testes afetados; essa divergência de implementação não altera a decisão aprovada.
