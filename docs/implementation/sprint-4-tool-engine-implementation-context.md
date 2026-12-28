# Contexto de implementação — Sprint 4: Tool Engine

**Estado:** arquitetura consolidada; implementação concluída, conforme o [registro da Sprint 4](../sprints/sprint-04-tool-engine.md)

**Escopo:** referência de transferência para o Agent implementador

Este documento reúne o contexto necessário para implementar a Sprint 4 sem depender do histórico de conversas. As decisões arquiteturais detalhadas continuam nas ADRs e especificações referenciadas ao final. Se houver divergência, não altere silenciosamente contratos: reúna evidências e proponha uma resolução antes de implementar a parte afetada.

## 1. Objetivo e estado atual

A Sprint 4 implementa execução determinística de capacidades técnicas por uma Tool individual ou por um ToolFlow linear. O Tool Engine implementa `Executor` e devolve `Result`; Tools produzem `ToolResult`. Business Modules podem invocar Tools individuais por `ToolInvocationPort`, reutilizando o mesmo mecanismo técnico, sem conhecer Tool Engine ou ToolFlow.

O parágrafo a seguir registra o estado anterior à implementação; o estado atual está em [Estado do Projeto](../project-status.md).

A Sprint 4 ainda não foi implementada. A árvore observada contém as Sprints 1 a 3, não inclui contratos ou componentes de Tools, e não contém implementação concreta do Decision Engine. `Context` está implementado como dataclass vazia. O código de `IDecisionEngine` ainda declara retorno `Executor`, embora a ADR-026 aprove `ExecutorSelection`. O Orchestrator e `Executor` já são assíncronos conforme ADR-024.

Antes de editar, o Agent deve inspecionar novamente o estado real do código, testes, ADRs e estrutura. Não presumir que os módulos propostos abaixo já existam.

## 2. Responsabilidades e dependências

| Componente | Responsabilidade | Não deve fazer |
|---|---|---|
| Orchestrator | Chamar seleção síncrona, aguardar Executor e encaminhar `Result`. | Selecionar Tool, ler Binding ou interpretar `ToolResult`. |
| Decision Engine | Coordenar recognizers, selecionar exatamente um Executor e produzir `ExecutorSelection`. | Executar Tools, interpretar payload concreto ou depender de implementação concreta do Tool Engine. |
| CapabilityRecognizer | Reconhecer uma intenção de forma síncrona e sem efeito colateral. | Selecionar Executor ou executar capacidade. |
| Tool Engine | Resolver intenção, Binding e destino; coordenar adaptação/execução/conversão. | Fazer retry, executar regras de negócio ou coordenar o fluxo global. |
| CapabilityBindingCatalog | Consultar Binding por `CapabilityKey`, rejeitando chaves duplicadas na composição. | Registrar Tools ou executar capacidades. |
| ParameterAdapter | Validar e transformar payload opaco em `Mapping[str, object]` ou falha controlada. | I/O, retry, lookup ou lógica de negócio. |
| ToolFlowRunner | Resolver parâmetros e executar etapas em sequência. | Implementar retry ou validar `ParameterSpec`. |
| ToolRunner | Lookup, validação estrutural de parâmetros, execução individual, retry e validação do retorno. | Conhecer Request, Context, Binding, Flow ou Result. |
| ToolRegistry | Registrar e localizar Tools individuais por ID. | Registrar Binding/Flow ou executar retry. |
| ToolResultConverter | Converter o resultado técnico final da capacidade em `Result`. | Receber Request/Context sem necessidade ou delegar semântica ao Tool Engine. |
| ToolInvocationPort | Contrato assíncrono para invocação de uma Tool individual. | Expor Flow, Registry, Runner ou Tool concreta. |
| Composition Root | Construir dependências, verificar unicidade e referências configuradas e injetar componentes. | Introduzir framework de DI ou lógica de execução. |

`Tool` e `ToolInvocationPort` são Protocols. `Executor` e `IDecisionEngine` permanecem nos contratos existentes do projeto (atualmente ABCs); não trocar ABC por Protocol por conveniência. Async não implica concorrência: ToolFlows são sequenciais.

## 3. Contratos

### 3.1 Fundamentos de Tool

Use Python 3.10 como mínimo. Para o alias genérico de resultado, use `TypeAlias`, `Union` e `TypeVar`, compatíveis com a versão mínima, e confirme a anotação `ToolResult[object]` no ambiente Python 3.10 do projeto.

```python
T_co = TypeVar("T_co", covariant=True)
T = TypeVar("T")

@dataclass(frozen=True)
class ToolSuccessResult(Generic[T_co]):
    data: T_co | None = None

@dataclass(frozen=True)
class ToolFailureResult:
    code: str
    message: str
    retryable: bool

ToolResult: TypeAlias = Union[ToolSuccessResult[T], ToolFailureResult]

@dataclass(frozen=True)
class ParameterSpec:
    name: str
    expected_type: type
    required: bool = True

@dataclass(frozen=True)
class RetryPolicy:
    enabled: bool = False
    max_attempts: int = 1
    interval_seconds: float = 0.0
    backoff_multiplier: float = 1.0

class Tool(Protocol):
    @property
    def tool_id(self) -> str: ...
    @property
    def parameters_spec(self) -> tuple[ParameterSpec, ...]: ...
    @property
    def is_retry_safe(self) -> bool: ...
    @property
    def retry_policy(self) -> RetryPolicy: ...
    async def execute(
        self, parameters: Mapping[str, object]
    ) -> ToolResult[object]: ...
```

Validar `code` e `message` como strings não vazias; `retryable`, `enabled` e `required` como booleanos estritos; `expected_type` como classe concreta; schema sem nomes duplicados; IDs não vazios; limites numéricos válidos e finitos. `bool` não passa como `int`. Tipos subscritos como `list[str]` não são aceitos: `list` verifica apenas a classe externa. `frozen=True` é imutabilidade superficial; não copiar profundamente payloads.

`ToolResult` é técnico e independente de `Result`. Exceções inesperadas não viram `ToolFailureResult` automaticamente.

### 3.2 Infraestrutura

```python
class ToolRegistry(Protocol):
    def get(self, tool_id: str) -> Tool | None: ...

class ToolInvocationPort(Protocol):
    async def invoke(
        self,
        tool_id: str,
        parameters: Mapping[str, object],
    ) -> ToolResult[object]: ...

class ToolRunner:
    async def run(
        self,
        tool_id: str,
        parameters: Mapping[str, object],
        override_retry_policy: RetryPolicy | None = None,
    ) -> ToolResult[object]: ...
```

`InMemoryToolRegistry` tem `register(tool)` e `get(tool_id)`; rejeita ID vazio e duplicata. Runner captura metadados uma vez por chamada, confirma que o ID da Tool ainda corresponde ao solicitado, valida chaves string não vazias antes de comparações, desconhecidas, obrigatórias e tipos. O override é validado e substitui a política da Tool quando não for `None`.

Retry ocorre somente se a política efetiva estiver habilitada, houver tentativas restantes, `is_retry_safe` for verdadeiro e a falha for `ToolFailureResult(retryable=True)`. `max_attempts` inclui a primeira execução imediata. O atraso antes da nova tentativa é `interval_seconds * backoff_multiplier ** (attempt - 1)`. Overflow, resultado não finito ou atraso negativo produz `ToolContractError`, sem nova tentativa. Exceção inesperada da Tool propaga e não é repetida.

`ToolInvocationPortAdapter.invoke` apenas delega ao Runner. Business Modules recebem apenas a porta. A composição deve compartilhar uma instância de ToolRunner entre Tool Engine, ToolFlowRunner e o adapter da porta.

### 3.3 Intenção e binding

`CapabilityKey` é `NewType("CapabilityKey", str)`. Coloque `CapabilityKey` e `CapabilityIntent[T_co]` em módulo estável de domínio, por exemplo `core/domain/capability.py`, para Context importar os contratos de dados sem depender de `core.tools`.

```python
@dataclass(frozen=True)
class CapabilityIntent(Generic[T_co]):
    capability_key: CapabilityKey
    payload: T_co

@dataclass(frozen=True)
class Context:
    capability_intent: CapabilityIntent[object] | None = None

class CapabilityRecognizer(Protocol[T_co]):
    def recognize(
        self, request: Request, context: Context
    ) -> CapabilityIntent[T_co] | None: ...
```

O campo do Context é opcional e imutável. O Decision Engine não interpreta o payload. Recognizers são síncronos e fornecidos pela Composition Root; não existe Intent Engine independente.

`CapabilityBinding` contém chave, destino, adapter e conversor. `CapabilityBindingCatalog.get(key)` busca Binding; a implementação em memória rejeita chave duplicada. `ParameterAdapter.adapt(payload: object)` retorna `Mapping[str, object]` ou `ToolFailureResult`; adapter concreto verifica o tipo de payload e realiza transformação estrutural síncrona, sem I/O.

Zero reconhecimentos segue fallback conforme ADR-009. Uma intenção seleciona o Executor apropriado e segue no Context. Mais de uma seleciona `AmbiguousIntentExecutor`, sem executar capacidade; esse Executor terminal produz `ControlledFailureResult(code="decision.ambiguous_intent")` pela interface geral de Executor.

### 3.4 ToolFlow e destino

`ExecutionTarget` é `ToolTarget | ToolFlowTarget`. `ToolTarget` contém `tool_id`; `ToolFlowTarget` contém o fluxo imutável. Esta escolha evita um catálogo de Flow separado nesta versão.

```python
@dataclass(frozen=True)
class FromInput:
    key: str

@dataclass(frozen=True)
class FromStep:
    step_id: str
    key: str

ParameterSource: TypeAlias = FromInput | FromStep

@dataclass(frozen=True)
class ToolFlowStep:
    step_id: str
    tool_id: str
    parameter_mapping: Mapping[str, ParameterSource]
    retry_policy: RetryPolicy | None = None

@dataclass(frozen=True)
class ToolFlow:
    flow_id: str
    steps: tuple[ToolFlowStep, ...]
    output_step_id: str | None = None
```

Validar IDs não vazios, Flow e tupla de etapas não vazios, `step_id` único por Flow, `output_step_id` existente e `FromStep` apontando apenas a etapa anterior. Copiar o mapping de entrada e protegê-lo por `MappingProxyType`; suas fontes também são frozen. A imutabilidade segue superficial.

O Flow é linear, sequencial e determinístico: sem paralelismo, ramificações, loops, condições ou Flow aninhado. `FromInput` lê os dados iniciais. `FromStep` lê `ToolSuccessResult.data`, que deve ser Mapping e conter a chave. Valor ausente, dados `None`/não-Mapping ou resolução impossível retorna `ToolFailureResult(code="tool_flow.parameter_resolution_failed", retryable=False)`. Se a chave existe e seu valor é `None`, encaminhar ao Runner para validação de tipo.

ToolFlowRunner resolve parâmetros e chama ToolRunner em cada etapa. Falha interrompe o Flow. Retry fica no Runner e limita-se à etapa corrente. `output_step_id=None` seleciona a última etapa; caso contrário, o resultado final é o resultado daquela etapa, sem agregação automática.

Durante a composição, validar que toda `tool_id` referenciada por etapas esteja no ToolRegistry. Essa verificação pertence à Composition Root: construir Registry primeiro, validar todas as referências de cada `ToolFlowTarget` ao montar bindings e falhar a composição se houver destino ausente. ToolFlowRunner não recebe Registry só para repetir essa validação.

### 3.5 Conversão e Tool Engine

```python
class ToolResultConverter(Protocol):
    def convert(self, result: ToolResult[object]) -> Result: ...

class ToolEngine(Executor):
    async def execute(self, request: Request, context: Context) -> Result: ...
```

Tool Engine: valida intenção, busca Binding, adapta payload, despacha para ToolRunner ou ToolFlowRunner e converte o `ToolResult` final pelo conversor do Binding. `ToolResultConverter` é síncrono, específico da capacidade e não recebe Request/Context sem necessidade. Exceções inesperadas propagam.

Existe uma fronteira importante:

- Antes de haver `ToolResult` (intenção ausente/inválida ou Binding ausente), Tool Engine retorna diretamente `ControlledFailureResult`; não fabrica um resultado técnico para conversão.
- Se a falha já está em `ToolResult` (adaptação, ToolRunner ou resolução de Flow), ela obrigatoriamente passa pelo `ToolResultConverter` do Binding.

O Tool Engine implementa Executor, não seleciona a estratégia e não inventa conversão de resultados técnicos.

### 3.6 ExecutorSelection e Orchestrator

```python
@dataclass(frozen=True)
class ExecutorSelection:
    executor: Executor
    context: Context

selection = decision_engine.select_executor(request, context)
result = await selection.executor.execute(request, selection.context)
```

`select_executor` é síncrono e retorna `ExecutorSelection`; Executor e Orchestrator são assíncronos conforme ADR-024. O Decision Engine escolhe exatamente um Executor. O Orchestrator não conhece contratos internos de Tools.

## 4. Códigos de falha

| Código | Produtor | Tipo / retry |
|---|---|---|
| `decision.ambiguous_intent` | AmbiguousIntentExecutor | `ControlledFailureResult` |
| `capability.intent_missing` | Tool Engine | `ControlledFailureResult` |
| `capability.invalid_intent` | Tool Engine | `ControlledFailureResult` |
| `capability.binding_not_found` | Tool Engine | `ControlledFailureResult` |
| `invocation.invalid_parameters` | ParameterAdapter ou ToolRunner | `ToolFailureResult`, não retryable |
| `invocation.tool_not_found` | ToolRunner | `ToolFailureResult`, não retryable |
| `tool_flow.parameter_resolution_failed` | ToolFlowRunner | `ToolFailureResult`, não retryable |
| `ai_empty_response` | AI Engine | `ControlledFailureResult`, ADR-025; fora de Tools |

O conversor do Binding traduz todo `ToolResult` final, incluindo falhas não retryable. Exceções inesperadas mantêm o mecanismo geral de exceções.

## 5. Organização de arquivos proposta

Validar os caminhos durante a implementação. Agrupar contratos por responsabilidade e evitar um arquivo por dataclass.

```text
system/src/core/domain/capability.py       # CapabilityKey e CapabilityIntent
system/src/core/domain/context.py          # Context e intenção opcional
system/src/core/application/decision_engine.py
                                            # contrato/implementação de seleção, ExecutorSelection
system/src/core/tools/contracts.py         # Tool, ToolResult, specs, policy, portas
system/src/core/tools/registry.py          # protocolo e Registry em memória
system/src/core/tools/runner.py            # ToolRunner e ToolContractError
system/src/core/tools/invocation.py        # ToolInvocationPortAdapter
system/src/core/tools/capabilities.py      # recognizer, adapter, binding e catálogo
system/src/core/tools/flows.py             # fontes, steps, Flow, destinos, FlowRunner
system/src/core/tools/tool_engine.py       # Executor Tool Engine
system/src/composition_root.py             # composição explícita
system/src/infrastructure/tools/           # Tools concretas com I/O, se implementadas
```

Contracts de domínio não importam Runner, Registry, Binding ou ToolFlow. `core/tools` pode depender de modelos estáveis do domínio, mas `core/domain` não depende de `core/tools`. Infraestrutura depende das portas do Core; Composition Root instancia e conecta concretos. Ajuste a granularidade após inspecionar dependências reais, sem criar ciclo.

## 6. Ordem de implementação

1. **Fundamentos e Context:** contratos Tool, resultados, ParameterSpec, RetryPolicy, CapabilityIntent e Context. Alinhar a tipagem do alias em Python 3.10.
2. **Registry e ToolRunner:** registro, validação, execução, retry e erros de contrato.
3. **ToolInvocationPort:** adapter de delegação e comprovação de reutilização do Runner.
4. **Binding e reconhecimento:** catálogo, adapter, recognizers, `ExecutorSelection`, Decision Engine e executor terminal de ambiguidade.
5. **ToolFlow e conversor:** contratos de Flow/destinos, resolução e testes isolados; manter retry no Runner.
6. **Tool Engine e composição:** despacho, validação antecipada das Tools dos Flows, integração e Composition Root.

Testar cada incremento antes de avançar. Documentação normativa deve ser alinhada antes ou junto da fase correspondente. Não implementar contratos provisórios divergentes.

## 7. Estratégia de testes

- **Contratos/Context:** valores válidos e inválidos, tipos booleanos estritos, finitude numérica, imutabilidade, `ToolResult[object]` em Python 3.10.
- **Registry:** registro, lookup, ID vazio e duplicata.
- **Runner:** Tool inexistente, metadados inconsistentes, chaves inválidas, ausentes/desconhecidas, tipo incompatível, bool/int e retorno inválido.
- **Retry:** política desligada, tentativas totais, backoff, override, segurança, retryability, exceções e overflow; substituir sleep/clock para evitar espera real.
- **Porta:** delegação exata, retorno/exceção propagados e ausência de API de Flow.
- **Bindings/recognizers/Decision Engine:** duplicatas, zero/uma/múltiplas intenções, ambiguidade terminal, Context atualizado e payload opaco.
- **Flow:** IDs/refêrencias inválidos, Mapping isolado, resolução Input/Step, None e estrutura inválida, output step, interrupção e retry só na etapa corrente.
- **Conversor/Tool Engine:** conversão de sucesso e falha, falhas anteriores a ToolResult, destinos individuais/Flow e exceções propagadas.
- **Integração:** Decision Engine → ExecutorSelection → Orchestrator → Tool Engine → Result; ToolInvocationPort e Tool Engine usando o Runner compartilhado; validação de Flow referenciando Tool ausente; isolamento de imports.

## 8. Riscos e mitigação

| Prioridade | Risco | Mitigação |
|---|---|---|
| Alta | Código diverge de ExecutorSelection e Context documentados. | Alinhar antes da integração; atualizar testes existentes. |
| Alta | ToolResult virar Result ou falha técnica ignorar conversor. | Preservar fronteira de duas categorias acima. |
| Alta | Retry duplicado no FlowRunner ou Tool Engine. | Centralizar retry exclusivamente no ToolRunner. |
| Alta | Flow referencia Tool inexistente e falha só em runtime. | Validar todas as referências na composição após construir Registry. |
| Média | Ciclo de imports entre Context e Tools. | Guardar CapabilityIntent/CapabilityKey em módulo estável de domínio. |
| Média | Adapter e tipo de payload associados incorretamente. | Associação explícita e tipada na composição, mais validação runtime no adapter. |
| Média | Instâncias de Runner diferentes divergirem em política. | Compartilhar a mesma instância na composição. |
| Média | Mapping ou payload serem considerados profundamente imutáveis. | Copiar/proteger mapping; documentar limite superficial dos payloads. |
| Média | ABC/Protocol trocados por inconsistência de exemplos. | Preservar contratos existentes: Executor/Decision Engine atuais ABCs; portas Tools Protocols. |

## 9. Critérios de aceite

- Tool Engine implementa `async execute(Request, Context) -> Result`.
- Decision Engine retorna `ExecutorSelection`; Orchestrator mantém coordenação existente.
- Context transporta opcionalmente intenção imutável sem importar implementação de Tools.
- Tool e Flow convergem ao mesmo conversor específico do Binding.
- Falhas com ToolResult passam pelo conversor; falhas anteriores a ToolResult retornam falha controlada direta.
- ToolRunner é o único mecanismo de validação/execução/retry de Tool e é compartilhado com a porta.
- Flow é sequencial, valida referências e não é exposto por ToolInvocationPort.
- Composition Root rejeita chaves duplicadas, Tools referenciadas ausentes e associações/configuração inválidas conhecidas.
- Exceções inesperadas não são mascaradas como falhas retryable.
- Testes por fase e de integração passam; documentação e status refletem o código implementado.

## 10. Decisões que não podem ser alteradas por conveniência

- Core não importa SDK de Tool nem tipos concretos de payload de domínio.
- Sem Intent Engine independente.
- Decision Engine seleciona exatamente um Executor; Orchestrator não seleciona Tool.
- `ToolResult` e `Result` são tipos separados.
- ToolRunner é o único dono do retry; exceções inesperadas não geram retry automático.
- ToolFlows são lineares e sequenciais, não são invocáveis por Business Modules via porta.
- Adapter é síncrono, estrutural e sem I/O; conversor específico reside no Binding.
- Nenhuma alteração funcional deve ser feita silenciosamente se os contratos documentados forem incompatíveis com evidência do código.

## 11. Referências

- [ADR-010 — Tools as Capabilities](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-013 — ToolInvocationPort](../adr/ADR-013-tool-invocation-port.md)
- [ADR-016 — Retry Policy](../adr/ADR-016-tool-retry-policy.md)
- [ADR-018 — Intent Identification](../adr/ADR-018-intent-identification-in-decision-engine.md)
- [ADR-024 — Async Execution](../adr/ADR-024-async-core-execution.md)
- [ADR-025 — AI Empty Response](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
- [ADR-026 — ExecutorSelection](../adr/ADR-026-executor-selection-contract.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
- [Tool Result Contract](../architecture/10-tool-result-contract.md)
- [Tool Engine](../architecture/04-components/08-tool-engine.md)
- [Decision Engine](../architecture/04-components/06-decision-engine.md)
- [Project Structure](../architecture/07-project-structure.md)
- [Dependency Matrix](../architecture/04-components/12-dependencies/05-dependency-matrix.md)
