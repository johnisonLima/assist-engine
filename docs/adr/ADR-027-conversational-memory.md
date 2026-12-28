# ADR-027 — Memória Conversacional

**Status:** Aceita  
**Data:** 2026-12-27

## Contexto

As ADRs 005, 012 e 019 estabelecem a abstração de memória, distinguem memória persistente de Context transitório e determinam que a recuperação ocorra por PipelineStep. A Sprint 5 precisa definir modelos, contratos, persistência inicial, política de gravação e limites de concorrência para memória conversacional textual.

A identidade da conversa pertence à fronteira de entrada/Application Layer, não ao Request geral nem ao estado operacional do Interaction Lifecycle. A memória deve funcionar sem acoplar o Core à tecnologia de persistência.

## Decisão

### Identidade e modelos

- `ConversationId` é um Value Object imutável em `core/domain/`, rejeitando identificadores vazios ou compostos apenas por espaços.
- `MemoryEntry` é um modelo imutável em `core/domain/`, contendo papel (`user` ou `assistant`), conteúdo textual e informação sequencial necessária à ordenação.
- `Request` permanece inalterado. A Application Layer/Adapter fornece `ConversationId` separadamente ao Orchestrator.
- `Context` continua imutável e transitório, podendo transportar `conversation_id` e uma tupla limitada de `memory_entries`, sem se tornar armazenamento persistente.

### Portas e responsabilidades

Em `core/memory/`:

- `IMemoryProvider` define leitura e gravação assíncronas:
  - `get_entries(conversation_id, limit) -> tuple[MemoryEntry, ...]`
  - `append_entries(conversation_id, entries) -> None`
- `IMemoryRecorder` define a gravação lógica de um turno coordenada pelo Orchestrator.
- `MemoryProviderError` representa falhas conhecidas na fronteira do Provider.
- `ConversationMemoryRecorder` converte Request/Result em entradas de diálogo e aplica a política definida nesta ADR.

O Orchestrator conhece apenas `IMemoryRecorder`; não conhece `IMemoryProvider`, não interpreta Result e não decide quais variantes serão armazenadas. O Recorder recebe `ConversationId`, Request e Result original de forma opaca, depois da construção da Response pelo ResponseBuilder.

A composição injeta explicitamente o Recorder quando memória conversacional estiver habilitada. Não se deve ocultar dependências por meio de um padrão silencioso. Sem `ConversationId`, não há consulta nem gravação.

### Recuperação

A recuperação é feita por `MemoryRetrievalStep`, um PipelineStep assíncrono que recebe somente Context. Consulta apenas quando Context possui `conversation_id`, usa um limite positivo configurado explicitamente na composição e retorna as N entradas mais recentes em ordem cronológica crescente.

O Step captura apenas `MemoryProviderError`, registra logging estruturado sem conteúdo das mensagens e retorna Context sem histórico. Exceções inesperadas propagam-se para o Pipeline, que aplica `PipelineStepError`. A política inicial é degradação graciosa e não configurável.

### Política de gravação por resultado

Após ResponseBuilder construir Response:

- `SuccessResult`: grava uma entrada user com `request.message` e uma entrada assistant com `result.content`.
- `NegativeResult`: grava o par user/assistant; é uma resposta funcional válida.
- `NeedsInputResult`: grava somente o diálogo textual user/assistant; não persiste `interaction_id`, `continuation_reference`, estado de lifecycle, tentativas ou outros dados operacionais.
- `ControlledFailureResult`: não grava nenhuma das mensagens do turno.
- Exceção inesperada sem Result/Response válidos: não grava.

Essa política pertence exclusivamente ao ConversationMemoryRecorder. Não deve ser replicada no Orchestrator, Pipeline ou Adapter.

### Falhas de gravação

`MemoryProviderError` durante a gravação é registrado sem conteúdo de mensagem e não invalida a Response já construída. Exceções inesperadas não são silenciosamente convertidas em sucesso; seguem o tratamento geral de erros da aplicação, mantendo explícito que a Response já foi construída. Não há retry automático nesta Sprint.

### Limite de histórico

A primeira versão limita por quantidade de entradas, não por tokens. O limite é explícito, positivo e configurado na composição do MemoryRetrievalStep. O Provider retorna as entradas mais recentes em ordem cronológica crescente. Não há limite ilimitado padrão, tokenização, truncamento semântico ou sumarização.

O AIEngine projeta `(*context.memory_entries, request.message)` para o AI Provider. A mensagem atual não é persistida antes da execução; portanto não é duplicada no histórico recuperado.

### Atomicidade, ordenação e concorrência

O par de mensagens de um turno é enviado em uma única operação `append_entries` e persistido atomicamente: ambas as entradas ou nenhuma. A implementação assegura sequência determinística de inserção por conversa.

Requisições simultâneas da mesma conversa podem recuperar o mesmo snapshot e persistir em ordem de conclusão, que pode diferir da ordem de início. A primeira versão não oferece ordenação causal, serialização da execução por conversa, lock distribuído ou coordenação entre processos.

InMemory é volátil e limitado ao processo. SQLite é persistência local, sem garantia de coordenação distribuída entre nós. Essas limitações são aceitas e documentadas nesta Sprint.

### Persistência

A primeira versão fornece implementações InMemory e SQLite. A implementação SQLite usa `aiosqlite`, com transação explícita para o par do turno e chave sequencial de inserção; essa dependência permanece isolada em infraestrutura. O Core depende somente de contratos de memória.

## Fora do escopo

Esta decisão não inclui RAG, embeddings, busca semântica, sumarização, memória de longo prazo estruturada, TTL, leases, estado de Interaction Lifecycle ou retomada de esclarecimentos. A retomada não reexecuta Pipeline; qualquer integração futura de memória nesse caminho exigirá decisão própria da Application Layer.

## Consequências

### Positivas

- Define leitura e gravação da memória sem acoplar o Core a uma tecnologia.
- Preserva a separação entre memória conversacional, Context e Interaction Lifecycle.
- Mantém a política por variante Result fora do Orchestrator.
- Garante atomicidade de cada turno e ordem determinística de persistência.

### Custos e limitações

- Introduz modelos, portas e um Recorder dedicado.
- Torna Pipeline e PipelineSteps assíncronos para permitir I/O de memória.
- A quantidade de entradas não limita tokens com precisão.
- Concorrência entre requisições não garante ordenação de início ou causalidade.
- InMemory não persiste reinícios; SQLite é local e não distribuído.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-005 — Abstração de Provedores de Memória](ADR-005-memory-abstraction.md)
- [ADR-008 — Pipeline composto por PipelineSteps](ADR-008-pipeline-steps.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-014 — Interaction Lifecycle](ADR-014-interaction-lifecycle.md)
- [ADR-019 — Memory Retrieval as Pipeline Step](ADR-019-memory-retrieval-as-pipeline-step.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-025 — Interpretação de respostas e falhas do AI Provider](ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
- [ADR-026 — Contrato de seleção de Executor](ADR-026-executor-selection-contract.md)
