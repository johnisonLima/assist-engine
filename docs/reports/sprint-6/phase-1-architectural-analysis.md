# Sprint 6 — RAG | Fase 1 — Análise Arquitetural

**Data da análise:** 2026-12-30  
**Natureza do documento:** Relatório investigativo independente (não normativo; não constitui ADR nem alteração da documentação oficial).  
**Base de evidências:** Código-fonte e testes em `system/`, documentação arquitetural em `docs/architecture/`, ADRs em `docs/adr/`, planejamento e registros em `docs/sprints/`, `docs/project-status.md` e `README.md`.

---

## Convenção Epistêmica

Ao longo deste relatório, cada afirmação relevante é distinguida segundo sua natureza:

- **[Fato]** — comportamento ou estrutura diretamente verificada no código-fonte, em testes ou em documentos do repositório, com referência de arquivo e linha.
- **[Interpretação]** — leitura arquitetural derivada de fatos observados à luz dos princípios, contratos e ADRs aprovados.
- **[Hipótese]** — possibilidade ou implicação provável que depende de validação técnica ou de definição de escopo.
- **[Em aberto]** — questão arquitetural ou técnica ainda não resolvida, que exige decisão explícita antes da implementação.

---

## 1. Identificação da Sprint

- **Sprint:** Sprint 6 — RAG (Fase 4 — Conhecimento) ([docs/sprints/README.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/README.md#L76-L84))
- **Estado oficial:** Planejada (`docs/sprints/README.md:80`)
- **Pergunta central:** *O Assist Engine consegue responder utilizando conhecimento externo?*
- **Entrega esperada:** *Primeira resposta utilizando documentos externos.*
- **Missões registradas:** Definir a arquitetura, as responsabilidades e os contratos necessários para a capacidade de RAG; implementar a recuperação de conhecimento externo e disponibilizar o contexto recuperado para uso na resposta, conforme as decisões tomadas no planejamento da Sprint.
- **Fase atual:** Fase 1 — Análise arquitetural (exclusivamente investigativa).

---

## 2. Objetivo da Investigação

Compreender, com base na implementação real confrontada com a documentação, como o Assist Engine processa mensagens atualmente e como a capacidade de RAG (*Retrieval-Augmented Generation*) pode ser introduzida sem comprometer:

1. O isolamento do Core e a inversão de dependências (ADR-002, ADR-007).
2. Os contratos e responsabilidades já consolidados entre `Request`, `Context`, `ContextBuilder`, `Pipeline`, `Orchestrator`, `DecisionEngine`, `Executor`, `AIEngine`, `IAIProvider`, `ToolEngine`, `IMemoryProvider`, `IMemoryRecorder` e `ResponseBuilder`.
3. A distinção conceitual entre memória conversacional (ADR-005, ADR-019, ADR-027) e conhecimento externo (RAG).
4. A filosofia de IA como último recurso (ADR-009) e a independência de provedores e canais (ADR-004).

Esta análise **não** define a solução arquitetural definitiva nem propõe código de implementação.

---

## 3. Escopo Analisado

Foram investigados os seguintes domínios:

1. **Arquitetura geral:** camadas, organização física de `system/src/`, direção de dependências, matriz de dependências e dependências proibidas.
2. **Core e contratos:** `Message`, `Request`, `Context`, `Result` e variantes, `Response`, `CapabilityKey`, `CapabilityIntent`, `ConversationId`, `MemoryEntry`, `Executor`, `IDecisionEngine`, `ExecutorSelection`, `ContextBuilder`, `Pipeline`, `PipelineStep` e `ResponseBuilder`.
3. **Orchestrator e fluxo de execução:** ordem sequencial assíncrona, propagação de dados e fronteiras de erro.
4. **AI Engine e AI Provider:** `AIEngine`, `IAIProvider`, `AIProviderRequest`, `AIProviderResponse`, `AIProviderMessage`, enums, exceções e o adaptador `OpenAIProvider`.
5. **Memory Provider:** `IMemoryProvider`, `IMemoryRecorder`, `ConversationMemoryRecorder`, `MemoryRetrievalStep`, `InMemoryMemoryProvider`, `SQLiteMemoryProvider`, `validation.py` e logging.
6. **Tool Engine:** `Tool`, `ToolResult`, `ParameterSpec`, `RetryPolicy`, `ToolRegistry`, `ToolRunner`, `ToolInvocationPort`, `ToolFlow`, `ToolFlowRunner`, `CapabilityBinding`, `ParameterAdapter`, `ToolResultConverter`, `CapabilityRecognizer` e `ToolEngine`.
7. **Composição e isolamento:** `composition_root.py`, `main.py`, `pyproject.toml` e `tests/core/test_core_isolation.py`.
8. **Documentação de referência:** `README.md`, `docs/project-status.md`, `docs/sprints/README.md`, `docs/sprints/sprint-05-memory-provider.md`, documentos de `docs/architecture/` e ADRs pertinentes (005, 009, 012, 019, 027, além do índice em `docs/adr/README.md`).

Não foram inspecionadas implementações de canais, Rule Engine, Business Modules ou Interaction Lifecycle porque **não existem** em `system/src/` ([docs/project-status.md:56](file:///home/john/projectServ/www/projetos/assist-engine/docs/project-status.md#L56)).

---

## 4. Arquivos e Componentes Investigados

### 4.1 Código-fonte e testes (`system/`)

| Área | Arquivo | Papel verificado |
|---|---|---|
| Composição | [composition_root.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L1-L194) | Único ponto que conhece implementações concretas (`OpenAIProvider`, `SQLiteMemoryProvider`, `InMemoryToolRegistry`, `InMemoryCapabilityBindingCatalog`). |
| Entrada | [main.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/main.py#L1-L12) | Encerra com `SystemExit` por ausência de canal de entrada. |
| Config | [pyproject.toml](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml#L1-L22) | Python `>=3.10`; dependências de runtime: `aiosqlite>=0.22.1,<0.23` e `openai>=3.76,<4`. |
| Domain | [context.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/context.py#L1-L25) | `Context` imutável com `capability_intent`, `conversation_id` e `memory_entries` (todos `kw_only`). |
| Domain | [request.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/request.py#L1-L19) | `Request` imutável com `message` e `interaction_id` opcional. |
| Domain | [message.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/message.py#L1-L19) | `MessageRole` (`USER`, `ASSISTANT`) e `Message` imutável. |
| Domain | [response.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L1-L12) | `Response` imutável com `content` e `id` (UUID). |
| Domain | [result.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L1-L40) | `Result` abstrato e 4 variantes (`SuccessResult`, `NegativeResult`, `NeedsInputResult`, `ControlledFailureResult`), sem `data` nem `Generic[T]`. |
| Domain | [capability.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/capability.py#L1-L18) | `CapabilityKey` e `CapabilityIntent[T_co]`. |
| Domain | [conversation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/conversation.py#L1-L15) | `ConversationId` imutável com validação de tipo e não vazio. |
| Domain | [memory_entry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L1-L32) | `MemoryEntry` imutável com `role`, `content` e `sequence: int | None`. |
| Application | [orchestrator.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L1-L53) | `Orchestrator.process(request, conversation_id=None)` assíncrono e sequencial. |
| Application | [decision_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L1-L65) | `ExecutorSelection`, `IDecisionEngine` e `DecisionEngine` síncronos. |
| Application | [executor.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/executor.py#L1-L13) | ABC `Executor` com `async execute(request, context) -> Result`. |
| Application | [capability_recognizer.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/capability_recognizer.py#L1-L21) | Protocolo `CapabilityRecognizer[T_co]` síncrono e sem efeitos colaterais. |
| Application | [ambiguous_intent_executor.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/ambiguous_intent_executor.py#L1-L17) | Executor terminal para múltiplas intenções (`decision.ambiguous_intent`). |
| Pipeline | [context_builder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/context_builder.py#L1-L8) | `ContextBuilder.build(conversation_id=None) -> Context`. |
| Pipeline | [pipeline.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline.py#L1-L51) | `Pipeline.execute(context) -> Context` assíncrono, estritamente sequencial, encapsula falhas em `PipelineStepError`. |
| Pipeline | [pipeline_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline_step.py#L1-L11) | ABC `PipelineStep` com `async execute(context: Context) -> Context`. |
| Pipeline | [response_builder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L1-L7) | `ResponseBuilder.build(result: Result) -> Response` usando apenas `result.content`. |
| Pipeline | [exceptions.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/exceptions.py#L1-L6) | `PipelineError` e `PipelineStepError`. |
| AI | [ai_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L1-L153) | `AIEngine(Executor)` projeta `(*context.memory_entries, request.message)` e converte resposta/erros conhecidos em `Result`. |
| AI | [ai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L1-L69) | `IAIProvider`, `AIProviderMessageRole` (`USER`, `ASSISTANT`), `AIProviderFinishReason`, `AIProviderMessage`, `AIProviderRequest`, `AIProviderResponse`. |
| AI | [exceptions.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/exceptions.py#L1-L26) | Hierarquia `AIProviderError` e 6 subclasses específicas. |
| AI Infra | [openai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L1-L139) | Adaptador Chat Completions usando `AsyncOpenAI`. |
| Memory | [memory_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_provider.py#L1-L43) | ABC `IMemoryProvider` (`get_entries`, `append_entries`). |
| Memory | [memory_recorder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_recorder.py#L1-L21) | ABC `IMemoryRecorder` (`record`). |
| Memory | [conversation_memory_recorder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L1-L38) | Aplica política de gravação por variante de `Result`. |
| Memory | [memory_retrieval_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L1-L41) | Único `PipelineStep` concreto em `system/src/`. |
| Memory | [exceptions.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/exceptions.py#L1-L2) | `MemoryProviderError`. |
| Memory | [logging.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/logging.py#L1-L19) | `log_provider_failure` (registra apenas tipos, sem conteúdo nem IDs). |
| Memory Infra | [in_memory_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/memory/in_memory_provider.py#L1-L41) | Implementação volátil restrita à instância/processo. |
| Memory Infra | [sqlite_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/memory/sqlite_provider.py#L1-L217) | Implementação SQLite via `aiosqlite`, conexão por operação e tabela `memory_entries`. |
| Memory Infra | [validation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/memory/validation.py#L1-L51) | Validação compartilhada entre providers de memória (UTF-8, tipos, limite). |
| Tools | [contracts.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L1-L165) | `Tool`, `ToolInvocationPort`, `ToolSuccessResult`, `ToolFailureResult`, `ToolResult`, `ParameterSpec`, `RetryPolicy`. |
| Tools | [capabilities.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/capabilities.py#L1-L111) | `ToolTarget`, `ToolFlowTarget`, `ParameterAdapter`, `ToolResultConverter`, `CapabilityBinding`, `CapabilityBindingCatalog`. |
| Tools | [registry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L1-L28) | `ToolRegistry` e `InMemoryToolRegistry`. |
| Tools | [runner.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/runner.py#L1-L172) | `ToolRunner` (validação de parâmetros, execução assíncrona e retry). |
| Tools | [invocation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/invocation.py#L1-L16) | `ToolInvocationPortAdapter`. |
| Tools | [flows.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/flows.py#L1-L190) | `FromInput`, `FromStep`, `ToolFlowStep`, `ToolFlow`, `ToolFlowRunner`. |
| Tools | [metadata.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/metadata.py#L1-L61) | `ToolContractError`, `ToolMetadata`, `read_tool_metadata`. |
| Tools | [tool_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/tool_engine.py#L1-L89) | `ToolEngine(Executor)`. |
| Testes | [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py#L1-L58) | Verifica via AST isolamento do Core, de `core.domain` e de `memory_provider`. |
| Testes | [test_conversation_flow.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L1-L216) | Fluxo ponta a ponta de memória + `AIEngine` + gravação. |
| Testes | [test_memory_flow.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_memory_flow.py#L1-L261) | Recuperação/gravação e configuração via `composition_root`. |

### 4.2 Documentação consultada (`docs/` e raiz)

- `README.md`
- `docs/project-status.md`
- `docs/sprints/README.md`, `docs/sprints/sprint-05-memory-provider.md`
- `docs/adr/README.md`, `ADR-005`, `ADR-009`, `ADR-012`, `ADR-019`, `ADR-027`
- `docs/architecture/02-architecture-v1.md`, `03-request-flow.md`, `06-extension-points.md`, `07-project-structure.md`, `09-core-execution-contracts.md`, `10-tool-result-contract.md`, `11-ai-provider-contracts.md`
- `docs/architecture/04-components/`: `04-pipeline.md`, `05-orchestrator.md`, `06-decision-engine.md`, `08-tool-engine.md`, `09-ai-engine.md`, `11-response-builder.md`, `13-architecture-rules.md`
- `docs/architecture/04-components/12-dependencies/`: `05-dependency-matrix.md`, `09-forbidden-dependencies.md`, e fichas `03-pipeline.md`, `04-orchestrator.md`, `05-decision-engine.md`, `07-tool-engine.md`, `08-ai-engine.md`

---

## 5. Descrição da Arquitetura Atual

### 5.1 Organização física e fronteiras de dependência

**[Fato]** Em `system/src/`, o código divide-se em três áreas:

- `system/src/core/` — subpacotes `domain`, `application`, `pipeline`, `ai`, `memory` e `tools`.
- `system/src/infrastructure/` — subpacotes `ai` (`openai_provider.py`) e `memory` (`in_memory_provider.py`, `sqlite_provider.py`, `validation.py`).
- Raiz de `src/` — `composition_root.py` e `main.py`.

Não há diretórios `business_modules/`, `adapters/`, `communication/`, `rules/`, `rag/` ou `knowledge/`.

**[Fato]** O teste [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py#L8-L58) impõe três invariantes estruturais verificadas por AST:

1. Nenhum módulo de `core/` importa `openai`, `sqlite3`, `aiosqlite`, `infrastructure` ou `composition_root` (`L8-L22`).
2. `core/domain/` importa apenas módulos absolutos de `core.domain.*` (`L25-L39`).
3. Apenas módulos de `core/memory/` importam `core.memory.memory_provider` (`L42-L58`).

**[Interpretação]** Essas restrições indicam que, qualquer que seja o desenho de RAG na Sprint 6:
- Modelos de domínio usados em `Context` (se houver) não podem importar `core/rag`, `core/memory`, `core/tools` nem `infrastructure`.
- Dependências externas de armazenamento vetorial, embeddings, parsers ou SDKs de busca devem ficar em `infrastructure/`, atrás de portas/contratos definidos no Core.
- O padrão arquitetural já estabelecido no repositório segue o desenho hexagonal: **porta no `core/<capacidade>/` → adaptador em `infrastructure/<capacidade>/` → montagem em `composition_root.py`**.

### 5.2 Direção de dependências relevantes observadas no código

```text
composition_root
  ├── conhece infrastructure.ai.OpenAIProvider
  ├── conhece infrastructure.memory.SQLiteMemoryProvider
  └── compõe core.*

core.application.orchestrator
  ├── core.application.decision_engine (IDecisionEngine)
  ├── core.domain (ConversationId, Request, Response)
  ├── core.memory (IMemoryRecorder, MemoryProviderError, log_provider_failure)
  └── core.pipeline (ContextBuilder, Pipeline, ResponseBuilder)

core.application.decision_engine
  ├── core.application.capability_recognizer (CapabilityRecognizer)
  ├── core.application.executor (Executor)
  └── core.domain (Context, Request)

core.ai.ai_engine
  ├── core.ai.ai_provider (IAIProvider, AIProviderRequest, ...)
  ├── core.ai.exceptions (AIProviderError e subclasses)
  ├── core.application.executor (Executor)
  └── core.domain (Context, MemoryEntry, Request, Result)

core.memory.memory_retrieval_step
  ├── core.domain (Context)
  ├── core.memory (IMemoryProvider, MemoryProviderError, log_provider_failure)
  └── core.pipeline.pipeline_step (PipelineStep)

core.memory.conversation_memory_recorder
  ├── core.domain (ConversationId, MemoryEntry, MessageRole, Request, Result)
  └── core.memory (IMemoryProvider, IMemoryRecorder)

core.tools.tool_engine
  ├── core.application.executor (Executor)
  ├── core.domain (CapabilityIntent, Context, Request, Result)
  └── core.tools (CapabilityBindingCatalog, ExecutionTarget, ToolFlowRunner, ToolRunner, ...)
```

**[Fato]** Nenhum Executor conhece outro Executor (`AIEngine`, `ToolEngine` e `AmbiguousIntentExecutor` são completamente isolados entre si). Nenhum componente de `core/` importa `infrastructure/`.

### 5.3 Restrições arquiteturais vigentes relevantes para RAG

**[Fato]** As seguintes regras aparecem de forma consistente na documentação e/ou no código:

1. **Isolamento do Core (ADR-002, ADR-007):** Core agnóstico a domínio de negócio e a tecnologias de infraestrutura.
2. **Estratégia única por execução inicial ([02-architecture-v1.md:45](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L45), [05-orchestrator.md:201](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/05-orchestrator.md#L201)):** o `DecisionEngine` seleciona exatamente um `Executor`; o `Orchestrator` não encadeia múltiplos Executors na versão 1.0.
3. **Executores isolados entre si ([09-forbidden-dependencies.md:54-83](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/09-forbidden-dependencies.md#L54-L83)):** `AIEngine` não pode chamar `ToolEngine` nem vice-versa.
4. **IA como último recurso (ADR-009):** mecanismos determinísticos (inclusive "4. Buscas locais e consultas estruturadas" e "5. Pipelines especializados") têm prioridade conceitual antes de IA.
5. **Decision Engine não consulta Memory, RAG, Tools nem serviços externos ([06-decision-engine.md:127,196,207](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/06-decision-engine.md#L127)):** explicitamente proibido nas fichas de componente e de dependência.
6. **RAG explicitamente sem decisão aprovada ([02-architecture-v1.md:198](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L198)):** a documentação registra que RAG é capacidade futura sem contrato aprovado nem definição como estratégia selecionável.
7. **Execução assíncrona estritamente sequencial (ADR-024):** sem `asyncio.gather` ou paralelismo implícito dentro de `Orchestrator` ou `Pipeline`.

---

## 6. Fluxo Atual de Processamento

**[Fato]** O fluxo efetivamente implementado em [orchestrator.py:34-53](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L34-L53) é:

```text
Chamador externo (atualmente apenas testes; main.py não possui canal)
  │
  │  await orchestrator.process(request: Request, conversation_id: ConversationId | None = None)
  ▼
Orchestrator.process
  │
  ├── (1) ContextBuilder.build(conversation_id) [síncrono]
  │         └── retorna Context(capability_intent=None, conversation_id=conversation_id, memory_entries=())
  │
  ├── (2) await Pipeline.execute(initial_context) [assíncrono, sequencial]
  │         └── para cada PipelineStep:
  │               └── current_context = await step.execute(current_context)
  │                   (único step concreto hoje: MemoryRetrievalStep)
  │                     └── se conversation_id is not None:
  │                           await IMemoryProvider.get_entries(conversation_id, limit)
  │                           em MemoryProviderError: loga e segue com ()
  │                           retorna replace(context, memory_entries=entries)
  │                   (validação isinstance(returned_context, Context))
  │                   (exceção inesperada → log + raise PipelineStepError from exc)
  │         └── retorna context final
  │
  ├── (3) DecisionEngine.select_executor(request, context) [síncrono]
  │         ├── executa TODOS os CapabilityRecognizer.recognize(request, context)
  │         ├── 0 intenções → ExecutorSelection(fallback_executor, context)   # tipicamente AIEngine
  │         ├── >1 intenções → ExecutorSelection(ambiguous_intent_executor, context)
  │         └── 1 intenção  → ExecutorSelection(capability_executor, replace(context, capability_intent=intent))
  │
  ├── (4) await selection.executor.execute(request, selection.context) [assíncrono]
  │         ├── se AIEngine:
  │         │     ├── valida isinstance(request.message.content, str)
  │         │     ├── projeta (*context.memory_entries, Message(USER, request.message.content))
  │         │     ├── await IAIProvider.generate(AIProviderRequest)
  │         │     ├── exceções conhecidas → ControlledFailureResult
  │         │     └── resposta COMPLETED não vazia → SuccessResult(content=response.content)
  │         └── se ToolEngine:
  │               ├── lê context.capability_intent
  │               ├── busca CapabilityBinding
  │               ├── parameter_adapter.adapt(intent.payload) [síncrono, sem I/O]
  │               ├── await ToolRunner.run(...) ou await ToolFlowRunner.run(...)
  │               └── result_converter.convert(tool_result) → Result
  │
  ├── (5) ResponseBuilder.build(result) [síncrono]
  │         └── retorna Response(content=result.content)
  │
  ├── (6) se memory_recorder is not None and conversation_id is not None:
  │         └── await IMemoryRecorder.record(conversation_id, request, result)
  │               ├── SuccessResult / NegativeResult / NeedsInputResult → append_entries(user, assistant)
  │               ├── ControlledFailureResult / outras variantes → no-op
  │               └── MemoryProviderError → loga e ignora (Response já construída é devolvida)
  │               └── exceção inesperada → propaga sem carregar a Response
  │
  └── retorna Response
```

### Observações críticas sobre o fluxo

- **[Fato]** `Request` entra apenas no passo (3) `DecisionEngine.select_executor` e no passo (4) `Executor.execute` (e depois no passo (6) `IMemoryRecorder.record`). **Não entra no passo (1) `ContextBuilder` nem no passo (2) `Pipeline`.**
- **[Fato]** O `Orchestrator` nunca interpreta `Result` nem `Context`, apenas encaminha.
- **[Fato]** O fluxo não possui etapa de pós-processamento ou formatação além de `ResponseBuilder.build(result)` (que usa somente `result.content`).

---

## 7. Análise do `Context` (e `Request` / `Result`)

### 7.1 `Context` ([context.py:8-25](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/context.py#L8-L25))

**[Fato]** Estrutura exata implementada:

```python
@dataclass(frozen=True)
class Context:
    capability_intent: CapabilityIntent[object] | None = field(default=None, kw_only=True)
    conversation_id: ConversationId | None = field(default=None, kw_only=True)
    memory_entries: tuple[MemoryEntry, ...] = field(default=(), kw_only=True)

    def __post_init__(self) -> None:
        object.__setattr__(self, "memory_entries", tuple(self.memory_entries))
```

- **[Fato]** É `@dataclass(frozen=True)` — imutável na superfície (embora `capability_intent.payload` seja opaco e possa conter objeto mutável).
- **[Fato]** Não é um dicionário/recipiente genérico: todos os campos são explícitos, tipados e `kw_only=True`.
- **[Fato]** Não contém `request` nem `message`.
- **[Fato]** Não contém nenhum campo para documentos, chunks, fontes ou conhecimento recuperado externamente.
- **[Fato]** Em `test_core_isolation.py:25-39`, qualquer tipo referenciado por `Context` precisa residir em `core/domain/`.
- **[Fato]** `Context` é transformado exclusivamente por `dataclasses.replace(context, ...)` (observado em [memory_retrieval_step.py:41](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L41) e [decision_engine.py:64](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L64)).
- **[Fato]** Não há validação de tipos em execução em `Context.__post_init__` (apenas conversão de `memory_entries` para `tuple`; pendência já registrada como `S5-17` em [sprint-05-memory-provider.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/sprint-05-memory-provider.md#L166)).

**[Interpretação]** O desenho atual do `Context` (ADR-012) **permite explicitamente** adicionar campos tipados e transitórios de execução quando houver necessidade comprovada — como foi feito para `capability_intent` (Sprint 4) e `conversation_id` / `memory_entries` (Sprint 5). O próprio documento [09-core-execution-contracts.md:72](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/09-core-execution-contracts.md#L72) prevê que *"Resultados de RAG poderão ser considerados caso essa capacidade futura seja definida e implementada"*, sem torná-los obrigatórios nem criar um mapa genérico.

### 7.2 `Request` ([request.py:6-19](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/request.py#L6-L19))

**[Fato]** Contém apenas `message: Message` e `interaction_id: str | None = None`. Não possui `conversation_id`, `metadata`, filtros, coleção/base de conhecimento ou qualquer dado de RAG. A especificação [09-core-execution-contracts.md:57](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/09-core-execution-contracts.md#L57) proíbe adicionar `metadata` genérico, `Context` ou histórico em `Request`.

### 7.3 `Result` ([result.py:5-40](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L5-L40)) e `Response` ([response.py:5-12](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L5-L12))

**[Fato]** `Result` possui apenas `content: str` (e `code: str` em `ControlledFailureResult`). `Result.data` e a parametrização genérica `Result[T]` **não estão implementados**. `ResponseBuilder` ([response_builder.py:5-7](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L5-L7)) lê exclusivamente `result.content`.

**[Interpretação]** Caso a Sprint 6 exija retornar **fontes/citações estruturadas** separadas do texto da resposta, o contrato atual de `Result` e `Response` não possui estrutura para transportá-las; na primeira entrega, citações só poderiam aparecer dentro do texto de `content` ou exigiriam decisão própria sobre `Result.data`/`Response`.

---

## 8. Análise do AI Engine e AI Provider

### 8.1 Construção da requisição ao provedor

**[Fato]** Em [ai_engine.py:100-115](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L100-L115):

```python
provider_request = AIProviderRequest(
    messages=(
        *(_to_provider_message(entry) for entry in context.memory_entries),
        AIProviderMessage(
            role=AIProviderMessageRole.USER, content=message.content
        ),
    )
)
```

- **[Fato]** O `AIEngine` **já utiliza `Context`** — especificamente `context.memory_entries` — além de `request.message`. (Não usa apenas `Request.message`, diferentemente de versões históricas anteriores à Sprint 5.)
- **[Fato]** `context.capability_intent` e `context.conversation_id` não são lidos pelo `AIEngine`.
- **[Fato]** Não há nenhum template de prompt, *prompt builder*, instrução de sistema (`system`), delimitador de contexto externo nem citação de documentos no `AIEngine` ou em `OpenAIProvider`.
- **[Fato]** `message.content` é enviado sempre com papel `AIProviderMessageRole.USER`, independentemente de `request.message.role` ([ai_engine.py:111-113](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L111-L113)).

### 8.2 Contrato `IAIProvider` e `AIProviderRequest`

**[Fato]** Em [ai_provider.py:6-69](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L6-L69):

- `AIProviderMessageRole` aceita **apenas** `USER = "user"` e `ASSISTANT = "assistant"`. Não existe `SYSTEM`.
- `AIProviderRequest` contém **apenas** `messages: tuple[AIProviderMessage, ...]` (não vazia).
- `AIProviderResponse` contém `content: str | None` e `finish_reason: AIProviderFinishReason` (`COMPLETED`, `OUTPUT_LIMIT_REACHED`, `CONTENT_FILTERED`, `OTHER`).
- Não há parâmetros de geração (`temperature`, `max_output_tokens`, etc.), nem contagem de tokens/uso, nem suporte a *tool calling* / *function calling* estruturado, nem suporte a embeddings.
- Em [openai_provider.py:63-75](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L63-L75), o adaptador mapeia `USER` e `ASSISTANT` para `ChatCompletionUserMessageParam` e `ChatCompletionAssistantMessageParam` e chama `self._client.chat.completions.create(model=self._model, messages=messages)`.

### 8.3 Tratamento de respostas e falhas

**[Fato]** Em [ai_engine.py:116-153](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L116-L153):

- Exceções conhecidas (6 subclasses específicas de `AIProviderError`) são convertidas em `ControlledFailureResult` com códigos estáveis (`ai_provider_authentication_error`, `ai_provider_rate_limit`, `ai_provider_timeout`, `ai_provider_unavailable`, `ai_provider_invalid_response`, `ai_provider_request_rejected`).
- `finish_reason != COMPLETED` ou `content` vazio/`None`/espaços geram `ControlledFailureResult`.
- `COMPLETED` com texto não vazio gera `SuccessResult(content=response.content)`.
- Exceções inesperadas propagam-se sem conversão.
- Não há categoria específica para *estouro de janela de contexto* (`context_length_exceeded`), pendência já registrada como `S5-01` ([sprint-05-memory-provider.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/sprint-05-memory-provider.md#L102)).

### 8.4 Implicações diretas para RAG

**[Interpretação]**
1. Como o contrato `IAIProvider` não possui papel `system` nem campo de instruções/documentos, o `AIEngine` só teria hoje duas formas imediatas de passar conhecimento recuperado ao provedor: (a) embutir os trechos recuperados na mensagem `user` (o que mistura instrução, contexto externo e pergunta do usuário, aumentando risco de ambiguidade e *prompt injection*), ou (b) evoluir o contrato `AIProviderRequest` / `AIProviderMessageRole` (por exemplo, adicionando instruções de sistema ou suporte a `system`), com impacto também no adaptador `OpenAIProvider` e na documentação normativa [11-ai-provider-contracts.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/11-ai-provider-contracts.md).
2. O problema já aberto **S5-01** (ausência de controle de janela de tokens) é **agravado por RAG**, pois trechos de documentos tendem a ser muito maiores do que turnos curtos de conversa e compartilham o mesmo orçamento de janela do modelo.
3. **[Fato]** `AIEngine` não tem acesso ao `IAIProvider` para embeddings: `IAIProvider` modela apenas geração textual (`generate`).

---

## 9. Análise do Memory Provider

### 9.1 Contratos e ciclo de vida

**[Fato]** A memória conversacional foi estruturada na Sprint 5 ([ADR-027](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-027-conversational-memory.md)) em torno de quatro peças:

1. **Modelos de domínio (`core/domain/`):** `ConversationId` ([conversation.py:5](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/conversation.py#L5)) e `MemoryEntry(role, content, sequence)` ([memory_entry.py:7](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L7)).
2. **Leitura (`core/memory/`):** `IMemoryProvider.get_entries(conversation_id, limit) -> tuple[MemoryEntry, ...]` ([memory_provider.py:16](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_provider.py#L16)), consumida por `MemoryRetrievalStep` ([memory_retrieval_step.py:10](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L10)), que degrada graciosamente em `MemoryProviderError` retornando `memory_entries=()`.
3. **Gravação (`core/memory/`):** `IMemoryRecorder.record(conversation_id, request, result)` ([memory_recorder.py:12](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_recorder.py#L12)), implementado por `ConversationMemoryRecorder` ([conversation_memory_recorder.py:20](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L20)), chamado pelo `Orchestrator` **após** `ResponseBuilder.build(result)`. Grava apenas `SuccessResult`, `NegativeResult` e `NeedsInputResult`.
4. **Infraestrutura (`infrastructure/memory/`):** `InMemoryMemoryProvider` (volátil) e `SQLiteMemoryProvider` (tabela `memory_entries (conversation_id, sequence, role, content)`).

### 9.2 Separação conceitual: Memória Conversacional vs. Conhecimento Externo (RAG)

**[Fato]** Tanto os contratos quanto as ADRs ([ADR-012:14](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-012-context-as-execution-context.md#L14), [ADR-019:75](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-019-memory-retrieval-as-pipeline-step.md#L75), [ADR-027:78](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-027-conversational-memory.md#L78)) excluem explicitamente RAG, embeddings e busca semântica do escopo do `IMemoryProvider`.

| Dimensão | Memória conversacional (atual) | Conhecimento externo / RAG (Sprint 6) |
|---|---|---|
| Chave de consulta | `ConversationId` + `limit` inteiro positivo | Consulta textual/semântica (tipicamente derivada de `Request.message`), eventualmente filtros/escopo |
| Ordenação | Cronológica crescente (`sequence`) | Por relevância/similaridade |
| Escopo | Isolado por conversa | Compartilhado entre conversas (corpus/documentos) ou por base/tenant |
| Ciclo de escrita | Automático por turno concluído (`IMemoryRecorder`) | Ingestão/indexação externa, independente dos turnos de conversa |
| Estrutura do dado | `MemoryEntry(role: user/assistant, content, sequence)` | Trecho/documento + origem/identificador + metadados (e possivelmente score) |
| Política de falha | Degradação graciosa (segue sem histórico) | **[Em aberto]** (seguir sem documentos, recusar ou retornar falha controlada?) |
| Consumo no `AIEngine` | Projetado como turnos `user`/`assistant` anteriores | Não é fala do usuário nem do assistente; é evidência documental externa |

### 9.3 Reutilização sem acoplamento conceitual

**[Interpretação]** **Não é adequado** reutilizar `IMemoryProvider` ou `MemoryEntry` para RAG — forçar documentos externos em `MemoryEntry` violaria o contrato semântico (`role` restrito a `user`/`assistant`, consulta indexada por `ConversationId`, `sequence` cronológica) e acoplaria ingestão documental ao histórico de conversa.

O que **pode** ser reutilizado como **padrão arquitetural** (sem acoplamento de código):
- Separação `core/<capacidade>/` (porta + exceção + logging seguro) ↔ `infrastructure/<capacidade>/` (adaptador) ↔ `composition_root.py`.
- Teste estrutural de isolamento em `test_core_isolation.py` (impedir que outros subpacotes do Core conheçam o provider concreto ou SDK).
- Padrão de logging seguro (registrar apenas tipos/códigos de erro, evitando vazar conteúdo sensível ou credenciais).
- Modelos de domínio imutáveis (`@dataclass(frozen=True)`) em `core/domain/` caso o resultado recuperado trafegue no `Context`.

---

## 10. Análise do Tool Engine

### 10.1 Estrutura e contratos verificados

**[Fato]** O subsistema em `system/src/core/tools/` contém:

- `Tool` (`Protocol`, [contracts.py:94-114](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L94-L114)): exige `tool_id: str`, `parameters_spec: tuple[ParameterSpec, ...]`, `is_retry_safe: bool`, `retry_policy: RetryPolicy`, e `async execute(parameters: Mapping[str, object]) -> ToolResult[object]`.
- `ParameterSpec` ([contracts.py:39-54](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L39-L54)): aceita apenas **classes de runtime não parametrizadas** (`isinstance(None, value)` não pode levantar `TypeError`; tipos como `list[str]` ou `dict[str, object]` são rejeitados).
- `ToolRegistry` / `InMemoryToolRegistry` ([registry.py:7-28](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L7-L28)): registro em memória de `Tool` individuais.
- `ToolRunner` ([runner.py:18-81](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/runner.py#L18-L81)): valida parâmetros, executa a Tool e aplica retry (apenas se `policy.enabled`, `attempt < max_attempts`, `is_retry_safe` e `result.retryable`).
- `ToolInvocationPort` / `ToolInvocationPortAdapter` ([invocation.py:7-16](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/invocation.py#L7-L16)): porta para invocação individual de Tools (pensada para Business Modules, sem consumidores em `system/src/` atualmente).
- `ToolFlow` / `ToolFlowRunner` ([flows.py:75-150](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/flows.py#L75-L150)): sequência linear de Tools com `FromInput` / `FromStep`, sem ramificação, sem loop e sem agregação automática.
- `CapabilityRecognizer` ([capability_recognizer.py:11-21](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/capability_recognizer.py#L11-L21)): protocolo **síncrono e sem efeitos colaterais**.
- `CapabilityBinding` ([capabilities.py:51-77](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/capabilities.py#L51-L77)): liga `CapabilityKey` → `ExecutionTarget` (`ToolTarget` ou `ToolFlowTarget`) + `ParameterAdapter` (**síncrono e sem I/O**) + `ToolResultConverter` (que devolve `Result`).
- `ToolEngine(Executor)` ([tool_engine.py:34-89](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/tool_engine.py#L34-L89)): selecionado pelo `DecisionEngine` quando **exatamente um** `CapabilityRecognizer` retorna uma intenção.

### 10.2 Capacidade e limitações do Tool Engine em relação a RAG

**[Fato]**
- `ToolEngine` é um `Executor` e **não pode chamar o `AIEngine`**, pois executores não podem depender uns dos outros ([09-forbidden-dependencies.md:54-83](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/09-forbidden-dependencies.md#L54-L83)).
- `AIEngine` também **não pode invocar `ToolInvocationPort`** sem nova decisão arquitetural: na matriz [05-dependency-matrix.md:49](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/05-dependency-matrix.md#L49), apenas `Business Modules` consomem `ToolInvocationPort` e `ToolResult`.
- `DecisionEngine` seleciona **uma única estratégia** por execução inicial: se selecionar `ToolEngine` para buscar documentos, não seleciona `AIEngine` para sintetizar a resposta; se selecionar `AIEngine`, não executa `ToolEngine`.
- O `ToolResultConverter` produz diretamente o `Result` final entregue ao `ResponseBuilder` — não alimenta outro `Executor`.
- `DecisionEngine` retorna `AmbiguousIntentExecutor` se mais de um `CapabilityRecognizer` disparar na mesma mensagem ([decision_engine.py:60-61](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L60-L61)).

**[Interpretação]**
- O Tool Engine oferece infraestrutura pronta para **recuperação técnica como capacidade** (execução assíncrona, validação de parâmetros, retry seguro, `ToolResult` separado de `Result`) — o que poderia servir à etapa de *Retrieval* se houver um consumidor capaz de orquestrar *Retrieval + Generation*.
- Contudo, **RAG completo (Retrieval + Generation)** não cabe diretamente no fluxo atual do `ToolEngine` como estratégia única isolada sem quebrar o isolamento entre Executores ou duplicar geração dentro de uma Tool (o que violaria [08-tool-engine.md:72,272](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/08-tool-engine.md#L272), que proíbe Tools/Tool Engine de acessar provedores de IA).
- Já o *retrieval puro* (sem geração) pode coexistir com o Tool Engine ou ser uma porta independente — essa decisão permanece **[Em aberto]** para a fase de design da Sprint 6.

---

## 11. Análise do Pipeline

**[Fato]**
- Contrato de `PipelineStep` ([pipeline_step.py:6-11](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline_step.py#L6-L11)): `async def execute(self, context: Context) -> Context`.
- Execução em `Pipeline.execute` ([pipeline.py:16-51](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline.py#L16-L51)):
  - Aguarda cada Step em sequência estrita (`for step in self._steps: returned_context = await step.execute(current_context)`).
  - Verifica em runtime `isinstance(returned_context, Context)`; caso contrário lança `TypeError` (que vira `PipelineStepError`).
  - Qualquer exceção não tratada pelo Step é registrada com `logger.exception` e encapsulada em `PipelineStepError` (`raise ... from exc`), interrompendo os Steps seguintes.
  - Propaga o `Context` retornado (imutabilidade preservada por convenção e `@dataclass(frozen=True)`).
- Composição ([composition_root.py:88-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L88-L100)): quando `memory` é `None`, a lista de steps é vazia; quando fornecida, contém apenas `[MemoryRetrievalStep(...)]`.

### Limitação estrutural crítica do Pipeline para RAG

**[Fato]** `Pipeline.execute` e `PipelineStep.execute` **não recebem `Request`**, e `Context` **não contém a mensagem do usuário** (`request.message.content`).

**[Interpretação]** Sem acesso à consulta atual (`Request.message`), um `PipelineStep` implementado sobre o contrato atual **não consegue executar uma busca RAG orientada à pergunta do usuário**. Para que um `PipelineStep` realizasse recuperação de conhecimento, pelo menos uma das duas premissas arquiteturais teria de mudar (o que exigiria revisão explícita de ADR-022 e [04-pipeline.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/04-pipeline.md)):
- ou `Context` passaria a carregar a query/mensagem (contrariando a separação estrita atual entre `Request` e `Context`, embora `04-pipeline.md:77` e `09-core-execution-contracts.md:57` mantenham ambos separados);
- ou a assinatura de `Pipeline` / `PipelineStep` passaria a receber informação adicional somente-leitura (alterando o contrato estabelecido na ADR-008/ADR-022/ADR-024);
- ou a recuperação RAG ocorreria fora do `Pipeline` (por exemplo, em outro ponto do fluxo ou dentro de um Executor específico).

**[Fato]** Além disso, a execução do `Pipeline` ocorre **antes** do `DecisionEngine`. Logo, qualquer etapa no `Pipeline` executa mesmo quando a solicitação é atendida por uma estratégia que não usa conhecimento externo (como `AmbiguousIntentExecutor`, `ToolEngine` ou futuro `RuleEngine`), incorrendo em custo/latência desnecessários caso não haja critério de execução seletiva.

---

## 12. Pontos de Integração Identificados

Abaixo estão listados os pontos candidatos observados na arquitetura atual, **sem escolha de solução definitiva** (apenas características, pré-requisitos e impactos factuais):

| Ponto candidato | Mecanismo observado | O que já existe | Limitação / impacto principal |
|---|---|---|---|
| **A. Etapa do Pipeline** (padrão análogo à ADR-019) | `PipelineStep` antes do `DecisionEngine` | `Pipeline` assíncrono, propagação de `Context` imutável, padrão de degradação graciosa em `MemoryRetrievalStep` | **Bloqueio atual:** `PipelineStep` não recebe `Request` nem a pergunta do usuário; executa antes da decisão (custo potencial em requisições sem RAG). |
| **B. Executor dedicado (ex.: RAG / Knowledge Executor)** | Implementação de `Executor` selecionável pelo `DecisionEngine` | Contrato `async execute(request, context) -> Result` recebe `Request` e `Context` completos; `DecisionEngine` retorna `ExecutorSelection` | **Limitação:** pela regra de executores isolados, não pode chamar `AIEngine` diretamente; teria de receber `IAIProvider` (duplicando lógica do `AIEngine` ou quebrando exclusividade de [09-ai-engine.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L1-L288) / `02-architecture-v1.md:223`), ou usar uma composição/abstração compartilhada. |
| **C. Recuperação coordenada pelo `Orchestrator` (pós-decisão ou pré-geração)** | Nova etapa/porta coordenada entre `DecisionEngine` e `Executor` | `Orchestrator` já tem `request`, `context` e coordena `IMemoryRecorder` por contrato | Exige alterar o `Orchestrator` e rever ADR-022 / ADR-026; pode vazar conhecimento sobre qual estratégia precisa de RAG (violando opacidade do `Executor`). |
| **D. Recuperação dentro do `AIEngine` via porta de conhecimento** | `AIEngine` recebe opcionalmente uma porta abstrata de recuperação (ex.: `IKnowledgeRetriever`) | `AIEngine` já recebe `Request` (com a pergunta) e `Context` (com histórico), e só executa quando IA é selecionada | Evita buscar documentos em requisições determinísticas e não muda `Pipeline`, `Orchestrator` nem `DecisionEngine`; porém amplia responsabilidades e dependências permitidas do `AIEngine` ([09-ai-engine.md:166-190](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L166-L190)). |
| **E. `Business Module` como `Executor` usando `ToolInvocationPort`** | Módulo de domínio implementa `Executor` e invoca Tool de busca via `ToolInvocationPort` | `ToolInvocationPort` já existe e retorna `ToolResult` | Não resolve geração de linguagem natural sozinho sem violar a exclusividade de acesso ao `IAIProvider` pelo `AIEngine` (além de Business Modules ainda não existirem). |
| **F. `Tool Engine` para *retrieval* puro** | Tool registrada executa busca documental | `Tool`, `ToolRegistry`, `ToolRunner`, retry seguro (`is_retry_safe`) | Não gera resposta com IA por si só; `ParameterSpec` não aceita tipos parametrizados (`list[str]`); e `ToolEngine` não pode acionar `AIEngine`. |

**[Interpretação]** Qualquer ponto que envolva **geração aumentada com IA** passa inevitavelmente pelo `AIEngine` / `IAIProvider` (porque a arquitetura determina que nenhum outro componente acessa provedores de IA diretamente — [02-architecture-v1.md:223](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L223)) e exige resolver como o conhecimento recuperado entra no `AIProviderRequest` (hoje restrito a `user`/`assistant`, sem `system`).

---

## 13. Divergências entre Documentação e Implementação

Todas as divergências abaixo foram verificadas diretamente contra o código-fonte:

| # | Documento e referência | O que a documentação diz | O que o código faz | Impacto para RAG |
|---|---|---|---|---|
| 1 | [docs/sprints/README.md:36,54](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/README.md#L54) (Sprint 3, D11) | `Pipeline` permanece síncrono e `select_executor` retorna `Executor`. | `Pipeline.execute` e `PipelineStep.execute` são `async` (`pipeline.py:16`, `pipeline_step.py:10`); `select_executor` retorna `ExecutorSelection` (`decision_engine.py:21-24`). | Registro histórico desatualizado (evolução já feita nas Sprints 4 e 5). |
| 2 | [docs/sprints/README.md:47](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/README.md#L47) (D4) | Nota menciona projeção de apenas `Request.message` (com observação da ADR-027). | `AIEngine` projeta `(*context.memory_entries, request.message)` (`ai_engine.py:106-114`). | Relevante para evitar leitura equivocada de que `AIEngine` ignora `Context`. |
| 3 | [09-core-execution-contracts.md:88-93](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/09-core-execution-contracts.md#L88-L93) | `Result[T]` é genérico com `data: T`. | `Result` não é genérico e não declara `data` (`result.py:5-40`), já reconhecido na seção 8 do mesmo documento. | Limita transporte estruturado de fontes/citações fora de `Result.content`. |
| 4 | [04-pipeline.md:12,208](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/04-pipeline.md#L12) | Classifica Pipeline como "Infraestrutura" e permite conhecer "serviços de infraestrutura". | Pipeline reside em `core/pipeline/`; `test_core_isolation.py:8-22` proíbe importar `infrastructure` em qualquer módulo de `core/`. | Novas integrações de RAG não devem importar `infrastructure` dentro do `Pipeline`. |
| 5 | [04-pipeline.md:139,144,239](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/04-pipeline.md#L139) e [03-request-flow.md:57](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/03-request-flow.md#L57) | Diz que a integração do Pipeline e a composição concreta do `ContextBuilder` ainda não estão implementadas / pendentes. | Ambos já estão implementados e compostos em `composition_root.py:88-107` e `orchestrator.py:37-38`. | Apenas defasagem documental. |
| 6 | [05-orchestrator.md:235](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/05-orchestrator.md#L235) | Seção "Ciclo de Vida" diz que a participação do Orchestrator termina quando entrega o `Result` ao `ResponseBuilder`. | Após `ResponseBuilder.build(result)`, `Orchestrator.process` ainda aguarda `IMemoryRecorder.record(...)` (`orchestrator.py:45-51`). | Relevante caso RAG tenha pós-processamento ou registro de fontes/auditoria. |
| 7 | [04-orchestrator.md:112-135](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/06-by-component/04-orchestrator.md#L112-L135) | Usa `IOrchestrator` e sugere que todas as dependências são contratos abstratos; não cita `log_provider_failure`. | Não há `IOrchestrator`, `IPipeline`, `IContextBuilder` nem `IResponseBuilder` (classes concretas); `Orchestrator` importa também `core.memory.logging.log_provider_failure` (`orchestrator.py:6`). | Atenção ao padrão real de abstrações ao introduzir contratos de RAG. |
| 8 | [05-dependency-matrix.md:30-43](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/05-dependency-matrix.md#L30-L43) | Tabela principal não tem colunas para `IAIProvider`, `IMemoryProvider`, `IMemoryRecorder`, `CapabilityRecognizer` nem `ContextBuilder`. | Esses contratos existem e são consumidos no código (parcialmente descritos em prosa abaixo da tabela). | Matriz precisará ser atualizada se novos contratos de RAG forem aprovados. |
| 9 | [05-decision-engine.md:54](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/06-by-component/05-decision-engine.md#L54) | Afirma que o Decision Engine tem "uma única dependência arquitetural aprovada" (`Executor`). | `DecisionEngine` depende também de `CapabilityRecognizer` (`decision_engine.py:5,37`, conforme ADR-018 e seção final da própria ficha). | Pequena inconsistência interna. |
| 10 | [07-tool-engine.md:53,128](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/06-by-component/07-tool-engine.md#L53) | Refere-se a `ITool` e `IToolRegistry`. | O código usa `Protocol` sem prefixo `I`: `Tool` (`contracts.py:94`) e `ToolRegistry` (`registry.py:7`). | Evita erro de referência caso se avalie integração com Tools. |
| 11 | [ADR-019:57](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-019-memory-retrieval-as-pipeline-step.md#L57) e [ADR-027:55](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-027-conversational-memory.md#L55) | Exigem manter explícito que a `Response` já foi construída se ocorrer exceção inesperada na gravação. | `orchestrator.py:45-51` propaga exceções inesperadas sem indicar que a `Response` já existia (pendência `S5-08`). | Mesmo cuidado deverá valer para eventual falha inesperada pós-resposta. |
| 12 | [03-request-flow.md:48](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/03-request-flow.md#L48) e [05-orchestrator.md:155](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/05-orchestrator.md#L155) | Diagramas incluem `Typed Observer` / `Observability` e fluxo de retomada de esclarecimentos. | Não implementados em `system/src/`. | Fluxo real é mais simples do que o diagrama completo. |
| 13 | [README.md:94-112](file:///home/john/projectServ/www/projetos/assist-engine/README.md#L94-L112) | Lista `ChromaDB`, `PostgreSQL`, `SQLAlchemy`, `Redis` e `FastAPI` como visão inicial de tecnologias. | `system/pyproject.toml:10-13` declara apenas `aiosqlite` e `openai`. | Não há banco vetorial nem biblioteca de embeddings instalada. |
| 14 | [02-architecture-v1.md:96](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L96) vs. árvore física | Usa "Application Layer" para a camada *acima* do `Orchestrator` (ADR-014, ADR-020). | `system/src/core/application/` contém o próprio `Orchestrator`, `DecisionEngine`, `Executor`, etc. | Cuidado terminológico ao posicionar ingestão/coordenação de RAG. |

### Comportamento relevante não amplamente destacado fora dos arquivos

- **[Fato]** `Message.__post_init__` ([message.py:16-18](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/message.py#L16-L18)) chama `self.content.strip()` sem verificar `isinstance(self.content, str)`; a verificação de tipo textual acontece no `AIEngine` (`ai_engine.py:101`).
- **[Fato]** `AIProviderMessage.__post_init__` ([ai_provider.py:21-31](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L21-L31)) rejeita qualquer papel que não seja `user`/`assistant` e conteúdo vazio/não textual.
- **[Fato]** `test_core_isolation.py` bloqueia por AST qualquer importação indevida no Core e em `core/domain/`, servindo como salvaguarda automática valiosa para novos pacotes.

---

## 14. Respostas às Questões Arquiteturais

> Todas as respostas refletem exclusivamente as evidências coletadas, **sem** constituir decisão arquitetural definitiva.

### 1. Qual é o ponto arquitetural mais adequado para disponibilizar conhecimento recuperado?

**[Em aberto]** Não há um ponto único que não exija evolução de contrato ou de responsabilidade:
- O **Pipeline** já tem o padrão de enriquecimento assíncrono de `Context` (ADR-019), **mas não recebe `Request`/mensagem do usuário** e executa antes da seleção de estratégia.
- O **AIEngine** já possui `Request`, `Context` e só executa quando IA é selecionada, **mas hoje não tem permissão arquitetural** para acessar fontes externas de conhecimento nem porta de recuperação.
- Um **Executor dedicado** evita alterar o `AIEngine`, **mas esbarra** na proibição de chamar outro Executor e na exclusividade de acesso ao `IAIProvider` pelo `AIEngine`.
- A **coordenação pelo Orchestrator** centralizaria a recuperação pós-decisão, **mas exige** alterar ADR-022/026 e cuidar para não acoplar o Orchestrator a detalhes de estratégia.

### 2. O `Context` atual consegue transportar informações recuperadas sem comprometer suas responsabilidades?

**[Fato]** Hoje **não** possui campo para conhecimento recuperado (`context.py:17-21`).  
**[Interpretação]** Sim, **conceitualmente consegue**, desde que respeite a ADR-012: campo explícito, tipado, imutável, transitório (restrito a uma única execução), usando tipos definidos em `core/domain/` (para respeitar `test_core_isolation.py:25-39`), sem virar um `dict` genérico e sem armazenar o índice/base documental em si.

### 3. O AI Engine está preparado para utilizar informações adicionais?

**[Fato]** Parcialmente. Ele **já lê `Context`** (`context.memory_entries`, `ai_engine.py:106-114`), o que comprova que o padrão `Context → AIEngine → AIProviderRequest` funciona. Entretanto, ele **não está preparado** para conhecimento externo porque:
1. Não há campo de documentos/conhecimento em `Context`.
2. Não há *prompt building* nem separação entre instruções, conhecimento externo e fala do usuário.
3. `IAIProvider` / `AIProviderRequest` aceitam apenas mensagens `user` e `assistant` (sem papel `system`).
4. Não há controle de tamanho/tokens (`S5-01`).

### 4. Quais alterações seriam potencialmente necessárias no contrato do AI Engine?

**[Interpretação]** Dependendo da decisão arquitetural da Sprint 6:
- No `AIEngine`: aceitar e projetar o conhecimento externo (vindo de `Context` ou de uma porta própria, caso decidido) e aplicar formatação/instrução de *grounding* (ancoragem documental).
- Em `AIProviderRequest` / `AIProviderMessageRole` (e consequentemente no `OpenAIProvider`): avaliar a adição de papel `system` ou campo explícito de instruções de sistema, para não misturar contexto documental e instruções confiáveis dentro da mensagem `user`.
- Em `AIProviderError` / `_PROVIDER_FAILURES`: eventualmente distinguir falha por excesso de contexto/tokens (`S5-01`), já que RAG aumenta significativamente o tamanho das requisições.
- Caso se queira devolver fontes estruturadas além de texto livre: evoluir `Result` / `Response` (`Result.data` ou similar).

### 5. Como separar conhecimento externo de memória conversacional?

**[Interpretação]** Mantendo:
- **Contratos/portas distintos** (`IMemoryProvider` permanece exclusivamente para histórico cronológico por `ConversationId`).
- **Modelos de domínio distintos** (`MemoryEntry` permanece `user`/`assistant` + `sequence`; eventual modelo de trecho/documento recuperado não reutiliza `MemoryEntry`).
- **Armazenamento e ciclo de vida distintos** (`IMemoryRecorder` não grava documentos externos no histórico; a ingestão de documentos é fluxo separado do turno conversacional).
- **Projeção distinta no prompt** (evidência documental não deve ser enviada como turno `user` ou `assistant` histórico do diálogo).

### 6. A recuperação de conhecimento deve ser uma responsabilidade independente?

**[Interpretação]** **Sim, há fortes indícios arquiteturais disso.** Na arquitetura hexagonal vigente (ADR-002), cada capacidade externa tem sua porta própria no Core (`IAIProvider`, `IMemoryProvider`, `ToolInvocationPort`) e implementações em `infrastructure/`. Independentemente de quem *consome* a porta (Pipeline, AIEngine, Executor ou Tool), separar **recuperação** (buscar trechos relevantes em uma fonte externa) de **geração** (produzir resposta textual via `IAIProvider`) e de **ingestão/indexação** preserva a independência tecnológica e a testabilidade. O desenho exato da fronteira permanece **[Em aberto]**.

### 7. Como o RAG poderia coexistir com o Tool Engine?

**[Interpretação]** Há três formas conceituais compatíveis em diferentes graus com as regras atuais (nenhuma decidida nesta fase):
1. **Desacoplados:** recuperação RAG em porta própria, independente do `ToolEngine`, enquanto o `ToolEngine` continua focado em ações/capacidades determinísticas disparadas por `CapabilityIntent`.
2. **Retrieval como Tool reutilizável:** uma Tool técnica executa a busca e retorna `ToolResult` (via `ToolInvocationPort` ou `ToolRunner`), reaproveitando validação/retry — mas exigindo um consumidor autorizado para combinar *retrieval* com geração no `AIEngine` (pois `ToolEngine` não chama `AIEngine`).
3. **Convivência via Decision Engine:** consultas puramente de ação vão para `ToolEngine`, consultas que exigem conhecimento + linguagem natural seguem o fluxo de RAG/IA. Atenção: se RAG também usasse `CapabilityRecognizer`, múltiplas intenções simultâneas acionariam `AmbiguousIntentExecutor` (`decision_engine.py:60-61`).

### 8. Como preservar o desacoplamento dos provedores de armazenamento e recuperação?

**[Interpretação]** Seguindo exatamente o padrão já comprovado pelas Sprints 3 e 5:
- Contrato/porta abstrata e exceções próprias em `system/src/core/<capacidade>/` (sem tipos de SDKs externos).
- Implementações concretas (ex.: busca local em arquivos/SQLite, banco vetorial como ChromaDB, APIs externas, fake em memória para testes) em `system/src/infrastructure/<capacidade>/`.
- Instanciação, configuração e injeção exclusivamente em `system/src/composition_root.py`.
- Extensão de `system/tests/core/test_core_isolation.py` para garantir por AST que nenhum SDK/infraestrutura de RAG entre no Core e que apenas os módulos autorizados importem a porta.
- Logging seguro (sem expor conteúdo confidencial dos documentos ou credenciais nos logs).

### 9. Quais componentes atuais podem ser reutilizados?

**[Fato]** Com base no código inspecionado:
- **`Orchestrator`**, **`ContextBuilder`**, **`Pipeline`**, **`ResponseBuilder`**: estrutura de coordenação sequencial assíncrona (com ou sem evolução de contrato, dependendo do ponto escolhido).
- **`Context`** (imutável, `kw_only`) e **`dataclasses.replace`**.
- **`AIEngine`**, **`IAIProvider`**, **`AIProviderRequest`**, **`OpenAIProvider`**: infraestrutura de geração textual já operacional.
- **`DecisionEngine`**, **`ExecutorSelection`**, **`Executor`**: seleção e execução desacoplada por contrato.
- **`ToolRunner`** / **`ToolInvocationPort`** / **`RetryPolicy`**: potencialmente reutilizáveis apenas *se* a recuperação for modelada como Tool.
- **`composition_root.py`**: padrão consolidado de montagem e validação de configuração obrigatória.
- **`test_core_isolation.py`**: mecanismo de verificação arquitetural via AST.
- **`MemoryRetrievalStep` e `ConversationMemoryRecorder`**: **não** para RAG em si, mas como *referência de padrão* (degradação graciosa, logging seguro, suíte comum para providers).

### 10. Quais componentes novos aparentemente seriam necessários?

**[Hipótese]** Dependendo das decisões da próxima fase (sem prejulgar nomes nem estrutura definitiva), uma primeira entrega mínima de RAG tende a precisar de:
1. **Representação de domínio para conhecimento recuperado** (ex.: trecho/documento com texto e referência de origem/identificador).
2. **Porta de recuperação no Core** (e exceção conhecida própria da fronteira), desacoplada de tecnologia.
3. **Mecanismo mínimo de carga/indexação/fonte documental** (fora do fluxo de execução da requisição, ou script/componente de ingestão na camada apropriada).
4. **Adaptador concreto de recuperação em `infrastructure/`** (mais um adaptador em memória para testes).
5. **Mecanismo de integração no fluxo de execução** (que conecta a pergunta do usuário → recuperação → disponibilização ao gerador de resposta).
6. **Montagem de prompt / ancoragem (*grounding*)** no ponto que constrói `AIProviderRequest` (possivelmente acompanhada de evolução para suporte a instruções `system`).
7. **Composição em `composition_root.py`** e testes unitários/integração/isolamento.
8. **Possível evolução de `IAIProvider` / `AIProviderRequest`** caso suporte a `system` (e/ou embeddings) seja aprovado.

---

## 15. Lacunas Identificadas

1. **[Fato]** Não há porta nem adaptador de leitura/ingestão de documentos externos em `system/src/`.
2. **[Fato]** Não há abstração de *embeddings* nem banco vetorial instalado em `system/pyproject.toml`.
3. **[Fato]** `PipelineStep` não tem acesso ao texto da pergunta (`Request.message`).
4. **[Fato]** `AIProviderRequest` não tem papel `system` nem slot separado para instruções e evidências documentais.
5. **[Fato]** Não há gerenciamento de janela de contexto / limite de tokens (`S5-01`).
6. **[Fato]** Não há `Result.data` nem campo de citações/fontes em `Result` ou `Response`.
7. **[Fato]** Não há política definida de seleção geral no `DecisionEngine` (ADR-009 ainda sem critérios gerais implementados; apenas presença/ausência/ambiguidade de `CapabilityRecognizer`).
8. **[Fato]** Não há canal de entrada executável em `main.py` (`S5-10`) — validação ponta a ponta depende de testes automatizados (e teste real opcional da OpenAI ainda pendente: `S5-03`).
9. **[Fato]** Não há estratégia definida de segurança/confidencialidade para dados armazenados externamente (problema análogo a `S5-02`) nem mitigação contra *prompt injection* oriundo de documentos externos.

---

## 16. Riscos e Possíveis Impactos

| Risco | Natureza | Evidência / origem | Impacto potencial |
|---|---|---|---|
| **R1. Confundir memória conversacional com RAG** | Arquitetural | `ADR-012`, `ADR-019`, `ADR-027` | Acoplamento de documentos ao histórico de conversa, perda de isolamento e degradação do prompt. |
| **R2. Quebra do contrato `Pipeline` / `Request` vs `Context`** | Arquitetural | `pipeline_step.py:10`, `context_builder.py:6`, `04-pipeline.md:77` | Inserir `Request` ou a mensagem no `Context` ou no `Pipeline` muda ADR-008/022 e todos os testes/steps futuros. |
| **R3. Aumento de falhas por janela de contexto (S5-01)** | Operacional / Técnico | `sprint-05-memory-provider.md` (`S5-01`), `ai_engine.py:106` | Concatenar histórico + documentos sem orçamento de tamanho/tokens pode travar conversas em `ControlledFailureResult`. |
| **R4. *Prompt injection* indireto e mistura de papéis** | Segurança | `ai_provider.py:6-9` (sem `system`) | Sem separação clara entre instrução confiável, documento externo não confiável e entrada do usuário, um documento pode manipular o modelo. |
| **R5. Execução de RAG em requisições desnecessárias** | Custo / Latência | `orchestrator.py:37-40` (Pipeline antes do Decision Engine) | Se RAG rodar incondicionalmente antes da decisão, chamadas que não exigem conhecimento externo pagarão latência/custo de busca. |
| **R6. Mistura de conteúdo RAG no histórico gravado?** | Integridade | `conversation_memory_recorder.py:31-37` | O Recorder grava `request.message.content` e `result.content` (não o prompt completo), o que **já protege** contra gravar chunks brutos no histórico — mas se o `AIEngine` ou outro componente alterasse `request.message`, esse cuidado seria quebrado. |
| **R7. Duplicação de acesso ao `IAIProvider`** | Arquitetural | `02-architecture-v1.md:223`, `09-ai-engine.md` | Criar um Executor RAG que fale diretamente com `IAIProvider` ou SDK violaria a exclusividade atual do `AIEngine`. |
| **R8. Escopo excessivo / dependência prematura** | Projeto | `pyproject.toml` mínimo (2 deps), `README.md` cita ChromaDB | Adotar banco vetorial pesado e SDK de embeddings antes de validar contratos e a primeira resposta com documentos pode introduzir complexidade desnecessária. |
| **R9. Alucinação ou ausência de política para "documento não encontrado"** | Funcional | `ai_engine.py:128-137` (`SuccessResult` para qualquer texto não vazio) | Sem definição de comportamento quando nenhum documento relevante for encontrado, o modelo pode responder com conhecimento paramétrico como se fosse do documento. |
| **R10. Vazamento de dados de documentos em logs** | Segurança | Padrão de `memory/logging.py` e `ai_engine.py:139-153` | Erros de adaptadores de busca podem incluir trechos de documentos ou caminhos/credenciais se não seguirem o padrão de logging seguro. |

---

## 17. Conclusões

1. **[Fato]** O Assist Engine atual possui uma base modular, fortemente desacoplada, bem testada e com invariantes verificadas automaticamente por AST (`test_core_isolation.py`).
2. **[Fato]** Os contratos atuais **não oferecem** suporte pronto a RAG: não há abstração de conhecimento externo, `PipelineStep` não enxerga a pergunta do usuário, `Context` não transporta documentos recuperados, `AIProviderRequest` não suporta papel `system`, e `Result` não possui `data` para fontes estruturadas.
3. **[Fato]** O `AIEngine` **já consome `Context`** (`context.memory_entries`), demonstrando que o caminho `Context → AIEngine → AIProviderRequest` é factível e coerente com a arquitetura vigente.
4. **[Interpretação]** A principal tensão arquitetural da Sprint 6 não é a escolha de banco vetorial ou biblioteca de embeddings — é **decidir onde acontece a recuperação em relação ao `Pipeline`, ao `DecisionEngine` e ao `AIEngine`**, além de **como o conhecimento recuperado é separado da memória conversacional e entregue ao provedor de IA** (incluindo evolução ou não de `AIProviderRequest`).
5. **[Interpretação]** A arquitetura atual preserva bem a separação entre memória conversacional e conhecimento externo, e oferece um padrão claro (`core/<capacidade>/` ↔ `infrastructure/<capacidade>/` ↔ `composition_root.py`) para introduzir uma nova capacidade sem contaminar o Core.

---

## 18. Recomendações para a Próxima Fase

Antes de qualquer implementação da Sprint 6, recomenda-se que a próxima fase (decisão arquitetural / ADR(s)) responda explicitamente aos seguintes pontos em aberto:

1. **Fronteira conceitual e propriedade dos contratos:** definir a nova capacidade de conhecimento externo (RAG) como independente de `IMemoryProvider`, com porta e exceções próprias no Core e adaptadores em `infrastructure/`.
2. **Ponto de disparo da recuperação no fluxo:** comparar formalmente as alternativas mapeadas na seção 12 (especialmente evolução do `Pipeline`, recuperação no `AIEngine` via porta, coordenação no `Orchestrator` ou estratégia dedicada) considerando:
   - acesso à pergunta do usuário (`Request.message`);
   - custo de executar antes vs. depois do `DecisionEngine`;
   - impacto em ADR-008, ADR-009, ADR-022 e ADR-026;
   - regra de executores isolados e exclusividade de acesso ao `IAIProvider` pelo `AIEngine`.
3. **Contrato do `AIProviderRequest` e estratégia de *prompting*:** decidir se `AIProviderMessageRole` / `AIProviderRequest` evoluirão para suportar instruções `system` (mantendo a fronteira agnóstica a provedor) e como separar claramente instruções, trechos recuperados e pergunta do usuário.
4. **Contrato do dado recuperado e de `Context` / `Result`:** definir o modelo mínimo de trecho/documento recuperado (ex.: conteúdo + referência de origem), se ele trafega em `Context` (via `core/domain/`), e se citações na primeira entrega ficarão apenas no texto de `Result.content` ou exigem decisão sobre `Result.data`.
5. **Política de falhas e ausência de resultados:** definir explicitamente o que acontece quando (a) a fonte falha com erro conhecido, (b) a fonte falha com erro inesperado, e (c) nenhum documento relevante é encontrado.
6. **Escopo mínimo da primeira entrega (MVP da Sprint 6):** decidir se a primeira resposta com documentos externos usará busca determinística/local (sem exigir embeddings ou banco vetorial externo na primeira fatia vertical) antes de evoluir para busca vetorial/semântica.
7. **Orçamento de contexto (S5-01):** definir ao menos um limite explícito de tamanho/quantidade de trechos recuperados (análogo à exigência de `limit` explícito da ADR-027) e considerar a interação com o limite de histórico conversacional.
8. **Segurança e logging:** adotar desde o início o padrão de logging seguro (sem conteúdo de documentos ou credenciais) e tratar documentos externos como dados não confiáveis (mitigação de *prompt injection*).
9. **Saneamento documental oportunista:** ao aprovar as ADRs da Sprint 6, corrigir as defasagens documentais menores identificadas na seção 13 (referências síncronas em `docs/sprints/README.md`, notas antigas em `04-pipeline.md`, `03-request-flow.md`, `05-orchestrator.md`, `05-dependency-matrix.md` e `07-tool-engine.md`).
