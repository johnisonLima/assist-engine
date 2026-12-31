# Pipeline

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor             |
| ------------- | ----------------- |
| Categoria     | Infraestrutura    |
| Tipo          | Componente        |
| Estado        | Estável           |
| Introduzido   | Architecture v1.0 |
| Depende de    | Contratos de Context e PipelineStep |
| Utilizado por | Orchestrator      |

---

# 1. Objetivo

O Pipeline executa uma sequência ordenada de etapas técnicas sobre `Context`, sob coordenação do Orchestrator.

Conforme as [ADRs 008](../../adr/ADR-008-pipeline-steps.md), [012](../../adr/ADR-012-context-as-execution-context.md), [022](../../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md) e [024](../../adr/ADR-024-async-core-execution.md), cada PipelineStep usa `async execute(context: Context) -> Context`, recebe um Context imutável e o Pipeline aguarda e propaga o Context retornado. A coordenação pelo Orchestrator não cria dependência do Pipeline em relação a ele.

As etapas podem enriquecer, validar ou complementar as informações transitórias de execução transportadas pelo `Context`. Cada etapa recebe `Context` e devolve uma nova instância ou a mesma instância quando não houver alterações.

O Pipeline não interpreta mensagens, não toma decisões e não executa regras de negócio.

O Pipeline não recebe nem modifica `Request` como objeto de processamento de suas etapas. O Orchestrator coordena o Pipeline; o Pipeline não depende do Orchestrator.

---

# 2. Papel na Arquitetura

O Orchestrator coordena a execução do Pipeline no fluxo do Core. O Pipeline executa suas etapas técnicas de forma assíncrona e estritamente sequencial sobre `Context` e não depende do Orchestrator.

```mermaid
flowchart LR

Orchestrator
--> Pipeline
--> PipelineSteps
```

Essa relação representa coordenação arquitetural: não estabelece uma dependência do Pipeline em relação ao Orchestrator nem uma chamada direta do Adapter ao Pipeline.

---

# 3. Responsabilidades

Compete exclusivamente ao Pipeline:

* executar etapas técnicas assíncronas sequencialmente, aguardando cada etapa antes de iniciar a seguinte;
* propagar o `Context` retornado por cada etapa para a etapa seguinte;
* enriquecer informações transitórias de execução quando necessário;
* validar informações técnicas necessárias ao processamento;
* inicializar recursos técnicos utilizados pelo Core.

O Pipeline não altera o fluxo arquitetural nem interfere na estratégia de execução.

---

# 4. Fora do Escopo

O Pipeline nunca deve:

* interpretar linguagem natural;
* identificar intenções;
* decidir qual estratégia será utilizada;
* executar regras de negócio;
* consultar modelos de Inteligência Artificial;
* executar ferramentas;
* acessar módulos de domínio;
* construir respostas.

Sempre que alguma dessas necessidades surgir, a responsabilidade pertence ao Core.

---

# 5. Entradas

O Pipeline recebe o `Context` inicial construído a partir de informações explicitamente fornecidas no fluxo coordenado pelo Orchestrator. Cada `PipelineStep` recebe `Context`; não recebe `Request` como objeto a ser processado ou enriquecido.

`Request` e `Context` são argumentos independentes. A normalização da mensagem e as informações do canal pertencem às responsabilidades de entrada e do Adapter Layer, não ao objeto processado pelos PipelineSteps.

---

# 6. Saídas

Ao finalizar, o Pipeline devolve ao Orchestrator o `Context` final produzido pela sequência de etapas assíncronas aguardadas. O contrato geral mantém `Request` e `Context` como argumentos independentes; as etapas do Pipeline não alteram `Request`.

---

# 7. Funcionamento com PipelineSteps

`Pipeline.execute` aguarda cada `PipelineStep` sequencialmente. Captura exceções inesperadas lançadas por uma etapa, registra a falha e lança `PipelineStepError`, preservando a exceção original em `__cause__`. A execução das etapas seguintes é interrompida. Esse wrapping acrescenta contexto sobre a etapa que falhou; não representa recuperação nem tratamento da falha. Essa regra é específica do Pipeline e não deve ser generalizada para outros componentes. Se o logging falhar, isso não deve mascarar a exceção original nem interromper sua propagação.

O Pipeline é composto por uma sequência ordenada de `PipelineStep` independentes. Cada `PipelineStep` executa uma responsabilidade técnica e retorna o `Context` que será recebido pela etapa seguinte.

O Pipeline controla a ordem de execução e a propagação do `Context`. Cada etapa é aguardada antes do início da seguinte; não utiliza `asyncio.gather` nem paralelismo implícito.

O diagrama abaixo representa conceitualmente a construção separada do `Request` e do `Context` inicial e o processamento deste último pelo Pipeline. A Application Layer prepara o `Request` e inicia o fluxo pelo Orchestrator. Sob sua coordenação, o ContextBuilder produz o `Context` inicial e o Pipeline o processa. O Pipeline executa seus PipelineSteps e devolve o Context final ao Orchestrator. A coordenação não exige dependência direta obrigatória entre todos os componentes. O diagrama descreve a arquitetura aprovada, não uma integração já implementada.

```mermaid
flowchart LR

ApplicationLayer[Application Layer] -->|prepara e encaminha| Request[Request]
ApplicationLayer -->|inicia o fluxo| Orchestrator
Orchestrator -. coordena .-> ContextBuilder[ContextBuilder]
ContextBuilder -->|constrói| InitialContext[Context inicial]
Request -->|argumento independente| Orchestrator
InitialContext -->|Context inicial| Orchestrator
Orchestrator -->|coordena Pipeline sobre Context inicial| Pipeline
Pipeline -->|await sequencial| PipelineSteps[PipelineSteps]
PipelineSteps -->|enriquecem| FinalContext[Context final]
FinalContext -->|devolvido ao| Pipeline
Pipeline -->|devolve| Orchestrator
```

O fluxo completo continua documentado em [`../03-request-flow.md`](../03-request-flow.md).

```mermaid
flowchart LR

InitialContext[Context inicial]
--> Step1[PipelineStep 1]
--> Context1[Context retornado]
--> Step2[PipelineStep 2]
--> Context2[Context retornado]
--> StepN[PipelineStep N]
--> FinalContext[Context final]
```

As etapas não conhecem umas às outras.

Cada etapa assíncrona recebe uma instância imutável de `Context` e retorna uma nova instância quando a enriquece, ou a mesma instância quando não há modificações. O Pipeline encaminha o Context retornado à etapa seguinte. Este diagrama descreve a propagação interna de Context, não uma integração ponta a ponta implementada.

Essa organização favorece modularidade, reutilização e facilidade de manutenção.

---

# 8. Possíveis PipelineSteps

A arquitetura não define quais etapas devem existir.

Cada aplicação pode compor seu próprio Pipeline com as etapas técnicas necessárias.

Entre as etapas previstas estão:

* autenticação;
* autorização;
* identificação da conversa;
* recuperação de memória por meio de um PipelineStep especializado, conforme a [ADR-019 — Memory Retrieval as Pipeline Step](../../adr/ADR-019-memory-retrieval-as-pipeline-step.md);
* enriquecimento do contexto com informações técnicas;
* correlação da requisição;
* logging;
* métricas;
* observabilidade;
* validações técnicas;
* inicialização de serviços;
* carregamento de configurações.

Novas etapas podem ser adicionadas sem alterar o restante da arquitetura.

---

# 9. Princípio da Composição

O Pipeline é um componente composto.

Sua responsabilidade consiste em coordenar uma sequência de pequenas etapas independentes.

O ContextBuilder constrói o `Context` inicial fora do Pipeline e sob coordenação do Orchestrator. O Orchestrator coordena o Pipeline sobre esse contexto; seus PipelineSteps podem enriquecê-lo, e o Pipeline devolve o `Context` final ao Orchestrator. Essa coordenação não torna o Pipeline dependente do Orchestrator.

```mermaid
flowchart LR

ContextBuilder[ContextBuilder, fora do Pipeline]
--> InitialContext[Context inicial]

subgraph Pipeline
    Authentication[PipelineStep]
    Authentication --> MemoryStep[PipelineStep especializado de recuperação de memória]
    MemoryStep --> Logging[PipelineStep]
    Logging --> Metrics[PipelineStep]
    Metrics --> Validation[PipelineStep]
end

InitialContext --> Authentication
Validation --> FinalContext[Context final]
```

Cada `PipelineStep` deve possuir responsabilidade única e ser reutilizável sempre que possível.

Essa organização evita a criação de componentes monolíticos e facilita a evolução incremental do sistema.

---

# 10. Dependências Permitidas

O Pipeline pode conhecer:

* modelos internos do Assist Engine;
* contratos das etapas do Pipeline;
* serviços de infraestrutura;
* componentes necessários para preparação técnica do `Context`.

Todas essas dependências existem exclusivamente para preparar o processamento.

---

# 11. Dependências Proibidas

O Pipeline nunca deve conhecer diretamente:

* Decision Engine;
* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules;
* políticas de decisão;
* regras de domínio;
* lógica de atendimento.

Essas responsabilidades pertencem exclusivamente ao Core.

---

# 12. Ciclo de Vida

O Pipeline participa da execução sequencial de etapas técnicas sobre `Context`, coordenado pelo Orchestrator.

```mermaid
sequenceDiagram

participant Orchestrator
participant Pipeline
participant PipelineStep

Orchestrator->>Pipeline: await execute(Context inicial)

loop Etapas sequenciais
    Pipeline->>PipelineStep: await execute(Context atual)
    PipelineStep-->>Pipeline: Context retornado
end

Pipeline-->>Orchestrator: Context final
```

O diagrama representa a coordenação arquitetural e a propagação de `Context`; não afirma que essa integração esteja implementada.

---

# 13. Regras Arquiteturais

O Pipeline deve obedecer às seguintes regras:

* executar etapas sempre na ordem definida;
* cada etapa deve possuir responsabilidade única;
* etapas devem ser independentes entre si;
* nenhuma etapa deve alterar o fluxo arquitetural;
* nenhuma etapa pode tomar decisões de negócio;
* nenhuma etapa pode escolher estratégias de execução;
* todas as etapas devem ser determinísticas e reproduzíveis.

Essas regras preservam a simplicidade e previsibilidade do Pipeline.

---

# 14. Relação com os Demais Componentes

O Pipeline atua como a ponte entre a infraestrutura e o Core.

O Orchestrator coordena o Pipeline, que executa etapas técnicas sobre `Context` e devolve o contexto resultante. O Pipeline não recebe nem transforma `Request`.

Seu papel termina exatamente nesse ponto.

A partir daí, todas as decisões passam a ser responsabilidade do Core.

---

# 15. Possíveis Evoluções

A arquitetura permite diversas evoluções para o Pipeline sem alterar seus princípios.

Entre elas:

* composição dinâmica de etapas;
* habilitação ou desabilitação de etapas por configuração;
* execução condicional de etapas técnicas;
* monitoramento individual das etapas;
* métricas de desempenho;
* cache de contexto;
* mecanismos de recuperação em caso de falha.

Essas evoluções permanecem restritas à execução e composição das etapas técnicas do Pipeline.

---

# 16. Considerações Finais

O Pipeline executa etapas técnicas sequenciais e propaga o `Context` retornado até devolvê-lo ao Orchestrator.

Ao concentrar exclusivamente responsabilidades técnicas sobre `Context`, preserva a separação entre infraestrutura e lógica arquitetural, mantendo o Assist Engine modular, previsível e de fácil evolução.

Sua existência permite que novas funcionalidades de infraestrutura sejam incorporadas ao sistema sem impactar o fluxo principal nem as decisões tomadas pelo Core.
