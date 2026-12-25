# ADR-019 — Memory Retrieval as Pipeline Step

**Status:** Aceita
**Data:** 2026-12-05

## Contexto

A ADR-005 estabelece uma abstração de provedores de memória, e a ADR-012 distingue a memória conversacional do `Context` de execução. A documentação atual define o `ContextBuilder` como responsável pela construção do contexto inicial e o Pipeline como executor sequencial de `PipelineSteps` sobre `Context`, mas não determina onde ocorre a recuperação de memória nem como as informações recuperadas chegam ao contexto da execução.

É necessário estabelecer essa responsabilidade sem transferir a recuperação ao Orchestrator ou ao Decision Engine, sem atribuí-la ao `ContextBuilder` e sem alterar o contrato existente do Memory Provider.

## Alternativas consideradas

**1. Atribuir a recuperação ao Decision Engine**

Essa alternativa não foi adotada porque o Decision Engine identifica a intenção e seleciona exatamente uma estratégia de execução e o Executor correspondente. A recuperação de memória não constitui uma estratégia de execução e não deve ser incorporada à responsabilidade de seleção.

**2. Atribuir a recuperação ao ContextBuilder**

Essa alternativa não foi adotada porque o `ContextBuilder` constrói o `Context` inicial a partir de informações explicitamente fornecidas e não consulta diretamente serviços externos.

**3. Executar a recuperação por meio de um PipelineStep especializado**

Essa alternativa mantém a recuperação entre os passos de preparação e enriquecimento do `Context`, usando a abstração do Memory Provider e preservando a coordenação do fluxo pelo Orchestrator.

## Decisão

A recuperação de memória será responsabilidade do Pipeline e ocorrerá por meio de um `PipelineStep` especializado.

O fluxo arquitetural é:

1. A Application Layer prepara o `Request` e inicia o fluxo pelo Orchestrator. Como parte desse fluxo coordenado, o ContextBuilder constrói o `Context` inicial, mantendo as duas estruturas separadas. A coordenação pelo Orchestrator ocorre no âmbito do fluxo da Application Layer e não estabelece uma dependência direta obrigatória entre todos os componentes, conforme a [ADR-022](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md).
2. O Orchestrator coordena a execução do Pipeline sobre o `Context` inicial.
3. Um `PipelineStep` especializado solicita ao Memory Provider a recuperação das informações necessárias.
4. As informações recuperadas são incorporadas ao `Context`, respeitando seu contrato imutável.
5. O Pipeline devolve ao Orchestrator o `Context` enriquecido.
6. O Decision Engine identifica a intenção, avalia as estratégias e seleciona exatamente um Executor, conforme a ADR-018.

O Memory Provider permanece como abstração de acesso à memória, conforme a ADR-005. A configuração da aplicação ou a camada de composição continua responsável por selecionar o provedor; o Core não depende de uma tecnologia concreta.

## Limites de responsabilidade

- **Application Layer:** prepara o `Request` e inicia o fluxo de processamento; o ContextBuilder participa da construção do `Context` inicial sob coordenação do Orchestrator, conforme a ADR-022.
- **ContextBuilder:** constrói o `Context` inicial a partir de informações explicitamente fornecidas; não consulta Memory, RAG ou outros serviços externos.
- **Pipeline:** executa os passos de preparação e enriquecimento do `Context`, incluindo o `PipelineStep` especializado de recuperação de memória.
- **Memory Provider:** abstrai o acesso à memória persistente, nos termos da ADR-005.
- **Orchestrator:** coordena o fluxo que inclui ContextBuilder e Pipeline, além do processamento subsequente, conforme a ADR-022; não decide nem realiza a recuperação de memória.
- **Decision Engine:** identifica a intenção e seleciona a estratégia de execução e seu Executor; não realiza a recuperação de memória.
- **Context:** representa o contexto transitório e imutável de uma execução. Não é memória persistente nem histórico de conversação.

O `Request` permanece separado do `Context` e não é transformado pelo Pipeline. Esta decisão não altera o contrato geral de `Executor`.

## Pontos não definidos

Esta decisão não define:

- quando a memória deve ser consultada;
- quais condições determinam a necessidade de recuperação;
- quais informações devem ser recuperadas;
- como a relevância das informações será avaliada;
- como será definida a quantidade de informações recuperadas;
- detalhes de implementação do `PipelineStep`;
- novos contratos ou alterações no contrato existente do Memory Provider.

Esses pontos poderão ser definidos posteriormente, conforme as necessidades de implementação, sem alterar as responsabilidades estabelecidas nesta ADR.

## RAG

RAG permanece uma capacidade futura, conforme registrado na ADR-012. Esta decisão não define a relação entre RAG e Memory Provider, não cria um contrato `IRagProvider` e não estabelece RAG como estratégia selecionável pelo Decision Engine.

## Consequências

### Positivas

- A recuperação de memória ocorre em um ponto definido do fluxo de preparação do `Context`.
- O Memory Provider permanece substituível por meio da abstração aprovada na ADR-005.
- ContextBuilder, Pipeline, Orchestrator, Decision Engine e Memory Provider mantêm responsabilidades distintas.
- O `Context` pode transportar informações recuperadas sem assumir a persistência da memória ou do histórico conversacional.

### Limitações

- As condições e os critérios concretos para recuperar memória permanecem pendentes.
- Esta decisão arquitetural não afirma que o `PipelineStep` ou a integração com Memory estejam implementados.

## Decisões relacionadas

- [ADR-005 — Abstração de Provedores de Memória](ADR-005-memory-abstraction.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-014 — Interaction Lifecycle](ADR-014-interaction-lifecycle.md)
- [ADR-018 — Identificação de Intenção no Decision Engine](ADR-018-intent-identification-in-decision-engine.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [Pipeline](../architecture/04-components/04-pipeline.md)
- [Orchestrator](../architecture/04-components/05-orchestrator.md)
- [Decision Engine](../architecture/04-components/06-decision-engine.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
