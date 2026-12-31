# Core Execution Contracts

**Status:** Contratos arquiteturais aprovados; implementação parcial (seção 8)  
**Escopo:** contratos de execução e resultados do Core

As decisões de Result, ResponseBuilder e da fronteira com Response estão formalizadas na [ADR-023 — Contratos de execução e construção de Response](../adr/ADR-023-execution-and-response-contracts.md). A operação assíncrona do Executor está na [ADR-024](../adr/ADR-024-async-core-execution.md); a seleção por `ExecutorSelection` está na [ADR-026](../adr/ADR-026-executor-selection-contract.md). Este documento detalha os contratos e identifica separadamente os pontos pendentes.

Este documento é a referência principal para `Executor`, `Request`, `Context` e `Result`. Ele descreve a arquitetura-alvo, não afirma que esses contratos ou seus consumidores já estejam implementados.

## 1. Executor

O Executor representa uma estratégia de execução selecionada pelo Decision Engine. Seu contrato geral é:

```python
async def execute(request: Request, context: Context) -> Result
```

O Executor recebe `Request` e `Context` como argumentos independentes e retorna um resultado controlado da execução por meio de `Result`. A operação é assíncrona e deve ser aguardada pelo Orchestrator. Ele implementa a estratégia selecionada; não escolhe a estratégia nem assume a coordenação global da aplicação. Async não implica concorrência ou paralelismo.

Business Modules implementam diretamente este contrato, sem adaptador intermediário, quando selecionados como estratégias de domínio. Cada módulo aplica suas regras e processos de domínio e produz seu próprio `Result`. O uso interno de `ToolInvocationPort` não constitui uma estratégia adicional.

O Decision Engine seleciona a estratégia. O Orchestrator coordena o fluxo por contratos, encaminha a execução selecionada e encaminha o `Result` ao ResponseBuilder. O contrato não atribui ao Executor responsabilidades adicionais de orquestração, construção de `Response` ou gerenciamento geral do Interaction Lifecycle.

A capacidade de pré-validação semântica necessária à retomada de esclarecimentos é independente deste contrato geral. Ela pertence à estratégia, é verificada pela Application Layer e não introduz parâmetros, dependências ou responsabilidades de retomada em `async execute(request: Request, context: Context) -> Result`. Estratégias que possam retornar `NeedsInputResult` devem oferecê-la, conforme a [ADR-020](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md). A assinatura assíncrona foi aprovada pela [ADR-024](../adr/ADR-024-async-core-execution.md), que evolui a assinatura registrada na ADR-023.

### Resultados e exceções

Resultados controlados da execução são representados por uma variante de `Result`. Exceções inesperadas de programação ou infraestrutura não são variantes de `Result`.

A classificação pertence ao componente que conhece a operação e seu contrato. Somente falhas previstas, reconhecidas explicitamente e tratadas podem ser convertidas em `ControlledFailureResult`, quando o contrato determinar essa representação. A conversão ocorre no componente responsável pelo tratamento. A Application Layer não infere a natureza de uma exceção desconhecida; o Orchestrator não converte exceções genericamente.

Um componente pode capturar uma exceção para executar uma ação necessária sob sua responsabilidade, como liberar um claim ou preservar/atualizar estado. Sem tratamento explícito, a exceção propaga-se pela cadeia de execução, preservando sua causa original. A fronteira externa da Application Layer fica no ponto de entrada da aplicação, acima do Orchestrator, e protege o fluxo geral de atendimento, inclusive execuções sem interação persistida.

Uma falha deve ter um único registro principal. O componente que trata a falha registra o evento; a fronteira externa registra falhas que ainda não possuam registro principal. Um componente que já registrou a falha durante captura contextual não deve provocar um segundo registro principal na fronteira. O registro feito pelo Pipeline é o registro principal da falha da etapa e não deve ser repetido pela fronteira externa. O mecanismo técnico para identificar registros anteriores permanece pendente de implementação.

Traceback e causa original devem ser preservados, inclusive em casos de wrapping. Identificadores disponíveis, como `interaction_id` e `execution_id`, devem ser incluídos quando aplicáveis. Mensagens, credenciais, tokens e referências de continuidade não devem ser registrados indiscriminadamente. Falhas no mecanismo de logging não podem mascarar a exceção original nem interromper sua propagação. A observabilidade é independente do armazenamento operacional.

Quando uma exceção inesperada alcançar a fronteira externa, esta a captura para impedir que escape sem controle do processo de atendimento e a registra somente se ainda não houver registro principal. Não a converte em `Result` ou `ControlledFailureResult`, não expõe traceback, detalhes técnicos ou informações internas ao usuário e retorna uma resposta técnica genérica e segura quando o contrato do canal permitir. Não tenta repetir automaticamente a execução nem altera diretamente estado gerenciado pelo Interaction Lifecycle. A resposta genérica não significa que a interação foi encerrada.

## 2. Request

`Request` é a entrada da estratégia selecionada e representa a solicitação preparada para processamento pelo Core. Sua estrutura mínima contém:

- `message: Message`, obrigatório;
- `interaction_id: str | None`, opcional e presente somente quando houver uma interação previamente validada pela Application Layer. É um identificador opaco ao Core; quando presente, não pode ser vazio ou composto somente por espaços.

Forma conceitual mínima:

```python
Request(
    message=Message(...),
    interaction_id=None,  # ou identificador validado pela Application Layer
)
```

`Message` contém conteúdo textual não vazio, um papel (`user` ou `assistant`) e seu identificador próprio. `interaction_id` não substitui nem reutiliza `Message.id`. A Application Layer é responsável por validar o identificador antes de incluí-lo. `Request` não contém campos adicionais implícitos.

`Request` não contém `conversation_id`, `execution_id`, identificador de deduplicação, campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id` ou timestamps. Também não contém `Context`, histórico conversacional, estado operacional persistido do Interaction Lifecycle, `participant_id` nem `continuation_reference`. O Adapter fornece a referência externa de continuidade e a Application Layer a valida e associa à conversa e ao participante antes de encaminhar somente o `interaction_id` validado. O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle e é distinto de `Message.id`.

## 3. Context

`Context` representa informações transitórias, explicitamente estruturadas e relevantes para uma única execução do Core. Ele permite compartilhar informações necessárias ao processamento entre componentes. É fornecido ao Executor como argumento independente de `Request`; `Request` não contém `Context`.

`Context` utiliza campos explícitos e tipados. Não é um recipiente genérico de dados, e uma coleção genérica como `Mapping[str, object]` não é o mecanismo padrão para transportar informações.

Quando a identificação de intenção reconhecer uma capacidade, o Context transporta opcionalmente `CapabilityIntent[object]`, imutável e contendo uma `CapabilityKey` e payload semântico. `CapabilityKey` e `CapabilityIntent` são contratos de dados estáveis do domínio; `Context` pode importá-los sem depender do subsistema de Tools. O Decision Engine produz a intenção por reconhecedores fornecidos pela Composition Root, conforme ADR-018. O payload é opaco para o Core e sua compatibilidade em runtime é verificada pelo `ParameterAdapter` do CapabilityBinding, conforme ADR-010. Context permanece explícito e tipado; não se transforma em dicionário genérico.

`Context` é imutável. Um componente, inclusive um `PipelineStep`, não modifica a instância recebida: retorna uma nova instância quando enriquece ou atualiza o contexto, e pode retornar a mesma instância quando não há modificações. O Pipeline propaga o Context retornado para a etapa seguinte.

`Context` não é memória, histórico conversacional nem estado persistido. A memória conversacional pertence à abstração definida na ADR-005; o estado operacional de continuidade pertence ao Interaction Lifecycle da Application Layer, conforme ADR-014. A evolução aprovada na Sprint 5, registrada na [ADR-027](../adr/ADR-027-conversational-memory.md), permite que Context transporte `conversation_id` e `memory_entries` como dados imutáveis e transitórios. Esses campos não tornam Context uma memória persistente e não incorporam estado de Lifecycle. `clarification_attempt` pertence ao `ToolEngineExecutionContext`, auxiliar e específico do Tool Engine. Política de retry permanece no subsistema de Tools, e configurações específicas permanecem sob responsabilidade dos componentes correspondentes.

Resultados de Memory ou validações podem integrar o `Context` quando precisarem ser compartilhados na execução. Isso não os torna campos obrigatórios nem autoriza antecipar campos sem necessidade comprovada. Evidências de Knowledge não integram o `Context`: pela [ADR-029](../adr/ADR-029-knowledge-integration-in-ai-engine.md), serão recuperadas e utilizadas pelo próprio AI Engine.

O payload normalizado pela pré-validação de esclarecimentos não integra o `Context` geral. A Application Layer o preserva e o fornece à estratégia em um contexto específico da estratégia, após o claim e antes da execução retomada, conforme a [ADR-020](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md).

### ContextBuilder

O `ContextBuilder` constrói deterministicamente o `Context` inicial a partir de informações explicitamente fornecidas, incluindo `ConversationId` opcional recebido separadamente de Request. Não consulta diretamente Memory, bancos de dados ou outros serviços externos, não valida continuidade e não recupera histórico; a recuperação pertence ao MemoryRetrievalStep. Também não recupera documentos: os contratos Knowledge estão aprovados e implementados em `core/knowledge/` ([ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md)), e a integração com o AI Engine está aprovada pela [ADR-029](../adr/ADR-029-knowledge-integration-in-ai-engine.md). O Retriever concreto está implementado na infraestrutura; essa integração ainda está pendente.

O contrato implementado de Context contém `capability_intent: CapabilityIntent[object] | None`, `conversation_id: ConversationId | None` e `memory_entries: tuple[MemoryEntry, ...]`, todos opcionais e keyword-only. `ConversationId` e `MemoryEntry` pertencem a `core/domain/`; Context não importa `core/memory` nem infraestrutura. O ContextBuilder preenche `conversation_id` e o MemoryRetrievalStep, `memory_entries`. O AIEngine projeta o histórico nas mensagens enviadas ao AI Provider, conforme [AI Provider Contracts](11-ai-provider-contracts.md).

### Memória conversacional — evolução aprovada para Sprint 5

A arquitetura-alvo permite que Context transporte, de forma imutável, `conversation_id: ConversationId | None` e `memory_entries: tuple[MemoryEntry, ...]`. Esses dados são transitórios e pertencem à execução atual; o histórico persistente continua sob responsabilidade de IMemoryProvider. ConversationId e MemoryEntry são modelos de domínio em `core/domain/`, mantendo o isolamento de imports do Core. A definição e as regras estão na [ADR-027 — Memória Conversacional](../adr/ADR-027-conversational-memory.md).

## 4. Result[T]

`Result[T]` é o contrato abstrato genérico para o resultado controlado produzido por uma estratégia de execução do Core. Utiliza Generics (`TypeVar`/`Generic`) para tipar `data` e possui as seguintes propriedades comuns:

- `content`: obrigatório e não vazio;
- `data`: tipado pelo parâmetro genérico `T`; a obrigatoriedade, opcionalidade e valor padrão não estão definidos.

`data` representa dados associados ao resultado da estratégia. Esta especificação não estabelece uma propriedade `metadata` no contrato aprovado de `Result`.

O Orchestrator não interpreta as variantes de `Result` e encaminha o resultado ao ResponseBuilder conforme o contrato.

`execution_id` e a identidade do Executor não são campos obrigatórios de `Result`. Correlação e identificação da execução pertencem à Application Layer e à infraestrutura de observabilidade; `Result` não duplica essas responsabilidades.

O contrato é abstrato e é realizado pelas variantes tipadas descritas a seguir. As variantes são tipos distintos; não se define um único modelo concreto com um discriminador comum para representar todos os resultados.

A existência, a obrigatoriedade e a estrutura de eventual `Result.metadata` permanecem pendentes; não fazem parte dos campos obrigatórios aprovados pela ADR-023. Além das propriedades registradas na ADR-023 e de `ControlledFailureResult.code`, esta especificação não estabelece outros campos obrigatórios.

`Result` é o resultado da estratégia do Core. Não é o resultado técnico individual de uma Tool; essa distinção é definida em [Tool Result Contract](10-tool-result-contract.md).

## 5. Variantes de Result

A ADR-023 estabelece as quatro variantes e as propriedades gerais do contrato, sem acrescentar semânticas detalhadas. As descrições abaixo são mantidas por constarem na documentação arquitetural anterior; não são atribuídas à ADR-023. A rastreabilidade e o fundamento de suas regras detalhadas permanecem pendentes de revisão documental.

| Variante | Descrição já registrada na documentação |
|---|---|
| `SuccessResult` | Indica conclusão positiva da estratégia e encerra a execução atual. A presença ou ausência de `data` não está definida. |
| `NegativeResult` | Indica resultado negativo válido e controlado, distinto de falha técnica ou solicitação de esclarecimento; encerra a execução atual. A interação não é encerrada somente por essa classificação. |
| `NeedsInputResult` | Indica solicitação controlada de informação adicional e permite continuidade em outra execução. `content` comunica a informação necessária. A obrigatoriedade ou opcionalidade de `data` não está definida. |
| `ControlledFailureResult` | Indica falha conhecida e explicitamente tratada. Exige `code: str`. Não substitui exceções inesperadas nem determina políticas de retry ou recuperação. |

As afirmações deste parágrafo são descrições preexistentes sobre encerramento da execução, continuidade, `NeedsInputResult`, `NegativeResult` e `ControlledFailureResult`. Sua origem e aprovação ainda precisam ser verificadas; não são atribuídas à ADR-023 nem declaradas aqui como decisões aprovadas. O texto preexistente afirma que as quatro variantes encerram a execução atual; que `NeedsInputResult` permite aguardar informação e continuar em outra execução; que a variante, por si só, não determina o encerramento de uma interação persistida, cujas transições cabem ao Interaction Lifecycle; que, no fluxo de esclarecimento, ao atingir o limite, o Lifecycle encerra a interação conforme suas regras e o Tool Engine retorna `NegativeResult`; e que um `ControlledFailureResult` produzido pelo Decorator após falha de persistência não confirma a conclusão da interação, ficando o estado sujeito às regras de recuperação da ADR-014.

A afirmação preexistente de que `NeedsInputResult` mantém referências de continuidade e estado operacional sob responsabilidade da Application Layer e do Interaction Lifecycle também precisa de verificação de origem e aprovação; não é atribuída à ADR-023. `ControlledFailureResult.code` é um campo específico obrigatório, conforme a ADR-023; a afirmação de que nenhum outro campo específico obrigatório está aprovado para essa variante permanece limitada ao contrato registrado nesta ADR.

## 6. Fluxos e responsabilidades

### Execução inicial e construção da resposta

```text
Executor → Result → Typed Observer → Orchestrator → ResponseBuilder → ApplicationOutput → Adapter
```

O Typed Observer observa o `Result` antes de devolvê-lo ao Orchestrator. O Orchestrator coordena a execução e encaminha o resultado ao ResponseBuilder; não interpreta as variantes de `Result`. O ResponseBuilder recebe `Result`, utiliza somente `Result.content` para construir `Response` e não interpreta a variante do resultado.

O Pipeline e o Decision Engine participam da execução inicial. A retomada de uma interação que aguardava esclarecimento possui caminho próprio e não os reexecuta.

Metadados de continuidade não são incorporados ao objeto `Response` por esta regra. A Application Layer os transporta separadamente em `ApplicationOutput`, acompanhando a `Response` quando necessário; esses metadados incluem, por exemplo, a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento. O Adapter recebe a `Response` e os metadados correspondentes, conforme ADR-014.

### Retomada de esclarecimentos

```text
Application Layer (validação da referência → recuperação do estado → resolução da composição e compatibilidade → pré-validação → claim → reconstrução do Context → marcador) → Orchestrator → Executor Decorator → Executor
Executor → Result → Typed Observer → Orchestrator → ResponseBuilder → ApplicationOutput → Adapter
```

A Application Layer valida a `continuation_reference`, recupera o estado de continuidade, resolve a composição original no Composition Catalog e verifica sua compatibilidade, executa a pré-validação semântica com a capacidade dessa composição, solicita o claim atômico, reconstrói o `Context` com os recursos da composição, persiste e confirma `execution_start_committed_at` e entrega o Executor decorado e o contexto preparado ao Orchestrator. O Orchestrator recebe o Executor já resolvido e o contexto preparado; não executa Pipeline, não consulta o Decision Engine, não seleciona estratégia alternativa e não conhece o Composition Catalog. O Executor continua implementando `async execute(request: Request, context: Context) -> Result`, aguardado pelo Orchestrator. O detalhamento operacional está em [Interaction Lifecycle](08-interaction-lifecycle.md#42-retomada), na [ADR-020](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md) e na evolução de assinatura da [ADR-024](../adr/ADR-024-async-core-execution.md).

O payload normalizado pela pré-validação é fornecido à estratégia em contexto específico, não em `Request` ou `Context` geral. O Executor Decorator executa o Executor e obtém o `Result`; o Typed Observer observa o `Result` antes de devolvê-lo ao Orchestrator, que o encaminha ao ResponseBuilder. A Application Layer coordena a persistência e o fluxo de retomada.

### ApplicationOutput

A Application Layer entrega ao Adapter um contrato de saída com duas categorias distintas:

- `Response`: produzida exclusivamente pelo ResponseBuilder a partir de `Result`. Pode ser acompanhada de metadados de continuidade quando necessário, incluindo a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento. O Adapter adapta a resposta e os metadados correspondentes ao canal.
- `ApplicationMessage`: produzida diretamente pela Application Layer. Não é resultado de execução, não passa pelo ResponseBuilder e não cria um `Result` artificial. O Adapter a adapta ao canal.

O Adapter adapta as duas categorias sem conhecer as variantes internas de `Result`. A exclusividade do ResponseBuilder na produção de `Response` permanece. O formato concreto de `ApplicationMessage` e a estrutura física do contrato podem permanecer abertos.

### Continuidade de interação

```text
NeedsInputResult → Executor Decorator → Typed Observer → Interaction Lifecycle
```

O Decorator observa o resultado sincronamente por meio do Typed Observer. O Lifecycle mantém o estado operacional e aplica as transições aprovadas. O Orchestrator não assume essa responsabilidade.

## 7. Contratos específicos da Application Layer para retomada

Esta seção descreve contratos conceituais específicos da retomada. Eles não integram `Executor`, `Request`, `Context`, `Result` ou `Response` e não transferem responsabilidades da Application Layer para o Core. A fonte das decisões é a [ADR-020](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md); a operação está em [Interaction Lifecycle](08-interaction-lifecycle.md).

### Capacidade de pré-validação semântica

Toda estratégia que possa retornar `NeedsInputResult` deve oferecer uma capacidade de pré-validação semântica. Ela determina se a resposta recebida é válida para a etapa atual, pode produzir payload normalizado e orientações para nova tentativa, não executa a estratégia, não produz efeitos colaterais, não consome a interação e não altera o estado do Lifecycle. A Application Layer verifica sua disponibilidade e compatibilidade; a ausência ou incompatibilidade impede consumo e execução. As regras semânticas permanecem na estratégia. Assinaturas e tipos concretos não estão definidos.

### Estado durável de continuidade

A Application Layer mantém um estado durável com somente o necessário para recuperar a estratégia original, identificar a etapa pendente e reconstruir o contexto da execução retomada. Ele não duplica `Request`, `Context`, histórico ou resultados temporários de Tools. O Lifecycle mantém apenas o `execution_reference` como referência opaca. O estado identifica sua versão de schema e a versão do contrato da estratégia. Estrutura, armazenamento e política de retenção não estão definidos.

### Referências de continuidade

`continuation_reference` é a referência externa, opaca e utilizável como credencial de continuidade, associada à etapa atual, validada pela Application Layer, consumida pelo claim e restaurada atomicamente em compensação válida. `execution_reference` é a referência interna e opaca ao estado de continuidade, criada e administrada pela Application Layer, não exposta ao canal, não consumida pelo claim e mantida durante a execução retomada e a compensação. Nenhuma delas integra `Request` ou `Context`.

### Snapshot, claim e marcador de início

O claim utiliza um snapshot imutável com `interaction_id`, `clarification_id`, versão do registro, `clarification_attempt`, `expires_at` e `execution_reference`. Ele valida atomicamente estado, versão, etapa, TTL, identidade/deduplicação da mensagem e condições de lease; consome a `continuation_reference`, incrementa a tentativa uma única vez, transita para `InExecution`, adquire o lease e atualiza a versão. O Lifecycle não interpreta o conteúdo semântico da validação.

A confirmação do claim é obrigatória. Se a Application Layer não souber se o claim foi efetivado, o estado é desconhecido: não se presume sucesso nem falha, não se realiza compensação e não se inicia outro consumo da mesma interação.

`execution_start_committed_at` registra o compromisso durável de iniciar a execução retomada. Nenhuma invocação do Executor pode ocorrer antes de sua persistência e confirmação. A ausência comprovada do marcador permite considerar compensação sob lease e TTL válidos; sua presença comprovada impede compensação automática; o estado desconhecido não autoriza compensação nem novo consumo e segue recuperação conservadora; resultado incerto após o marcador comprovadamente presente leva a `RecoveryRequired`. O marcador não integra `Result` nem o contrato geral do Executor.

Falhas ocorridas depois do claim e antes da persistência do marcador — incluindo falha na reconstrução do `Context` e na preparação da execução antes de entregar o controle ao Orchestrator — não autorizam a invocação do Executor. A compensação pode ser considerada somente quando o marcador estiver comprovadamente ausente, o Executor comprovadamente não tiver sido invocado, o lease e o TTL ainda forem válidos e a versão e os identificadores corresponderem ao estado atual. Se o estado do marcador for desconhecido, não se presume sucesso nem falha, não se compensa e não se repete o consumo da mesma interação. Caso alguma condição não seja atendida, aplicam-se as regras existentes de expiração, avaliação de lease ou recuperação, sem restauração automática em situação incerta.

### Payload normalizado

O payload produzido pela pré-validação é preservado pela Application Layer e fornecido à estratégia após o claim em contexto específico da estratégia. Ele não é incorporado a `Request` ou `Context` geral. Sua persistência durável e recuperação após falhas permanecem pendentes.

### ApplicationOutput

O contrato de saída da Application Layer transporta duas categorias distintas: `Response`, produzida exclusivamente pelo ResponseBuilder e que pode ser acompanhada de metadados de continuidade, incluindo a nova `continuation_reference` de uma próxima etapa de esclarecimento; e `ApplicationMessage`, produzida diretamente pela Application Layer, sem ser resultado de execução e sem passar pelo ResponseBuilder. O Adapter adapta ambas as categorias, incluindo a resposta e seus metadados quando existirem, sem conhecer variantes de `Result`. A estrutura concreta e o formato de `ApplicationMessage` permanecem pendentes.

## 8. Arquitetura-alvo e implementação

As definições deste documento formalizam contratos arquiteturais aprovados; não afirmam implementação existente além do estado indicado na tabela.

| Elemento | Estado observado no repositório |
|---|---|
| Executor e contrato geral de execução | Contrato assíncrono implementado; AI Engine, Tool Engine e `AmbiguousIntentExecutor` são os Executors concretos. |
| Seleção de Executor | `ExecutorSelection`, contrato `IDecisionEngine` e `DecisionEngine` implementados. A seleção considera zero, uma ou múltiplas intenções de capacidade; a política geral entre estratégias permanece pendente. |
| Request | Implementado com `message` e `interaction_id`, conforme a seção 2. |
| Context | Implementado como objeto imutável, com `capability_intent`, `conversation_id` e `memory_entries` opcionais, preenchidos pelo ContextBuilder e pelo MemoryRetrievalStep. |
| `IMemoryProvider` e `MemoryProviderError` | Contratos implementados em `core/memory/`, com os adapters `InMemoryMemoryProvider` e `SQLiteMemoryProvider` em `infrastructure/memory/`. O `MemoryRetrievalStep` consome a leitura e o `ConversationMemoryRecorder`, a gravação. |
| `IMemoryRecorder` | Contrato assíncrono `record(conversation_id, request, result)`, implementado por `ConversationMemoryRecorder` em `core/memory/` e chamado pelo Orchestrator depois do ResponseBuilder. |
| `IKnowledgeRetriever`, modelos Knowledge e `KnowledgeRetrievalError` | Contratos implementados em `core/knowledge/`. O Retriever concreto está em `infrastructure/knowledge/`; a integração com o AI Engine, aprovada pela ADR-029, está pendente. |
| ContextBuilder | Implementado; cria o Context inicial com o `ConversationId` opcional recebido. |
| `Result[T]` e suas variantes | Implementação mínima: `content` nas quatro variantes e `code` em `ControlledFailureResult`. `data` e o parâmetro genérico `T` não foram implementados, pois a definição de `data` está pendente. |
| Response | Implementada; valida que `content` não seja vazio. |
| ResponseBuilder | Implementado conforme o contrato e integrado ao Orchestrator. |
| Executor Decorator, Typed Observer e Interaction Lifecycle | Não implementados. |
| Capacidade de pré-validação semântica | Não implementada; contrato conceitual definido na ADR-020. |
| Estado durável de continuidade e Composition Catalog | Não implementados; responsabilidades conceituais da Application Layer e da composição. |
| `ApplicationOutput` | Não implementado; `Response` permanece produzida exclusivamente pelo ResponseBuilder. |
| `execution_start_committed_at` | Não implementado; pertence ao estado operacional da retomada. |

## 9. Pontos pendentes de definição

- Representação estrutural concreta e tipagem de `Request`.
- Se `Result` terá uma propriedade `metadata`, e, em caso afirmativo, qual será sua obrigatoriedade, estrutura e finalidade.
- Obrigatoriedade, opcionalidade e valor padrão de `Result.data`.
- Detalhes de representação dos tipos das variantes, além das propriedades comuns e do `code` obrigatório de `ControlledFailureResult`.
- Forma concreta da capacidade de pré-validação, do estado durável de continuidade, do `execution_reference`, do snapshot de claim e do contrato `ApplicationOutput`, incluindo o formato de `ApplicationMessage`.
- Detalhes de implementação das fronteiras, do mecanismo para identificar um registro principal anterior e dos mecanismos concretos de logging permanecem pendentes. Consequências específicas para o Lifecycle estão descritas em [Interaction Lifecycle](08-interaction-lifecycle.md).
- Os refinamentos adiados pela ADR-020 permanecem fora deste documento e não devem ser decididos por inferência.

Esses pontos não devem ser preenchidos por inferência durante a implementação documental ou técnica.

## Referências

- [ADR-006 — Sistema de Tools](../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](../adr/ADR-012-context-as-execution-context.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](../adr/ADR-015-business-modules-as-executors.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-023 — Contratos de execução e construção de Response](../adr/ADR-023-execution-and-response-contracts.md)
- [Tool Result Contract](10-tool-result-contract.md)
