# ADR-010 — Tools as Capabilities

**Status:** Aceita
**Data:** 2026-12-02

## Contexto

O Assist Engine precisa oferecer capacidades técnicas que possam ser utilizadas por diferentes estratégias de execução, sem acoplar o Core às implementações concretas ou misturar responsabilidades técnicas com regras de negócio.

O subsistema de Tools deve permitir que o sistema execute capacidades individuais ou combine múltiplas capacidades em uma sequência de operações.

Entretanto, é necessário estabelecer limites claros entre:

- **Tool:** capacidade técnica individual.
- **ToolFlow:** composição de múltiplas Tools.
- **Tool Engine:** estratégia responsável pela seleção e coordenação dessas capacidades.
- **Business Modules:** módulos responsáveis pelas regras e processos de negócio.

Também é necessário preservar a separação entre `ToolResult`, que representa o resultado técnico de uma Tool, e `Result`, que representa o resultado consolidado de uma estratégia de execução.

## Decisão

Adotar Tools como capacidades técnicas independentes, organizadas em um subsistema próprio e coordenadas pelo Tool Engine quando utilizadas como estratégia de execução.

### 1. Tool

Uma Tool representa uma capacidade técnica individual e reutilizável.

Suas responsabilidades são:

- Receber parâmetros estruturados.
- Executar uma operação técnica específica.
- Retornar um `ToolResult`.
- Informar falhas técnicas de maneira estruturada.

Uma Tool não deve:

- Implementar regras de negócio.
- Coordenar outras Tools.
- Interpretar resultados de negócio.
- Produzir diretamente uma `Result` da aplicação.

A Tool deve permanecer independente de quem a utiliza, podendo ser executada pelo Tool Engine ou invocada por um Business Module através do `ToolInvocationPort`.

### 2. ToolFlow

Um ToolFlow representa a composição de múltiplas Tools em uma sequência de execução.

Na primeira versão, os ToolFlows deverão seguir estas restrições:

- Execução linear e sequencial.
- Cada etapa referencia explicitamente uma Tool.
- Cada etapa possui um identificador próprio.
- Os parâmetros de cada etapa podem utilizar entradas iniciais, configurações ou resultados de etapas anteriores.
- O acesso aos dados de etapas anteriores deve ocorrer por meio de mapeamentos explicitamente declarados.
- Os resultados de etapas anteriores ficam acessíveis somente por mapeamentos explicitamente declarados.

Cada etapa produz um `ToolResult` associado ao seu `step_id` no estado interno da execução do fluxo. O ToolFlow retorna o `ToolResult` da etapa declarada em `output_step_id` ou da última etapa quando a saída não for configurada. Não há agregação automática dos resultados. O ToolFlowRunner coordena a sequência; o Tool Engine encaminha o resultado final ao conversor do CapabilityBinding, sem interpretar regras de negócio.

Na primeira versão, não serão suportados:

- Ramificações condicionais.
- Execução paralela.
- ToolFlows aninhados.
- Controle de fluxo baseado na interpretação de resultados de negócio.

Essas restrições evitam transformar o ToolFlow prematuramente em um mecanismo genérico de workflows.

### 3. Tool Engine

O Tool Engine é um Executor especializado na estratégia de execução baseada em Tools.

Suas responsabilidades são:

- Selecionar deterministicamente uma Tool ou um ToolFlow.
- Preparar os parâmetros necessários para a execução.
- Coordenar a execução das capacidades selecionadas.
- Processar os `ToolResult` produzidos.
- Consolidar os resultados de ToolFlows.
- Produzir o `Result` correspondente à execução da estratégia.

O Tool Engine não deve implementar regras de negócio nem assumir a responsabilidade de coordenação global da aplicação.

A seleção da estratégia de execução permanece sob responsabilidade do Decision Engine. Quando a estratégia selecionada for o Tool Engine, cabe a ele selecionar a capacidade específica que deverá executar.

#### Capability Intent e Capability Binding

A seleção determinística de uma capacidade pelo Tool Engine utiliza uma intenção de capacidade reconhecida pelo Decision Engine e transportada no `Context`.

`CapabilityIntent[T]` é um dado imutável que associa:

- `capability_key`: identificador estável da capacidade semântica reconhecida;
- `payload`: dados semânticos tipados produzidos pelo mecanismo de reconhecimento.

O Tool Engine não interpreta a mensagem original para descobrir a intenção e não conhece os tipos concretos de domínio. Ele utiliza a `capability_key` para localizar um `CapabilityBinding` registrado na composição.

O `CapabilityBinding` associa uma chave semântica a um destino técnico e a um adaptador de parâmetros:

```python
@dataclass(frozen=True)
class CapabilityBinding:
    capability_key: CapabilityKey
    execution_target: ExecutionTarget
    parameter_adapter: ParameterAdapter
```

`ExecutionTarget` identifica uma Tool individual ou um ToolFlow. O Tool Engine resolve o destino de forma determinística; o Tool Registry continua responsável somente por registrar e disponibilizar Tools individuais.

O `ParameterAdapter` transforma o payload semântico nos parâmetros estruturados exigidos pelo destino técnico. Sua implementação pode ser fornecida pelo módulo que conhece o tipo semântico, mas é registrada na composição e utilizada pelo Tool Engine por contrato. O módulo não precisa participar diretamente da execução.

A genericidade de `CapabilityIntent[T]` auxilia a tipagem estática, mas não substitui a validação em runtime. O adaptador associado ao Binding deve verificar se o payload recebido é compatível com o tipo esperado antes de transformá-lo. O Core mantém o payload opaco; não importa nem interpreta tipos concretos de domínio.

O ParameterAdapter deve realizar transformação estrutural e determinística, sem executar Tools, aplicar regras de negócio ou realizar I/O externo. Quando a preparação exigir consulta a serviços, resolução de entidades ou aplicação de regras de domínio, essa responsabilidade pertence a um Business Module que implemente `Executor`, conforme ADR-015, e não ao caminho genérico do Tool Engine.

Uma incompatibilidade conhecida do payload ou uma falha controlada de adaptação deve ser representada como falha de invocação `ToolFailureResult`, com código `invocation.invalid_parameters` e `retryable=False`. Nenhuma Tool é executada e não há retry. Exceções inesperadas não são convertidas automaticamente em falhas controladas.

O Tool Engine exige uma intenção única e compatível com um Binding para iniciar a execução. A resolução de ambiguidades entre estratégias de execução permanece responsabilidade do Decision Engine; esta ADR não introduz uma saída alternativa `ClarificationRequired` nem um segundo fluxo de seleção.

### 4. Business Modules

Os Business Modules são responsáveis pelas regras e pelos processos de negócio.

Quando precisarem utilizar uma capacidade técnica, poderão invocar Tools individuais através do `ToolInvocationPort`, conforme estabelecido na ADR-013.

Os Business Modules não devem depender diretamente do Tool Engine nem utilizar ToolFlows como mecanismo de composição de processos de negócio.

Composições que representam regras ou processos específicos do domínio permanecem sob responsabilidade dos próprios Business Modules.

### 5. Separação entre ToolResult e Result

Os resultados técnicos das Tools devem permanecer independentes dos resultados da aplicação.

**ToolResult**

Representa o resultado da execução de uma Tool individual.

É utilizado internamente pelo subsistema de Tools e pelo Tool Engine para processar os resultados das capacidades executadas.

**Result**

Representa o resultado consolidado de uma estratégia de execução, conforme definido na [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md).

O Tool Engine transforma os resultados técnicos em uma das variantes de `Result` apropriadas.

O fluxo de retorno deve respeitar a seguinte sequência:

`Tool → ToolResult → Tool Engine → Result → Orchestrator → ResponseBuilder`

O `ToolResult` não deve ser encaminhado diretamente ao Orchestrator ou ao ResponseBuilder.

### 6. Política de Retry

Esta seção preserva o registro da decisão original. A política arquitetural completa e vigente está na [ADR-016 — Política de Retry do Subsistema de Tools](ADR-016-tool-retry-policy.md), que detalha sua aplicação sem substituir os limites de responsabilidade definidos aqui.

A política de Retry pertence ao subsistema compartilhado de Tools, conforme estabelecido na ADR-013.

O Tool Engine pode fornecer a configuração de Retry pertinente à execução, mas não deve implementar seu próprio mecanismo de repetição.

O subsistema de Tools é responsável por aplicar a política durante a execução, tanto para chamadas originadas pelo Tool Engine quanto para chamadas realizadas através do `ToolInvocationPort`.

A Tool deve declarar se sua operação permite repetição.

A política padrão é não realizar Retry automaticamente. Repetições somente poderão ocorrer quando a política permitir, a falha for considerada recuperável e a operação for segura para execução novamente.

Operações não idempotentes ou com efeitos externos não devem ser repetidas sem garantias adequadas de segurança.

Falhas de invocação ou validação, como Tool inexistente ou parâmetros inválidos, não devem provocar novas tentativas de execução.

## Alternativas consideradas

### 1. Concentrar a lógica de negócio dentro das Tools

**Não adotada.**

Essa abordagem faria as Tools acumularem responsabilidades técnicas e regras específicas do domínio, reduzindo seu reaproveitamento e comprometendo a separação entre Core e Business Modules.

As Tools permanecem responsáveis exclusivamente por capacidades técnicas.

### 2. Permitir que Business Modules componham ToolFlows diretamente

**Não adotada.**

Essa abordagem criaria dependência dos módulos de negócio em um mecanismo de composição pertencente ao Tool Engine.

Business Modules podem invocar Tools individuais através do `ToolInvocationPort`. Composições que representam regras ou processos de negócio permanecem sob responsabilidade dos próprios módulos.

### 3. Transformar ToolFlow em um mecanismo genérico de workflows

**Não adotada para a primeira versão.**

Um mecanismo com ramificações, condições e fluxos aninhados aumentaria a complexidade do sistema antes de existir uma necessidade concreta.

A primeira versão adota composição linear e sequencial, com etapas explícitas e seleção determinística do ToolResult de saída; não agrega automaticamente dados de todas as etapas.

Evoluções poderão ser avaliadas posteriormente, mediante necessidades reais.

### 4. Concentrar a seleção e execução das capacidades no Orchestrator global

**Não adotada.**

Isso ampliaria a responsabilidade do Orchestrator e acoplaria a coordenação global da aplicação aos detalhes internos do subsistema de Tools.

O Orchestrator encaminha a execução ao Executor selecionado pelo Decision Engine. Quando a estratégia escolhida é o Tool Engine, cabe a ele selecionar e coordenar a execução de Tools ou ToolFlows.

## Consequências

### Positivas

- Tools tornam-se capacidades técnicas independentes e reutilizáveis.
- A separação entre responsabilidades técnicas e regras de negócio é preservada.
- O Tool Engine concentra a coordenação das capacidades utilizadas por essa estratégia.
- ToolFlows permitem combinar capacidades sem introduzir prematuramente um mecanismo genérico de workflows.
- Business Modules podem reutilizar capacidades individuais através do `ToolInvocationPort`.
- A separação entre `ToolResult` e `Result` preserva os contratos de execução da aplicação.
- O mecanismo de Retry permanece compartilhado, evitando implementações divergentes.

### Negativas

- A composição de ToolFlows fica limitada inicialmente a sequências lineares.
- Processos que exigem ramificações ou decisões condicionais precisam ser tratados por outras estruturas.
- A configuração e os contratos das Tools e dos ToolFlows precisam ser definidos explicitamente.
- O Tool Engine possui responsabilidades próprias de seleção, coordenação e consolidação, exigindo documentação e testes específicos.

### Consequências documentais

A documentação do Tool Engine deverá ser alinhada a esta decisão e à ADR-013, refletindo:

- A seleção interna e determinística de Tools e ToolFlows pelo Tool Engine.
- A responsabilidade do Tool Engine pela preparação dos parâmetros e pela coordenação das etapas de ToolFlow.
- O processamento dos `ToolResult` pelo Tool Engine e a consolidação em um `Result` correspondente à execução da estratégia.
- O encaminhamento do `Result` ao Orchestrator, que o entrega ao ResponseBuilder.
- A impossibilidade de encaminhar `ToolResult` diretamente ao ResponseBuilder.

A documentação do fluxo de execução também deverá refletir a separação entre a seleção global da estratégia, realizada pelo Decision Engine, e a seleção interna de capacidades, realizada pelo Tool Engine.

## Decisões relacionadas

- **ADR-002 — Hexagonal Architecture:** estabelece a separação entre contratos e implementações e orienta a independência das capacidades técnicas.
- **ADR-006 — Tool System:** estabelece a introdução do subsistema de Tools.
- **ADR-007 — Business-Agnostic Core / Modular Business:** estabelece a separação entre o Core e as regras específicas de negócio.
- **ADR-011 — Orquestração baseada em contratos:** define a coordenação por contratos.
- **ADR-013 — ToolInvocationPort:** estabelece o contrato para invocação de Tools individuais pelos Business Modules.
- **ADR-014 — Interaction Lifecycle:** define a responsabilidade geral da Application Layer pela continuidade das interações. A ADR-010 define o Tool Engine como estratégia de execução especializada; a ADR-014 define como a aplicação fornece `ToolEngineExecutionContext` para a política de esclarecimentos. A referência não transfere o Lifecycle ao Tool Engine, que permanece responsável apenas pela estratégia de Tools.
- **ADR-023 — Contratos de execução e construção de Response:** define o contrato de `Result` produzido pelo Tool Engine e a separação entre `Result` e `ToolResult`.

## Resultado esperado

O subsistema de Tools deverá oferecer capacidades técnicas independentes, que podem ser executadas individualmente ou combinadas por meio de ToolFlows.

O Tool Engine será responsável por selecionar e coordenar essas capacidades quando utilizado como estratégia de execução, enquanto os Business Modules poderão reutilizar Tools individuais sem depender do mecanismo de composição do Tool Engine.

## Consolidação técnica da Sprint 4

### Contratos e composição

`CapabilityKey` é um tipo nominal `NewType` baseado em string. `CapabilityIntent[T_co]` é imutável e covariante; o payload é obrigatório e permanece opaco para Decision Engine e Tool Engine até ser entregue ao `ParameterAdapter`. O Context transporta `CapabilityIntent[object] | None` e importa somente os contratos de dados estáveis de domínio, sem depender de Registry, Runner, Binding ou ToolFlow.

`CapabilityBinding` associa `CapabilityKey`, `ExecutionTarget`, `ParameterAdapter` e `ToolResultConverter`. O catálogo de bindings é distinto do ToolRegistry, garante chaves únicas e retorna o binding correspondente. `ExecutionTarget` é a união explícita de destino para Tool individual e destino para ToolFlow. Uma Tool individual é referenciada por `tool_id`; o destino de Flow contém o ToolFlow configurado.

A Composition Root valida chaves únicas, componentes presentes, associações declaradas e referências de Tool. Depois de construir o ToolRegistry, deve percorrer cada ToolFlow usado por um binding e confirmar que cada `ToolFlowStep.tool_id` está registrado. Uma referência ausente invalida a composição antes de aceitar tráfego; ToolFlowRunner não recebe a responsabilidade de validar composição.

A associação entre tipo concreto de payload e adapter é verificada por tipagem/anotações e wiring explícito no módulo de composição, quando conhecida. Como o contrato público uniforme de `ParameterAdapter` recebe `object`, essa verificação não prova compatibilidade completa; o adapter concreto permanece responsável por validar o payload em runtime.

### ToolFlow e conversão

ToolFlow é imutável, linear, sequencial e determinístico; não contém ramificações, loops, paralelismo, condição ou outro ToolFlow. `step_id` é único dentro do Flow; referências `FromStep` devem apontar para etapa anterior; `output_step_id`, quando definido, deve existir. `FromInput` lê a entrada original. `FromStep` lê o `data` Mapping de um `ToolSuccessResult` anterior. Chave ausente, resultado não mapeável ou dado indisponível encerra a execução com `ToolFailureResult(code="tool_flow.parameter_resolution_failed", retryable=False)`. Valor `None` presente em uma chave é encaminhado ao ToolRunner para validação do tipo.

ToolFlowRunner executa as etapas em ordem e delega cada invocação ao ToolRunner. O ToolRunner é o único mecanismo de validação técnica, execução e retry. A falha final interrompe o Flow; nenhuma etapa anterior é repetida. Sem `output_step_id`, o resultado é o da última etapa; caso contrário, é o resultado da etapa configurada, sem agregação implícita.

`ToolResultConverter` pertence ao CapabilityBinding e converte o `ToolResult` final da Tool ou do Flow em `Result`. Falhas já representadas por `ToolResult`, inclusive adaptação e resolução de Flow, passam pelo conversor. Falhas anteriores à existência de `ToolResult` — intenção ausente/inválida ou binding inexistente — são `ControlledFailureResult` produzidos diretamente pelo Tool Engine; não se fabrica um resultado técnico para encaminhá-las ao conversor.

### Códigos de falha consolidados

| Código | Produtor | Representação |
|---|---|---|
| `capability.intent_missing` | Tool Engine | `ControlledFailureResult` |
| `capability.invalid_intent` | Tool Engine | `ControlledFailureResult` |
| `capability.binding_not_found` | Tool Engine | `ControlledFailureResult` |
| `invocation.invalid_parameters` | ParameterAdapter ou ToolRunner | `ToolFailureResult`, não retryable |
| `invocation.tool_not_found` | ToolRunner | `ToolFailureResult`, não retryable |
| `tool_flow.parameter_resolution_failed` | ToolFlowRunner | `ToolFailureResult`, não retryable |
| `decision.ambiguous_intent` | AmbiguousIntentExecutor | `ControlledFailureResult` |

As exceções inesperadas continuam seguindo a política geral de exceções e não são transformadas automaticamente em falha controlada retryable.

A arquitetura deverá preservar a separação entre capacidades técnicas, regras de negócio, coordenação global e contratos de execução da aplicação.
