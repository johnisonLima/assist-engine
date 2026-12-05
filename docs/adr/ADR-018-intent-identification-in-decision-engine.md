# ADR-018 — Identificação de Intenção no Decision Engine

- **Status:** Aceita
- **Data:** 2026-12-05

## Contexto

A seção 7.7 de [Assist Engine Architecture v1.0](../architecture/02-architecture-v1.md) descreve um `Intent Engine` responsável por identificar a intenção da solicitação e auxiliar o Decision Engine na escolha da estratégia. A documentação atual define o Decision Engine como responsável por analisar as informações disponíveis e selecionar exatamente um Executor, mas não formaliza um componente `Intent Engine` independente em seus contratos, dependências ou catálogo de componentes.

É necessário esclarecer se a identificação de intenção constitui um componente separado ou uma responsabilidade interna do componente que seleciona a estratégia. A decisão deve preservar a seleção por `Executor`, a coordenação do Orchestrator por contratos e o princípio de utilizar mecanismos determinísticos sempre que forem suficientes.

## Alternativas consideradas

**1. Manter o Intent Engine como componente independente**

Essa opção preservaria o componente descrito na arquitetura v1.0. Não foi adotada porque a identificação de intenção serve à avaliação e seleção da estratégia, responsabilidade já atribuída ao Decision Engine; um componente separado dividiria essa atividade sem uma necessidade arquitetural estabelecida.

**2. Incorporar a identificação de intenção ao Decision Engine**

Essa opção mantém no Decision Engine a análise necessária à escolha da estratégia e do Executor correspondente, sem introduzir um componente independente para essa capacidade.

**3. Exigir Inteligência Artificial para identificar intenções**

Essa opção não foi adotada porque a identificação pode utilizar mecanismos determinísticos quando suficientes, respeitando o princípio de IA como último recurso definido na ADR-009.

## Decisão

A identificação da intenção da solicitação é uma responsabilidade interna do Decision Engine. O `Intent Engine` não será um componente independente da arquitetura.

O Decision Engine é responsável por:

- identificar a intenção da solicitação;
- analisar as informações disponíveis;
- avaliar as estratégias de execução possíveis;
- selecionar exatamente uma estratégia de execução e o Executor correspondente.

A identificação de intenção poderá utilizar mecanismos determinísticos, classificadores ou modelos de Inteligência Artificial, conforme a necessidade. A utilização de IA não é obrigatória; mecanismos determinísticos devem ser utilizados sempre que forem suficientes.

Após a seleção, a execução permanece sob responsabilidade do Executor correspondente. A decisão não altera o contrato geral de `Executor` nem atribui a identificação de intenção ou a seleção da estratégia ao Orchestrator ou ao Pipeline.

## Justificativa

A identificação de intenção fornece informação para determinar qual estratégia atende à solicitação. Mantê-la dentro do Decision Engine concentra a análise e a seleção no componente que já possui essa responsabilidade e preserva um único ponto arquitetural de seleção de estratégia.

A decisão também mantém a flexibilidade de escolher o mecanismo de identificação adequado ao caso, sem tornar a utilização de Inteligência Artificial obrigatória e sem alterar a responsabilidade de execução dos Executors.

## Limites de responsabilidade

- **Decision Engine:** identifica a intenção e seleciona a estratégia de execução e seu Executor.
- **Orchestrator:** coordena o fluxo de execução; não identifica intenções nem seleciona estratégias.
- **Pipeline:** executa os PipelineSteps; não identifica intenções nem seleciona estratégias.
- **Adapter:** adapta a comunicação do canal ao contrato interno; não identifica intenções.
- **Executor correspondente:** executa a estratégia selecionada.

Esses limites não introduzem novos contratos, dependências ou responsabilidades para os componentes.

## Consequências

### Positivas

- A identificação de intenção e a seleção de estratégia permanecem na responsabilidade do Decision Engine.
- Não há um componente independente `Intent Engine` entre a identificação de intenção e a seleção da estratégia.
- A arquitetura mantém a seleção do Executor e a execução da estratégia como responsabilidades distintas.
- A identificação pode usar mecanismos determinísticos ou, quando necessário, classificadores e modelos de IA.
- Orchestrator, Pipeline e Adapter preservam seus limites de responsabilidade.

### Custos e limitações

- O Decision Engine passa a incluir explicitamente a identificação de intenção entre as informações consideradas na seleção.
- Os mecanismos concretos de identificação não são determinados por esta decisão.

Esta ADR registra uma decisão arquitetural e não afirma que a identificação de intenção ou sua integração ao Decision Engine estejam implementadas.

## Decisões relacionadas

- [ADR-009 — Utilizar Inteligência Artificial apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-015 — Business Modules como estratégias de execução](ADR-015-business-modules-as-executors.md)
- [Decision Engine](../architecture/04-components/06-decision-engine.md)
- [Assist Engine Architecture v1.0](../architecture/02-architecture-v1.md)
