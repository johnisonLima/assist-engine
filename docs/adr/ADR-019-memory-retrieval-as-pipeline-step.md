# ADR-019 — Memory Retrieval as Pipeline Step

**Status:** Aceita  
**Data:** 2026-12-05

## Contexto

A ADR-005 estabelece uma abstração de provedores de memória, e a ADR-012 distingue a memória conversacional do `Context` de execução. A ADR-019 definiu que a recuperação ocorre por um PipelineStep especializado, mas deixou em aberto os limites de consulta e o tratamento de falhas. A Sprint 5 também precisa definir como o histórico conversacional é gravado sem transferir essa responsabilidade ao Pipeline ou ao Orchestrator.

## Decisão original

A recuperação de memória é responsabilidade do Pipeline e ocorre por meio de um `PipelineStep` especializado.

1. A Application Layer prepara o `Request` e fornece separadamente a identidade da conversa ao fluxo coordenado pelo Orchestrator.
2. O Orchestrator coordena a construção do Context inicial e a execução do Pipeline.
3. Um PipelineStep especializado consulta o Memory Provider.
4. As entradas recuperadas são incorporadas ao Context imutável.
5. O Pipeline devolve o Context enriquecido ao Orchestrator.
6. O Decision Engine seleciona a estratégia de execução.

O Memory Provider permanece como abstração; a composição seleciona a implementação concreta. O Core não depende de uma tecnologia de persistência.

## Complemento aprovado — Sprint 5

### Identidade e escopo da recuperação

`conversation_id` é recebido como parâmetro separado de `Request` e propagado pelo Orchestrator ao ContextBuilder para compor o Context inicial. O contrato de Request permanece inalterado. A ausência de identidade significa que a execução não está associada a uma conversa persistente: o MemoryRetrievalStep não consulta o Provider e o Recorder não grava o turno.

`ConversationId` é um Value Object de domínio validado, definido em `core/domain/`. `MemoryEntry` também pertence a `core/domain/`, permitindo que Context transporte entradas sem importar `core/memory` ou infraestrutura.

### Consulta e limite de histórico

A consulta ocorre antes da seleção e execução do Executor. O contrato `IMemoryProvider.get_entries(conversation_id, limit)` retorna no máximo as N entradas mais recentes daquela conversa, mas em ordem cronológica crescente (da mais antiga à mais recente dentro do recorte).

A primeira versão limita por quantidade de entradas, não por tokens. O limite é definido explicitamente na composição do MemoryRetrievalStep; não deve existir consulta ilimitada como padrão. A mensagem atual do Request não é incluída na recuperação: o AIEngine projeta `(*context.memory_entries, request.message)`, evitando duplicação porque o turno atual só é persistido após a construção da Response.

### Falha de recuperação

O MemoryRetrievalStep captura somente `MemoryProviderError`, registra a falha em logging estruturado sem incluir conteúdo de mensagens e devolve o Context sem histórico (`memory_entries=()`). Erros inesperados não são mascarados e seguem o tratamento geral de exceções do Pipeline, que os encapsula em `PipelineStepError` preservando a causa.

A política inicial é única e não configurável nesta Sprint; não se cria `MemoryFailurePolicy`.

### Gravação e responsabilidade

A gravação do turno é coordenada pelo Orchestrator por meio do contrato `IMemoryRecorder`, sem dependência direta de `IMemoryProvider`. Depois que o ResponseBuilder produz a Response, o Orchestrator entrega ao Recorder, de forma opaca, o `conversation_id`, o Request original e o Result original. O Orchestrator não interpreta variantes de Result. O Recorder encapsula a política de persistência e depende do contrato `IMemoryProvider`, nunca de uma implementação concreta de persistência.

A implementação `ConversationMemoryRecorder` constrói e grava as entradas de diálogo e depende apenas do contrato `IMemoryProvider`. Quando não há `conversation_id`, a operação é no-op sem erro.

### Política por variante Result

- `SuccessResult`: grava uma entrada user com `request.message` e uma entrada assistant com `result.content`.
- `NegativeResult`: grava o par user/assistant; trata-se de resposta funcional válida.
- `NeedsInputResult`: grava somente o diálogo textual user/assistant. Não persiste `interaction_id`, `continuation_reference`, estado de lifecycle, tentativas ou outros dados operacionais.
- `ControlledFailureResult`: não grava nem a mensagem do usuário isoladamente nem a resposta técnica.
- Exceção inesperada, sem Result/Response válidos: não grava.

A classificação não deve ser replicada no Orchestrator, Adapter ou Pipeline.

### Falha de gravação

Falhas conhecidas da fronteira de memória (`MemoryProviderError`) são registradas de forma estruturada sem conteúdo de mensagens e não invalidam a Response já produzida. Exceções inesperadas não devem ser silenciosamente convertidas em sucesso; seguem a política geral de erros da aplicação, mantendo explícito que a Response já foi construída. O Recorder não deve fazer retry automático nesta Sprint.

### Atomicidade, ordenação e concorrência

O par de entradas de um turno é enviado em uma única operação `append_entries(conversation_id, entries)`, com persistência atômica: ambas as entradas são gravadas ou nenhuma é.

A ordenação armazenada usa sequência monotônica por conversa ou identificador sequencial de inserção fornecido pelo backend. Em SQLite, a implementação usa chave sequencial de inserção e transação explícita para o par. Em InMemory, a operação de append protege a alteração composta contra intercalação por meio de sincronização interna.

A garantia limita-se à atomicidade de cada turno e a uma ordem determinística de persistência. Requisições simultâneas para a mesma conversa podem recuperar o mesmo snapshot e terminar em ordem diferente; a sequência persistida reflete a ordem de conclusão/gravação, não necessariamente a ordem de início ou causalidade da conversa. Não se introduz serialização de execução por conversa, lock distribuído ou controle otimista nesta Sprint. InMemory é limitado ao processo; SQLite é armazenamento local e não oferece coordenação distribuída entre nós.

### Persistência inicial

A Sprint 5 fornece implementações InMemory e SQLite do contrato `IMemoryProvider`. A implementação SQLite usa `aiosqlite`, isolada em infraestrutura. A escolha tecnológica não vaza para o Core.

A memória conversacional desta Sprint é armazenamento textual cronológico por conversa. Não inclui RAG, embeddings, sumarização, recuperação semântica, TTL, leases, estado de Lifecycle, nem retomada de esclarecimentos.

## Limites de responsabilidade

- **Application Layer:** fornece a identidade da conversa separadamente do Request e invoca o fluxo inicial; a retomada continua fora do Pipeline.
- **Request:** permanece inalterado e não recebe `conversation_id`.
- **Context:** é imutável e transitório; pode carregar `conversation_id` e uma tupla limitada de `memory_entries`, sem persistir histórico.
- **ContextBuilder:** constrói Context a partir de dados explicitamente fornecidos; não consulta Provider.
- **Pipeline / MemoryRetrievalStep:** recuperam histórico e enriquecem Context; PipelineSteps recebem somente Context.
- **Orchestrator:** coordena ContextBuilder, Pipeline, Executor, ResponseBuilder e IMemoryRecorder por contratos; não interpreta Result.
- **ConversationMemoryRecorder:** aplica política de gravação e converte Request/Result em entradas de memória.
- **IMemoryProvider:** fornece leitura limitada e append atômico por conversa.
- **AIEngine:** projeta memória recuperada como mensagens anteriores e adiciona a mensagem atual por último; não conhece Provider.
- **Interaction Lifecycle:** continua responsabilidade separada da Application Layer, conforme ADR-014 e ADR-020.

## Consequências

### Positivas

- Recuperação e gravação possuem pontos definidos e responsabilidades distintas.
- O Orchestrator coordena exclusivamente por contratos e não interpreta variantes.
- Falhas conhecidas de leitura não derrubam o atendimento; falhas conhecidas de escrita não apagam a Response já produzida.
- O Core permanece independente de SQLite e aiosqlite.
- Atomicidade impede intercalamento parcial de um turno.

### Custos e limitações

- São introduzidos contratos de memória e um Recorder dedicado.
- A execução passa a aguardar I/O assíncrono do Pipeline e do Recorder.
- A concorrência entre turnos simultâneos não garante ordem de início nem causalidade.
- InMemory é volátil e limitado a processo único; SQLite é local, não distribuído.
- Limite por quantidade não assegura limite exato de tokens.
- A retomada de esclarecimentos não reexecuta Pipeline e não recebe memória recuperada por este mecanismo.

## Decisões relacionadas

- [ADR-005 — Abstração de Provedores de Memória](ADR-005-memory-abstraction.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-014 — Interaction Lifecycle](ADR-014-interaction-lifecycle.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-025 — Interpretação de respostas e falhas do AI Provider](ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
- [ADR-026 — Contrato de seleção de Executor](ADR-026-executor-selection-contract.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
