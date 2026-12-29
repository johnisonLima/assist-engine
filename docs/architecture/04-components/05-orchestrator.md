# Orchestrator

**Versão:** 1.0

**Status da especificação arquitetural:** Estável

---

# Resumo

| Item          | Valor                                       |
| ------------- | ------------------------------------------- |
| Categoria     | Core                                        |
| Tipo          | Componente                                  |
| Estado da especificação | Estável                            |
| Introduzido   | Architecture v1.0                           |
| Coordena      | ContextBuilder, Pipeline, Executor/processamento, Response Builder |
| Contratos necessários | Pipeline, Decision Engine, Executor, Response Builder, IMemoryRecorder |

---

O status estável refere-se à especificação arquitetural deste componente. A implementação atual cobre a execução inicial por contratos, incluindo a gravação conversacional; a retomada de esclarecimento e a observabilidade ainda não estão implementadas.

Conforme a [ADR-024](../../adr/ADR-024-async-core-execution.md), a coordenação do Orchestrator é assíncrona para aguardar o Executor. ContextBuilder, Decision Engine e ResponseBuilder permanecem síncronos. Pipeline, Executor e Recorder são aguardados pelo Orchestrator; a execução continua sequencial e não introduz paralelismo.

# 1. Objetivo

A responsabilidade de coordenação do Orchestrator, incluindo ContextBuilder, Pipeline, Executor/processamento e ResponseBuilder, está formalizada na [ADR-022](../../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md).

O Orchestrator é o componente responsável por coordenar o fluxo de processamento de uma requisição dentro do Assist Engine.

Sua responsabilidade consiste em controlar a sequência de execução dos componentes do Core, garantindo que cada etapa seja executada na ordem correta e que o resultado final seja encaminhado ao Response Builder.

O Orchestrator não interpreta mensagens, não aplica regras de negócio e não escolhe estratégias de execução.

Sua única responsabilidade é coordenar o fluxo arquitetural.

A coordenação admite dois modos: a execução inicial, em que o Orchestrator coordena o Pipeline e solicita a estratégia ao Decision Engine; e a retomada de esclarecimento, em que recebe da Application Layer o Executor já resolvido e o `Context` preparado, sem executar Pipeline nem Decision Engine.

---

# 2. Papel na Arquitetura

O Orchestrator representa o ponto central de coordenação do Core.

```mermaid
flowchart LR

Orchestrator --> Pipeline

Orchestrator --> DecisionEngine

DecisionEngine --> Executor

Executor --> Orchestrator

Orchestrator --> ResponseBuilder
```

Toda requisição que entra no Core passa obrigatoriamente pelo Orchestrator.

---

# 3. Responsabilidades

Compete exclusivamente ao Orchestrator:

* iniciar o processamento interno da requisição;
* coordenar a construção do `Context` inicial pelo ContextBuilder;
* coordenar a sequência de execução do Core;
* coordenar e aguardar a execução assíncrona sequencial do Pipeline sobre o `Context` inicial;
* solicitar ao Decision Engine a estratégia de execução na execução inicial;
* receber `ExecutorSelection` pelo contrato síncrono `select_executor(request, context) -> ExecutorSelection`;
* encaminhar a requisição ao executor escolhido;
* aguardar a execução assíncrona e receber o resultado produzido;
* encaminhar o `Result` à observabilidade e ao Response Builder;
* após a Response ser construída, coordenar a gravação conversacional por `IMemoryRecorder`, encaminhando `ConversationId`, Request e Result original sem interpretar suas variantes;
* finalizar o fluxo da requisição;
* no modo de retomada, receber o Executor já resolvido e o `Context` preparado e coordenar sua execução sem nova seleção de estratégia.

O método `process` é assíncrono e recebe `Request` e `ConversationId | None` como argumentos separados. Constrói o Context inicial com ContextBuilder, aguarda `Pipeline.execute(context)` (que aguarda cada Step em sequência), solicita sincronamente `ExecutorSelection` e aguarda `selection.executor.execute(request, selection.context)`. Em seguida chama sincronamente o ResponseBuilder e, quando `ConversationId` existe, aguarda `IMemoryRecorder.record(conversation_id, request, result)` antes de retornar a Response. Ele nunca executa lógica de negócio nem interpreta as variantes de `Result`. A execução permanece sequencial.

Como a gravação é aguardada, um armazenamento bloqueado atrasa a entrega da Response, e um cancelamento ou uma exceção inesperada nesse intervalo impede que ela chegue ao chamador. `MemoryProviderError` não tem esse efeito. Os detalhes e as decisões pendentes estão em [S5-06](../../sprints/sprint-05-memory-provider.md#s5-06), [S5-07](../../sprints/sprint-05-memory-provider.md#s5-07) e [S5-08](../../sprints/sprint-05-memory-provider.md#s5-08).

```python
async def process(request: Request, conversation_id: ConversationId | None = None) -> Response:
    ...
```

---

# 4. Fora do Escopo

O Orchestrator nunca deve:

* interpretar linguagem natural;
* identificar intenções;
* selecionar estratégias de execução;
* executar regras determinísticas;
* chamar modelos de IA diretamente;
* executar ferramentas;
* implementar regras de negócio;
* construir respostas;
* conhecer detalhes dos canais de comunicação.

Sempre que uma dessas responsabilidades surgir, ela deve ser delegada ao componente especializado.

---

# 5. Entradas

O Orchestrator recebe o `Request` preparado pela Application Layer. O ContextBuilder constrói o `Context` inicial recebendo a identidade opcional separadamente de Request. O Pipeline aguarda os PipelineSteps assincronamente e em sequência, devolvendo o `Context` final. O Pipeline não recebe nem transforma o `Request`. O Orchestrator passa `Request` e `Context` como argumentos independentes ao contrato síncrono de seleção do Decision Engine; recebe `ExecutorSelection` e aguarda `selection.executor.execute(request, selection.context)`. Coordenar esses componentes não exige dependência direta obrigatória entre todos eles.

O contrato mínimo de seleção e suas responsabilidades estão definidos na [ADR-026](../../adr/ADR-026-executor-selection-contract.md). O Orchestrator encaminha ao Executor o Context retornado, sem interpretar os dados de intenção. A política completa de decisão permanece responsabilidade do Decision Engine.

Na retomada de esclarecimento, a Application Layer valida a continuidade, realiza a pré-validação e o claim, reconstrói o `Context` e resolve o Executor decorado no Composition Catalog. O Orchestrator recebe esse Executor já resolvido e o contexto preparado. Ele não conhece o Composition Catalog, o estado de continuidade, a pré-validação ou as regras semânticas da estratégia.

---

# 6. Saídas

O `Result` produzido pelo Executor selecionado é encaminhado à observabilidade e ao Response Builder. O Response Builder retorna a `Response` ao seu chamador. Depois de construir a Response, o Orchestrator encaminha o Result original, Request e ConversationId ao IMemoryRecorder, sem interpretar as variantes. A Application Layer transporta a saída ao Adapter por `ApplicationOutput`, que pode conter a `Response` e, quando existirem, metadados de continuidade — incluindo a nova `continuation_reference` de uma próxima etapa —, ou uma `ApplicationMessage` produzida diretamente pela Application Layer e não resultante de execução. A estrutura física desse contrato permanece indefinida.

O Orchestrator não interpreta as variantes de `Result`. O Response Builder utiliza exclusivamente `Result.content` para produzir `Response` e a retorna ao chamador.

Ele apenas coordena sua passagem entre os componentes. Depois da construção da Response, encaminha o Request e o Result original ao contrato IMemoryRecorder sem interpretar variantes, conforme as ADRs 022 e 027.

---

# 7. Fluxo de Coordenação

O fluxo de execução inicial coordenado pelo Orchestrator segue a sequência abaixo. A retomada de esclarecimento possui um fluxo próprio, descrito adiante.

```mermaid
sequenceDiagram

participant Orchestrator
participant ContextBuilder
participant Pipeline
participant Decision
participant Executor
participant Observability
participant ResponseBuilder
participant Application
participant Adapter

Application->>Orchestrator: await process(Request, ConversationId opcional)
Orchestrator->>ContextBuilder: Solicita Context inicial (ConversationId opcional)
ContextBuilder-->>Orchestrator: Context inicial
Orchestrator->>Pipeline: await execute(Context inicial)
Pipeline-->>Orchestrator: Context final devolvido

Orchestrator->>Decision: select_executor(Request, Context) (síncrono)

Decision-->>Orchestrator: ExecutorSelection (Executor + Context)

Orchestrator->>Executor: await execute(Request, Context da seleção)

Executor-->>Orchestrator: Result

Orchestrator->>Observability: Expõe Result

Orchestrator->>ResponseBuilder: Result (chamada síncrona)

ResponseBuilder-->>Orchestrator: Response
Orchestrator->>MemoryRecorder: await record(ConversationId, Request, Result)
MemoryRecorder-->>Orchestrator: gravação concluída ou falha conhecida
Orchestrator-->>Application: Response
Application->>Application: Prepara a saída
Application-->>Adapter: ApplicationOutput
```

Esse fluxo permanece constante independentemente do executor escolhido. O Response Builder retorna a `Response` ao seu chamador; a Application Layer prepara a saída e a encaminha ao Adapter por `ApplicationOutput`. A estrutura física desse contrato permanece indefinida.

### Retomada de esclarecimento

Na retomada, o fluxo coordenado pelo Orchestrator começa após a Application Layer ter validado a `continuation_reference`, recuperado o estado de continuidade, executado a pré-validação semântica, realizado o claim, reconstruído o `Context`, resolvido o Executor decorado e persistido `execution_start_committed_at`.

```mermaid
sequenceDiagram

participant Application
participant Orchestrator
participant Executor
participant ResponseBuilder
participant Adapter

Application->>Orchestrator: Executor resolvido e Context preparado
Orchestrator->>Executor: await execute(Request, Context retornado)
Executor-->>Orchestrator: Result
Orchestrator->>ResponseBuilder: Result
ResponseBuilder-->>Orchestrator: Response
Orchestrator-->>Application: Response
Application-->>Adapter: ApplicationOutput
```

Nesse modo, o Orchestrator não executa o Pipeline, não consulta o Decision Engine, não seleciona estratégia alternativa e não acessa o Composition Catalog. O Typed Observer continua observando o `Result` antes do ResponseBuilder por meio do Executor decorado.

---

# 8. Relação com o Decision Engine

O Orchestrator e o Decision Engine possuem responsabilidades complementares.

O Orchestrator coordena.

O Decision Engine decide.

O Orchestrator nunca substitui decisões do Decision Engine, assim como o Decision Engine nunca coordena o fluxo arquitetural.

Essa separação preserva a responsabilidade única de ambos os componentes.

A consulta ao Decision Engine ocorre somente na execução inicial. Na retomada de esclarecimento, a estratégia original é recuperada pela Application Layer; o Decision Engine não participa e nenhuma nova decisão é solicitada.

---

# 9. Estratégia Única de Execução

O Assist Engine adota como princípio arquitetural que cada execução inicial seja atendida por uma única estratégia de execução, escolhida pelo Decision Engine; a retomada de esclarecimento reutiliza a estratégia original.

Na execução inicial, após consultar o Decision Engine, o Orchestrator executa exatamente um dos seguintes componentes:

* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules que implementam diretamente o contrato `Executor`;
* Human Handoff (quando aplicável).

O Orchestrator coordena a estratégia por meio do contrato assíncrono geral `Executor`, aguarda e recebe seu `Result` e não conhece implementações concretas. Após a conclusão, o fluxo segue para o Response Builder síncrono.

O Orchestrator não executa múltiplas estratégias em sequência na versão 1.0 da arquitetura.

Na retomada de esclarecimento, o Orchestrator coordena exatamente o Executor original já resolvido pela Application Layer. Ele não reavalia estratégias nem substitui a decisão inicial.

---

# 10. Dependências Permitidas

O Orchestrator pode conhecer:

* contratos do Pipeline;
* contratos do Decision Engine;
* contratos dos executores;
* contratos do Response Builder;
* contrato `IMemoryRecorder`;
* modelos internos da requisição e da resposta;
* no modo de retomada, o Executor já resolvido e o `Context` preparado fornecidos pela Application Layer.

Ele depende apenas de contratos, nunca de implementações específicas. O Orchestrator não conhece o Composition Catalog, o estado de continuidade nem a capacidade de pré-validação.

---

# 11. Dependências Proibidas

O Orchestrator nunca deve conhecer:

* SDKs de canais de comunicação;
* APIs externas;
* provedores de IA;
* regras específicas de domínio;
* implementações internas dos executores;
* lógica de infraestrutura;
* `IMemoryProvider` e políticas de classificação das variantes de `Result`;
* Composition Catalog, estado de continuidade, capacidade de pré-validação e regras semânticas da estratégia;
* mecanismos internos de validação, claim ou compensação da Application Layer.

Toda comunicação ocorre exclusivamente por meio de contratos.

---

# 12. Ciclo de Vida

O Orchestrator participa de praticamente todo o processamento interno da requisição.

```mermaid
flowchart LR

Entrada

--> Coordenação

--> Escolha_da_estratégia

--> Execução

--> Response_Builder

--> Saída

```

Sua participação termina quando a resposta é entregue ao Response Builder.

---

# 13. Regras Arquiteturais

O Orchestrator deve obedecer às seguintes regras:

* coordenar todo o fluxo do Core;
* nunca executar lógica de negócio;
* nunca selecionar estratégias;
* nunca resolver o Executor no Composition Catalog;
* nunca executar Pipeline ou Decision Engine no modo de retomada;
* nunca construir respostas;
* nunca conhecer implementações concretas;
* comunicar-se exclusivamente por contratos;
* manter o fluxo arquitetural previsível.

Essas regras garantem que o componente permaneça pequeno, estável e focado em coordenação.

---

# 14. Possíveis Evoluções

A arquitetura permite diversas evoluções para o Orchestrator sem alterar sua responsabilidade.

Entre elas:

* execução concorrente ou paralela de estratégias, caso venha a ser aprovada em decisão futura; a arquitetura atual executa sequencialmente e não inclui essa capacidade;
* orquestração distribuída;
* monitoramento de fluxo;
* telemetria;
* tracing distribuído;
* cancelamento de requisições;
* timeout configurável;
* políticas de retry.

Essas evoluções dizem respeito exclusivamente ao controle do fluxo e não alteram o papel do componente.

---

# 15. Relação com os Demais Componentes

O Orchestrator ocupa a posição central do Core.

Ele conecta:

* o Pipeline ao Core;
* o Decision Engine aos executores;
* os executores ao Response Builder.

Apesar dessa posição central, ele permanece desacoplado das implementações concretas, conhecendo apenas contratos arquiteturais.

Essa característica garante que a evolução de qualquer executor não impacte o fluxo coordenado pelo Orchestrator.

---

# 16. Considerações Finais

O Orchestrator é o componente responsável por manter o fluxo arquitetural do Assist Engine consistente, previsível e independente das estratégias utilizadas para atender uma requisição.

Ao concentrar exclusivamente a coordenação do processamento, preserva a separação entre controle de fluxo, tomada de decisão e execução, evitando acoplamentos indevidos entre os componentes do Core.

Essa organização reforça os princípios da Architecture v1.0 e estabelece uma base sólida para a evolução futura do Assist Engine sem comprometer sua simplicidade ou modularidade.
