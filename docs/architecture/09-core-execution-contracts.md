# Core Execution Contracts

**Status:** Contratos arquiteturais aprovados; implementação pendente  
**Escopo:** contratos de execução e resultados do Core

Este documento é a referência principal para `Executor`, `Request`, `Context` e `Result`. Ele descreve a arquitetura-alvo, não afirma que esses contratos ou seus consumidores já estejam implementados.

## 1. Executor

O Executor representa uma estratégia de execução selecionada pelo Decision Engine. Seu contrato geral é:

```text
execute(request: Request, context: Context) -> Result
```

O Executor recebe `Request` e `Context` como argumentos independentes e retorna um resultado controlado da execução por meio de `Result`. Ele implementa a estratégia selecionada; não escolhe a estratégia nem assume a coordenação global da aplicação.

Business Modules implementam diretamente este contrato, sem adaptador intermediário, quando selecionados como estratégias de domínio. Cada módulo aplica suas regras e processos de domínio e produz seu próprio `Result`. O uso interno de `ToolInvocationPort` não constitui uma estratégia adicional.

O Decision Engine seleciona a estratégia. O Orchestrator coordena o fluxo por contratos, encaminha a execução selecionada e encaminha o `Result` ao ResponseBuilder. O contrato não atribui ao Executor responsabilidades adicionais de orquestração, construção de `Response` ou gerenciamento geral do Interaction Lifecycle.

### Resultados e exceções

Resultados controlados da execução são representados por uma variante de `Result`. Exceções inesperadas de programação ou infraestrutura não são variantes de `Result`; seguem o mecanismo geral de tratamento de exceções. Este contrato não define uma política nova de conversão de exceções inesperadas em resultados controlados.

## 2. Request

`Request` é a entrada da estratégia selecionada e representa a solicitação preparada para processamento pelo Core. Sua estrutura conceitual contém:

- `message`, obrigatório;
- `interaction_id`, opcional e presente somente quando houver uma interação previamente validada pela Application Layer.

`Request` não contém `conversation_id`, `execution_id`, identificador de deduplicação, campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id` ou timestamps. Também não contém `Context`, histórico conversacional, estado operacional persistido do Interaction Lifecycle, `participant_id` nem `continuation_reference`. O Adapter fornece a referência externa de continuidade e a Application Layer a valida e associa à conversa e ao participante antes de encaminhar somente o `interaction_id` validado. O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle e é distinto de `Message.id`.

## 3. Context

`Context` representa informações transitórias, explicitamente estruturadas e relevantes para uma única execução do Core. Ele permite compartilhar informações necessárias ao processamento entre componentes. É fornecido ao Executor como argumento independente de `Request`; `Request` não contém `Context`.

`Context` utiliza campos explícitos e tipados. Não é um recipiente genérico de dados, e uma coleção genérica como `Mapping[str, object]` não é o mecanismo padrão para transportar informações.

`Context` é imutável. Um componente, inclusive um `PipelineStep`, não modifica a instância recebida: retorna uma nova instância quando enriquece ou atualiza o contexto, e pode retornar a mesma instância quando não há modificações. O Pipeline propaga o Context retornado para a etapa seguinte.

`Context` não é memória, histórico conversacional nem estado persistido. A memória conversacional pertence à abstração definida na ADR-005; o estado operacional de continuidade pertence ao Interaction Lifecycle da Application Layer, conforme ADR-014. `clarification_attempt` pertence ao `ToolEngineExecutionContext`, auxiliar e específico do Tool Engine. Política de retry permanece no subsistema de Tools, e configurações específicas permanecem sob responsabilidade dos componentes correspondentes.

Resultados de Memory, RAG ou validações podem integrar o `Context` quando precisarem ser compartilhados na execução. Isso não os torna campos obrigatórios nem autoriza antecipar campos sem necessidade comprovada.

### ContextBuilder

O `ContextBuilder` constrói deterministicamente o `Context` inicial a partir de informações explicitamente fornecidas e as organiza conforme o contrato. Ele não consulta diretamente Memory, RAG, bancos de dados ou outros serviços externos, não valida continuidade e não recupera histórico.

A estrutura concreta de `Context` e seus campos ainda não estão aprovados. A implementação atual é intencionalmente vazia.

## 4. Result[T]

`Result[T]` é o contrato abstrato genérico para o resultado controlado produzido por uma estratégia de execução do Core. Utiliza Generics (`TypeVar`/`Generic`) para tipar `data` e possui as seguintes propriedades comuns:

- `content`: obrigatório e não vazio;
- `data: T | None`: opcional, tipado e disponível em qualquer uma das quatro variantes;
- `metadata`: obrigatório, tipado, explicitamente estruturado e pode estar vazio.

`data` transporta informações tipadas relacionadas ao resultado produzido pela estratégia. `metadata` transporta informações operacionais associadas à execução, destinadas à rastreabilidade, ao diagnóstico e à observabilidade. Essas propriedades não são intercambiáveis.

O Executor pode fornecer informações operacionais relacionadas à produção do resultado. A infraestrutura de execução pode complementar `metadata` com informações sob sua responsabilidade, respeitando seu contrato tipado. O Orchestrator não interpreta as variantes nem preenche indiscriminadamente os metadados.

`execution_id` e a identidade do Executor não são campos obrigatórios de `Result`. Correlação e identificação da execução pertencem à Application Layer e à infraestrutura de observabilidade; `Result` não duplica essas responsabilidades.

O contrato é abstrato e é realizado pelas variantes tipadas descritas a seguir. As variantes são tipos distintos; não se define um único modelo concreto com um discriminador comum para representar todos os resultados.

Os campos concretos de `metadata` ainda não estão definidos. A estrutura tipada não é um recipiente genérico de dados. Além das propriedades comuns, somente campos específicos expressamente aprovados para uma variante integram seu contrato.

`Result` é o resultado da estratégia do Core. Não é o resultado técnico individual de uma Tool; essa distinção é definida em [Tool Result Contract](10-tool-result-contract.md).

## 5. Variantes de Result

| Variante | Semântica aprovada |
|---|---|
| `SuccessResult` | Indica uma conclusão positiva da estratégia. Pode carregar `data` opcional e encerra a execução atual. |
| `NegativeResult` | Indica uma conclusão negativa, válida e controlada. Não representa falha técnica nem solicitação de esclarecimento; encerra a execução atual, mas não determina sozinho o encerramento da interação. |
| `NeedsInputResult` | Indica uma solicitação controlada de informações adicionais. Encerra a execução atual e permite continuidade em uma nova execução. `content` comunica a informação necessária; `data` pode transportar informações estruturadas complementares. Não exige campos específicos obrigatórios além das propriedades comuns. |
| `ControlledFailureResult` | Indica uma falha conhecida e explicitamente tratada. Exige `code` estável como único campo específico obrigatório, destinado à identificação e observabilidade. Não substitui exceções inesperadas nem determina políticas de retry ou recuperação. |

As quatro variantes encerram a execução atual. `NeedsInputResult` permite que a interação aguarde informação e continue em outra execução. A variante do resultado, por si só, não determina o encerramento de uma interação persistida: o Interaction Lifecycle decide suas transições conforme o estado e as regras aplicáveis. No fluxo de esclarecimento, ao atingir o limite definido, o Lifecycle encerra a interação conforme suas regras e o Tool Engine retorna `NegativeResult`. Um `ControlledFailureResult` produzido pelo Decorator após falha de persistência não confirma que a interação foi concluída; o estado segue as regras de recuperação da ADR-014.

`NeedsInputResult` mantém referências de continuidade e estado operacional sob responsabilidade da Application Layer e do Interaction Lifecycle. `ControlledFailureResult.code` é um campo específico obrigatório; nenhum outro campo específico obrigatório está aprovado para essa variante.

## 6. Fluxos e responsabilidades

### Execução e construção da resposta

```text
Executor → Result → Orchestrator → ResponseBuilder
```

O Orchestrator coordena e encaminha o resultado à observabilidade e ao ResponseBuilder por seus mecanismos apropriados; não interpreta variantes de `Result` nem preenche indiscriminadamente seus metadados. O ResponseBuilder recebe `Result`, utiliza somente `Result.content` para construir `Response` e não interpreta a variante do resultado.

Metadados de continuidade não são incorporados a `Response` por esta regra. A Application Layer os transporta separadamente por seu contrato de saída; o Adapter recebe `Response` e os metadados correspondentes, quando existirem, conforme ADR-014.

### Continuidade de interação

```text
NeedsInputResult → Executor Decorator → Typed Observer → Interaction Lifecycle
```

O Decorator observa o resultado sincronamente por meio do Typed Observer. O Lifecycle mantém o estado operacional e aplica as transições aprovadas. O Orchestrator não assume essa responsabilidade.

## 7. Arquitetura-alvo e implementação

As definições deste documento formalizam contratos arquiteturais aprovados; não afirmam implementação existente.

| Elemento | Estado observado no repositório |
|---|---|
| Executor e contrato geral de execução | Não implementados no código; a arquitetura aprovada inclui Business Modules entre os implementadores diretos. |
| Request | Não implementado como modelo do Core. |
| Context | Implementado como objeto imutável vazio, sem campos concretos. |
| ContextBuilder | Implementado; sua implementação atual cria um Context vazio e não realiza a composição arquitetural de informações fornecidas. |
| `Result[T]` e suas variantes | Não implementados. |
| Response | Implementada; valida que `content` não seja vazio. |
| ResponseBuilder | Implementação placeholder; recebe e retorna `Context`, divergindo do contrato arquitetural que recebe `Result` e produz `Response`. |
| Executor Decorator, Typed Observer e Interaction Lifecycle | Não implementados. |

## 8. Pontos pendentes de definição

- Representação estrutural concreta e tipagem de `Request`.
- Campos concretos e estrutura de `metadata`, mantendo sua tipagem explícita e sem recipiente genérico.
- Detalhes de representação dos tipos das variantes, além das propriedades comuns e do `code` obrigatório de `ControlledFailureResult`.
- Detalhes de como exceções inesperadas são tratadas em cada fronteira, sem convertê-las automaticamente em `Result`.

Esses pontos não devem ser preenchidos por inferência durante a implementação documental ou técnica.

## Referências

- [ADR-006 — Sistema de Tools](../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](../adr/ADR-012-context-as-execution-context.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](../adr/ADR-015-business-modules-as-executors.md)
- [Tool Result Contract](10-tool-result-contract.md)
