# Estrutura do Projeto

Este documento apresenta a estrutura existente do repositório e diferencia os componentes implementados da documentação arquitetural e do planejamento futuro.

A estrutura física é evolutiva. A árvore abaixo é uma representação resumida da estrutura principal do repositório, não uma listagem completa de todos os arquivos e diretórios. Ela reflete o código e os testes presentes em 2027-01-01, com as Sprints 1 a 10 concluídas; componentes planejados não aparecem como se já estivessem implementados.

## Estrutura Atual

```text
.
├── docs/
│   ├── adr/
│   ├── architecture/
│   ├── implementation/
│   ├── project-status.md
│   └── sprints/
└── system/
    ├── pyproject.toml
    ├── src/
    │   ├── __init__.py
    │   ├── composition_root.py
    │   ├── main.py
    │   ├── application/
    │   │   ├── __init__.py
    │   │   ├── chat_service.py
    │   │   └── failures.py
    │   ├── infrastructure/
    │   │   ├── __init__.py
    │   │   ├── sqlite_connection.py
    │   │   ├── ai/
    │   │   │   ├── __init__.py
    │   │   │   └── openai_provider.py
    │   │   ├── cli/
    │   │   │   ├── __init__.py
    │   │   │   ├── __main__.py
    │   │   │   ├── input_validation.py
    │   │   │   ├── logs.py
    │   │   │   ├── session.py
    │   │   │   └── terminal.py
    │   │   ├── data/
    │   │   │   ├── __init__.py
    │   │   │   ├── in_memory_order_repository.py
    │   │   │   ├── sqlite_order_repository.py
    │   │   │   └── validation.py
    │   │   ├── http/
    │   │   │   ├── __init__.py
    │   │   │   ├── app.py
    │   │   │   ├── errors.py
    │   │   │   ├── request_body.py
    │   │   │   ├── routes.py
    │   │   │   ├── schemas.py
    │   │   │   ├── time_limit.py
    │   │   │   ├── web.py
    │   │   │   └── static/
    │   │   │       ├── app.js
    │   │   │       ├── index.html
    │   │   │       └── styles.css
    │   │   ├── knowledge/
    │   │   │   ├── __init__.py
    │   │   │   ├── chunking.py
    │   │   │   ├── document_loader.py
    │   │   │   ├── exceptions.py
    │   │   │   ├── in_memory_retriever.py
    │   │   │   ├── ingestion.py
    │   │   │   ├── knowledge_index.py
    │   │   │   └── text_terms.py
    │   │   ├── memory/
    │   │   │   ├── __init__.py
    │   │   │   ├── in_memory_provider.py
    │   │   │   ├── sqlite_provider.py
    │   │   │   └── validation.py
    │   │   └── tools/
    │   │       ├── __init__.py
    │   │       ├── order_lookup_capability.py
    │   │       └── order_lookup_tool.py
    │   ├── modules/
    │   │   ├── __init__.py
    │   │   └── orders/
    │   │       ├── __init__.py
    │   │       ├── exceptions.py
    │   │       ├── order.py
    │   │       └── order_repository.py
    │   └── core/
    │       ├── __init__.py
    │       ├── ai/
    │       │   ├── __init__.py
    │       │   ├── ai_engine.py
    │       │   ├── ai_provider.py
    │       │   ├── exceptions.py
    │       │   ├── knowledge_grounding.py
    │       │   ├── knowledge_policy.py
    │       │   └── logging.py
    │       ├── application/
    │       │   ├── __init__.py
    │       │   ├── ambiguous_intent_executor.py
    │       │   ├── capability_recognizer.py
    │       │   ├── decision_engine.py
    │       │   ├── executor.py
    │       │   └── orchestrator.py
    │       ├── domain/
    │       │   ├── __init__.py
    │       │   ├── capability.py
    │       │   ├── context.py
    │       │   ├── conversation.py
    │       │   ├── memory_entry.py
    │       │   ├── message.py
    │       │   ├── request.py
    │       │   ├── response.py
    │       │   └── result.py
    │       ├── knowledge/
    │       │   ├── __init__.py
    │       │   ├── exceptions.py
    │       │   └── knowledge_retriever.py
    │       ├── memory/
    │       │   ├── __init__.py
    │       │   ├── conversation_memory_recorder.py
    │       │   ├── exceptions.py
    │       │   ├── logging.py
    │       │   ├── memory_provider.py
    │       │   ├── memory_recorder.py
    │       │   └── memory_retrieval_step.py
    │       ├── pipeline/
    │       │   ├── __init__.py
    │       │   ├── context_builder.py
    │       │   ├── exceptions.py
    │       │   ├── logging.py
    │       │   ├── pipeline.py
    │       │   ├── pipeline_step.py
    │       │   └── response_builder.py
    │       └── tools/
    │           ├── __init__.py
    │           ├── capabilities.py
    │           ├── contracts.py
    │           ├── flows.py
    │           ├── invocation.py
    │           ├── metadata.py
    │           ├── registry.py
    │           ├── runner.py
    │           └── tool_engine.py
    └── tests/
        ├── test_main.py
        ├── test_packaging.py
        ├── application/
        │   ├── test_application_isolation.py
        │   ├── test_chat_service.py
        │   └── test_failures.py
        ├── infrastructure/
        │   ├── test_sqlite_connection.py
        │   ├── ai/
        │   │   ├── test_openai_endpoint.py
        │   │   └── test_openai_provider.py
        │   ├── cli/
        │   │   ├── test_cli_input_validation.py
        │   │   ├── test_cli_isolation.py
        │   │   ├── test_cli_logs.py
        │   │   ├── test_cli_main.py
        │   │   ├── test_cli_session.py
        │   │   └── test_cli_terminal.py
        │   ├── data/
        │   │   ├── test_data_isolation.py
        │   │   ├── test_in_memory_order_repository.py
        │   │   ├── test_order_repositories.py
        │   │   ├── test_sqlite_order_repository.py
        │   │   └── test_validation.py
        │   ├── http/
        │   │   ├── test_app.py
        │   │   ├── test_chat_route.py
        │   │   ├── test_errors.py
        │   │   ├── test_http_isolation.py
        │   │   ├── test_request_body.py
        │   │   ├── test_schemas.py
        │   │   ├── test_time_limit.py
        │   │   ├── test_web.py
        │   │   └── test_web_interface.py
        │   ├── knowledge/
        │   │   ├── test_chunking.py
        │   │   ├── test_document_loader.py
        │   │   ├── test_in_memory_retriever.py
        │   │   ├── test_ingestion.py
        │   │   ├── test_knowledge_index.py
        │   │   └── test_text_terms.py
        │   ├── memory/
        │   │   ├── test_in_memory_provider.py
        │   │   ├── test_memory_providers.py
        │   │   └── test_sqlite_provider.py
        │   └── tools/
        │       ├── test_order_lookup_capability.py
        │       ├── test_order_lookup_tool.py
        │       └── test_tools_isolation.py
        ├── modules/
        │   ├── test_modules_isolation.py
        │   └── orders/
        │       ├── test_order.py
        │       └── test_order_repository.py
        ├── integration/
        │   ├── test_chat_api.py
        │   ├── test_chat_service_lifecycle.py
        │   ├── test_cli.py
        │   ├── test_server.py
        │   ├── test_ai_flow.py
        │   ├── test_conversation_flow.py
        │   ├── test_knowledge_flow.py
        │   ├── test_memory_flow.py
        │   ├── test_openai_redirect.py
        │   ├── test_order_lookup_flow.py
        │   ├── test_order_lookup_invocation.py
        │   ├── test_rag_flow.py
        │   └── test_tool_flow.py
        └── core/
            ├── test_core_isolation.py
            ├── ai/
            │   ├── test_ai_engine.py
            │   ├── test_ai_engine_knowledge.py
            │   ├── test_ai_provider.py
            │   └── test_knowledge_policy.py
            ├── application/
            │   ├── test_decision_engine.py
            │   └── test_orchestrator.py
            ├── domain/
            │   ├── test_capability.py
            │   ├── test_context.py
            │   ├── test_conversation.py
            │   ├── test_memory_entry.py
            │   ├── test_request.py
            │   └── test_result.py
            ├── knowledge/
            │   └── test_knowledge_retriever.py
            ├── memory/
            │   ├── test_conversation_memory_recorder.py
            │   ├── test_memory_provider.py
            │   └── test_memory_retrieval_step.py
            ├── pipeline/
            │   ├── test_context_builder.py
            │   ├── test_pipeline.py
            │   ├── test_pipeline_async.py
            │   ├── test_pipeline_integration.py
            │   ├── test_pipeline_logging.py
            │   ├── test_pipeline_step.py
            │   └── test_response_builder.py
            └── tools/
                ├── test_capabilities.py
                ├── test_contracts.py
                ├── test_flows.py
                ├── test_invocation.py
                ├── test_registry.py
                ├── test_runner.py
                └── test_tool_engine.py
```

## Componentes Implementados

O código-fonte e os testes estão contidos em `system/`.

### `system/src/core/domain/`

Contém os modelos de domínio implementados: `Message`, `Request`, `Context`, `Response`, `Result`, `ConversationId` e `MemoryEntry`. `Context` é um contexto de execução imutável, com `CapabilityIntent` opcional, definido junto a `CapabilityKey` em `capability.py`, além de identidade de conversa e entradas de memória opcionais, preenchidas por `ContextBuilder` e `MemoryRetrievalStep`. `Result` é abstrato e possui quatro variantes; não declara `data`, cuja definição continua pendente.

### `system/src/core/application/`

Contém os contratos `Executor`, `CapabilityRecognizer` e `IDecisionEngine`, além de `ExecutorSelection`, `DecisionEngine`, `AmbiguousIntentExecutor` e `Orchestrator`. O método assíncrono `process` do Orchestrator coordena a execução inicial conforme as [ADR-024](../adr/ADR-024-async-core-execution.md) e [ADR-026](../adr/ADR-026-executor-selection-contract.md). `CapabilityRecognizer` fica nesta camada para que o Decision Engine não precise carregar o subsistema Tools.

### `system/src/core/tools/`

Contém o subsistema Tools:

* `contracts.py` define `Tool`, `ToolResult`, `ParameterSpec`, `ParameterConstraint`, `RetryPolicy` e `ToolInvocationPort`.
* `metadata.py` valida os metadados declarados por uma Tool e define `ToolContractError`. É compartilhado pelo Registry e pelo Runner sem criar ciclo de importação.
* `registry.py` e `runner.py` localizam Tools e fornecem o mecanismo único de validação, execução e nova tentativa.
* `invocation.py` implementa `ToolInvocationPort` delegando a execução ao Runner.
* `flows.py` define o fluxo linear `ToolFlow` e o `ToolFlowRunner`.
* `capabilities.py` define alvos de execução, `ParameterAdapter`, `ToolResultConverter`, `CapabilityBinding` e seu catálogo.
* `tool_engine.py` implementa `ToolEngine`, o Executor assíncrono que executa a capacidade identificada pela intenção.

O pacote não contém Tools concretas; a única existente está em `infrastructure/tools/`.

### `system/src/core/ai/`

Contém a porta `IAIProvider`, com sua requisição, resposta, enums e exceções, e o `AIEngine`, Executor assíncrono que envia por ela o histórico transportado por `Context`, seguido da mensagem atual. Com Knowledge habilitado, o `AIEngine` também depende da porta `IKnowledgeRetriever`:

* `knowledge_policy.py` define `KnowledgePolicy` e `KnowledgeMode`.
* `knowledge_grounding.py` contém os textos fixos, o bloco de evidências e a seção de fontes.

### `system/src/core/knowledge/`

Contém a porta assíncrona e somente de leitura `IKnowledgeRetriever`, seus modelos imutáveis `KnowledgeEvidence`, `KnowledgeRetrievalRequest` e `KnowledgeRetrievalResult`, e `KnowledgeRetrievalError`, conforme a [ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md). O pacote não importa nenhuma outra camada do Core. O Retriever concreto está em `infrastructure/knowledge/`, e o `AIEngine` consome essa porta.

### `system/src/core/memory/`

Contém as portas assíncronas `IMemoryProvider` e `IMemoryRecorder`, `MemoryProviderError`, `MemoryRetrievalStep` — o PipelineStep que adiciona o histórico recente a `Context` — e `ConversationMemoryRecorder`, que armazena cada interação por meio do provider, conforme a [ADR-027](../adr/ADR-027-conversational-memory.md).

### `system/src/application/`

Contém a fronteira da Application Layer, externa ao Core: `IChatService`, contrato usado pelos Adapters, e `ChatService`, que prepara o `Request` e aciona o Orchestrator, conforme a [ADR-035](../adr/ADR-035-http-api-boundary-and-contracts.md). `has_primary_record`, em `failures.py`, informa à fronteira externa se o Pipeline já registrou uma falha. Depende somente do Core. Interaction Lifecycle e `ApplicationOutput` não estão implementados.

### `system/src/infrastructure/ai/`

Contém `OpenAIProvider`, o Adapter que implementa `IAIProvider` com o SDK assíncrono oficial da OpenAI, e sua configuração. O Core não importa esse pacote.

### `system/src/infrastructure/cli/`

Contém o adapter do terminal, conforme a [ADR-036](../adr/ADR-036-cli-boundary-and-contracts.md). Usa somente a biblioteca padrão e não depende de `infrastructure/http/`:

* `__main__.py` é o ponto de entrada, executado por `python -m infrastructure.cli`. É o único módulo que conhece `open_chat_service`; também identifica se a memória está configurada e apresenta as falhas de inicialização.
* `session.py` conduz a conversa pelo contrato `IChatService`, com uma única identidade, e trata as exceções inesperadas.
* `terminal.py` lê as mensagens e neutraliza os caracteres de controle na apresentação.
* `input_validation.py` recusa as entradas inválidas antes da criação de `Message`.
* `logs.py` direciona os registros a um arquivo privado, com rotação e sem as mensagens das exceções.

### `system/src/infrastructure/data/`

Contém `SQLiteOrderRepository` e `InMemoryOrderRepository`, os Providers que implementam `IOrderRepository`, e a validação comum do identificador e dos registros, aplicada durante `find_by_id`, conforme a [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md). O Provider SQLite lê um banco preexistente em modo somente leitura e não cria estrutura; o esquema esperado está no [relatório da Parte 5 da Sprint 7](../reports/sprint-7/part-5-implementation-report.md#2-esquema-esperado). `OrderLookupTool` os consome pela porta.

### `system/src/infrastructure/http/`

Contém o adapter HTTP. É o único pacote que importa FastAPI e Pydantic, disponíveis pela dependência opcional `[api]`:

* `app.py` define `create_app`, a fábrica da aplicação, que abre o serviço de chat na inicialização e o encerra com a aplicação. Conhece somente o contrato `IChatService`.
* `schemas.py` define os contratos JSON `ChatRequest`, `ChatResponse` e `ErrorResponse`, com os limites dos campos e os códigos de erro. Do Core, conhece somente `Response`.
* `routes.py` define `POST /v1/chat`, que traduz a solicitação e aciona o contrato `IChatService`.
* `time_limit.py` cancela o processamento que excede o tempo máximo e aguarda seu término.
* `request_body.py` limita o tamanho do corpo e recusa o que não é UTF-8, antes da leitura do JSON.
* `errors.py` converte erros em `ErrorResponse` e é a fronteira das exceções inesperadas, registradas uma única vez e sem suas mensagens.
* `web.py` entrega os três arquivos de `static/` em rotas explícitas, com os cabeçalhos de segurança da [ADR-037](../adr/ADR-037-web-interface-delivery.md). Não conhece a Application Layer nem o domínio.
* `static/` contém a interface web, em HTML, CSS e JavaScript nativos. Ela é um cliente de `POST /v1/chat` e não acessa nenhum módulo Python.

### `system/src/infrastructure/knowledge/`

Contém a ingestão de documentos locais TXT e Markdown, o índice em memória e o Retriever textual, conforme a [ADR-030](../adr/ADR-030-knowledge-index-lifecycle.md) e a [ADR-033](../adr/ADR-033-textual-retrieval-strategy.md). Depende apenas da biblioteca padrão e de `core/knowledge/`. É montado pelo Composition Root:

* `document_loader.py` lê e normaliza todos os documentos abaixo da raiz configurada, sem seguir links simbólicos. É compatível somente com Linux e recusa a execução em outros sistemas.
* `chunking.py` divide o texto de forma determinística, com tamanho e sobreposição limitados.
* `ingestion.py` define `KnowledgeIngestionConfig` e `ingest_documents`, que retorna itens `KnowledgeEvidence`.
* `exceptions.py` define `KnowledgeIngestionError`.
* `text_terms.py` normaliza textos e extrai os termos comparados pela busca, sem as palavras comuns.
* `knowledge_index.py` define `KnowledgeIndex`, índice invertido e imutável que encontra e ordena as evidências.
* `in_memory_retriever.py` define `InMemoryKnowledgeRetriever`, que implementa `IKnowledgeRetriever` e aplica os limites da requisição.

### `system/src/infrastructure/memory/`

Contém `InMemoryMemoryProvider` e `SQLiteMemoryProvider`, os Adapters que implementam `IMemoryProvider`, além da validação compartilhada de argumentos. O Adapter SQLite usa a conexão compartilhada `SQLiteConnection` e abre uma por operação. Suas limitações conhecidas, incluindo contenção de escrita e armazenamento sem criptografia, estão listadas no [registro da Sprint 5](../sprints/sprint-05-memory-provider.md#pendências-técnicas-e-limitações-identificadas).

### `system/src/infrastructure/tools/`

Contém a Tool do caso de referência da [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md). O pacote não conhece os Providers nem a tecnologia de persistência:

* `order_lookup_tool.py` define `OrderLookupTool`, que consulta `IOrderRepository`, e `OrderLookupData`, que distingue o pedido inexistente.
* `order_lookup_capability.py` define a chave, o payload, o `ParameterAdapter` e o `ToolResultConverter` da capacidade.

### `system/src/infrastructure/sqlite_connection.py`

Contém `SQLiteConnection` e `SQLParameters`, detalhe interno compartilhado pelos adapters SQLite, conforme a [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md); não é uma porta. Cuida da abertura, do encerramento, do cancelamento e da proteção do modo somente leitura, sem SQL, esquema nem modelo de nenhum adapter. O funcionamento está no [relatório da Parte 4 da Sprint 7](../reports/sprint-7/part-4-implementation-report.md), e as limitações, no [registro da Sprint](../sprints/sprint-07-data-provider.md#limitações-e-riscos).

### `system/src/modules/orders/`

Contém o caso de referência da ADR-034: o modelo imutável `Order`, a porta assíncrona `IOrderRepository` e `OrderRepositoryError`. Os Providers estão em `infrastructure/data/`. O pacote contém somente modelo e contratos; não é um Business Module.

### `system/src/composition_root.py`

Lê a configuração do provider e injeta o Adapter no `AIEngine`. `compose_knowledge` lê a configuração de Knowledge, ingere os documentos, constrói o índice e retorna o Retriever e a `KnowledgePolicy`, que `compose_ai_engine` repassa ao `AIEngine`; sem eles, Knowledge fica desabilitado. `compose_tools` compõe o subsistema Tools sobre um único `ToolRunner` e rejeita Tools ou capacidades duplicadas, bem como alvos que façam referência a Tools não registradas. `compose_order_lookup` recebe um `IOrderRepository` e fornece a Tool de consulta de pedido e seu Binding. `compose_application` conecta esse subsistema, os reconhecedores e um Executor alternativo ao Decision Engine e ao `Orchestrator`. `compose_sqlite_memory` lê o caminho do banco de dados e o limite do histórico; quando a memória é fornecida, o Pipeline inclui `MemoryRetrievalStep` e o `Orchestrator` recebe `ConversationMemoryRecorder`, ambos usando o mesmo provider. Caso contrário, o Pipeline não possui etapas e nada é registrado. `open_chat_service` compõe o serviço de chat de produção e encerra o cliente da OpenAI ao final; a aplicação HTTP controla sua duração.

### `system/src/core/pipeline/`

Contém a implementação inicial do Pipeline e seus componentes de suporte:

* `Pipeline` executa uma sequência ordenada de `PipelineStep`, propaga o `Context` retornado e encapsula falhas das etapas em `PipelineStepError`.
* `PipelineStep` é um contrato abstrato implementado. A única implementação concreta em `system/src/` é `MemoryRetrievalStep`; a suíte de testes fornece etapas de teste.
* `ContextBuilder` cria o `Context` inicial com o `ConversationId` opcional recebido.
* `ResponseBuilder` constrói uma `Response` a partir de `Result.content`.
* `exceptions.py` e `logging.py` fornecem as exceções e o registro de eventos do Pipeline.

O Orchestrator coordena esses componentes, conforme registrado na [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). O Pipeline não depende do Orchestrator.

### `system/tests/`

Contém testes pytest para os componentes do Core, o Adapter OpenAI sobre um transporte HTTP simulado, a ingestão e a divisão de documentos em trechos, o índice e o Retriever textual, o fluxo integrado da ingestão à recuperação, o AI Engine com Knowledge e a conversa completa sobre documentos reais com AI Provider simulado, os Memory Providers sob uma suíte compartilhada de comportamento, o fluxo integrado de IA com um seletor de Executor substituto, o fluxo integrado de recuperação e gravação de memória, o fluxo completo de conversa com `AIEngine` sobre um AI Provider simulado e o fluxo integrado de Tools com o Decision Engine real, a conexão SQLite compartilhada, os Providers de pedidos sob uma suíte comum, a Tool de consulta de pedido e seu fluxo integrado com os dois Providers, e o contrato e o isolamento de `modules/`. Um teste opcional chama a API real da OpenAI.

### `system/pyproject.toml` e `system/src/main.py`

`pyproject.toml` configura o pacote Python, as dependências do SDK OpenAI e de `aiosqlite`, além das dependências opcionais da API HTTP, em `[api]`, e de desenvolvimento, em `[dev]`, que inclui `[api]`. Também declara os arquivos da interface web, que não são Python, como parte do pacote. `main.py` é a inicialização oficial da API e da interface web: inicia o Uvicorn com `create_app` e `open_chat_service`, sem compor nada por conta própria.

## Documentação da Arquitetura

A árvore `docs/` contém especificações arquiteturais, ADRs, o estado do projeto e os registros das Sprints. Esses documentos descrevem tanto a arquitetura aprovada e as capacidades planejadas quanto a implementação atual. Sua existência não significa que todos os componentes descritos já possuam código-fonte em `system/src/`.

Em particular, os documentos de arquitetura abrangem componentes e contratos ainda não implementados, incluindo Rule Engine, adaptadores de canal, Business Modules e o ciclo de vida da interação. No caso de RAG, os contratos de Knowledge, o papel SYSTEM do provider, a ingestão documental, o índice, o Retriever e a integração com o `AIEngine` estão implementados.

## Fluxos Atuais

O fluxo atual do Core é:

```text
Request → Orchestrator → Response
              ├── ContextBuilder → Context inicial
              ├── Pipeline → PipelineSteps ordenados → Context final
              ├── IDecisionEngine.select_executor(Request, Context) → ExecutorSelection (Executor + Context)
              ├── await ExecutorSelection.executor.execute(Request, ExecutorSelection.context) → Result
              ├── ResponseBuilder → Response
              └── await IMemoryRecorder.record(ConversationId, Request, Result), quando há memória e identidade
```

Quando o Executor selecionado é `AIEngine`, ele aguarda `IAIProvider`, implementado por `OpenAIProvider`. Quando é `ToolEngine`, executa uma Tool ou um ToolFlow por meio do `ToolRunner` compartilhado. A API HTTP aciona esse fluxo pelo `ChatService` e, na composição de produção, sempre seleciona o `AIEngine`; o `ToolEngine` é executado somente nos testes.

## Trabalho Planejado

O trabalho futuro é acompanhado no [planejamento das Sprints](../sprints/README.md). As Sprints 1 a 10 estão registradas como concluídas, e as Sprints 11 a 15 estão planejadas. Componentes e capacidades planejados não são incluídos na árvore de código-fonte atual até que sejam implementados.

Para a Sprint 7, a [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md) aprovou os locais em `system/src/`, e todos já existem: o contrato em `modules/orders/`, a conexão compartilhada, os Providers em `infrastructure/data/` e a Tool em `infrastructure/tools/`. A validação final está no [relatório da Parte 7](../reports/sprint-7/part-7-final-validation-report.md).

Este documento deve ser atualizado quando a estrutura do repositório mudar, mantendo a distinção entre a implementação atual, as especificações arquiteturais e os planos futuros.
