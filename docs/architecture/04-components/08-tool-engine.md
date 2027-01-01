# Tool Engine

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor              |
| ------------- | ------------------ |
| Categoria     | Serviço            |
| Tipo          | Executor           |
| Estado        | Estável            |
| Introduzido   | Architecture v1.0  |
| Depende de    | Contratos de Tools |
| Utilizado por | Orchestrator       |

Os contratos de `Result` e `ToolResult` têm como fontes principais [Core Execution Contracts](../09-core-execution-contracts.md) e [Tool Result Contract](../10-tool-result-contract.md).

---

# 1. Objetivo

O Tool Engine é o executor responsável por utilizar capacidades externas ao Core do Assist Engine.

Seu objetivo é permitir que a arquitetura execute ações no ambiente externo sem acoplar o núcleo da aplicação a APIs, bancos de dados, serviços ou bibliotecas específicas.

Cada Tool representa uma capacidade disponível ao sistema.

Quando selecionado como estratégia pelo Decision Engine, o Tool Engine seleciona deterministicamente uma Tool ou um ToolFlow por CapabilityBinding, executa a capacidade e converte o ToolResult final em `Result` por meio do conversor do binding.

---

# 2. Papel na Arquitetura

O Tool Engine é um dos executores disponíveis ao Decision Engine.

```mermaid
flowchart LR

DecisionEngine --> ToolEngine
ToolEngine --> Selection["Seleção determinística de Tool ou ToolFlow"]
Selection --> Tool
Tool --> ToolResult
ToolResult --> ToolEngine
ToolEngine --> Result
Result --> Orchestrator
Orchestrator --> ResponseBuilder
```

O Decision Engine identifica a intenção e seleciona o Tool Engine como estratégia, retornando o Context enriquecido por `ExecutorSelection`. A seleção interna de Tool ou ToolFlow ocorre no Tool Engine por meio do `CapabilityBinding` correspondente à `CapabilityKey` da `CapabilityIntent`; o Orchestrator não seleciona nem fornece previamente uma Tool. O Tool Engine encaminha o `ToolResult` final ao conversor do Binding e devolve o `Result` ao Orchestrator.

---

# 3. Responsabilidades

Compete exclusivamente ao Tool Engine:

* recuperar do Context a `CapabilityIntent` reconhecida pelo Decision Engine;
* localizar o `CapabilityBinding` registrado para sua `CapabilityKey`;
* validar a compatibilidade em runtime do payload semântico e adaptá-lo aos parâmetros técnicos;
* resolver deterministicamente a Tool ou o ToolFlow indicado pelo `ExecutionTarget`;
* executar a Tool selecionada;
* interpretar `ToolResult` e consolidar a execução em `Result`;
* tratar falhas relacionadas à execução da Tool;
* devolver `Result` ao Orchestrator.

O Tool Engine não seleciona a estratégia de execução; essa decisão pertence ao Decision Engine. Sua seleção interna de Tool ou ToolFlow é determinística.

---

# 4. Fora do Escopo

O Tool Engine nunca deve:

* selecionar estratégias de execução;
* interpretar linguagem natural;
* coordenar o fluxo arquitetural;
* construir respostas finais;
* implementar regras de negócio do domínio;
* comunicar-se diretamente com canais de comunicação.

Sua responsabilidade limita-se à execução das capacidades disponibilizadas pelas Tools.

---

# 5. Entradas

O Tool Engine recebe `Request` e `Context` como argumentos separados do contrato geral de Executor. O Orchestrator encaminha a execução da estratégia selecionada, sem escolher uma Tool individual.

O Tool Engine exige uma `CapabilityIntent` compatível no Context. O `CapabilityBinding` associa sua `CapabilityKey` a um `ExecutionTarget` e a um `ParameterAdapter`. O Adapter valida o tipo do payload em runtime e realiza transformação estrutural, síncrona e determinística para os parâmetros técnicos declarados pela Tool ou pelo ToolFlow. O Core não importa nem interpreta tipos concretos de domínio. Falhas esperadas de adaptação são representadas por `ToolFailureResult` com `code=invocation.invalid_parameters` e `retryable=False`, conforme ADR-013; exceções inesperadas propagam-se.

O Adapter não consulta serviços, resolve entidades de domínio nem aplica regras de negócio. Quando essas operações forem necessárias, um Business Module deverá implementá-las como estratégia própria (`Executor`) e poderá invocar Tools individuais pela `ToolInvocationPort`.

---

# 6. Saídas

Uma Tool produz `ToolResult`, que é independente de `Result` e permanece no subsistema de Tools. O Tool Engine interpreta os resultados técnicos e devolve ao Orchestrator um `Result` correspondente à estratégia. `ToolResult` não é encaminhado diretamente ao Orchestrator ou ao Response Builder.

---

# 7. O Conceito de Tool

Uma Tool representa uma capacidade do sistema.

Ela encapsula uma ação específica e reutilizável.

Exemplos:

* consultar banco de dados;
* enviar e-mail;
* consumir API REST;
* consultar agenda;
* emitir documentos;
* calcular valores;
* enviar notificações;
* acessar sistemas externos.

## Contrato de entrada

Cada Tool declara seus parâmetros em `parameters_spec`: nome, tipo, obrigatoriedade e, quando necessário, restrições de valor (`ParameterConstraint`). O ToolRunner verifica tudo antes de `execute`, tanto para o Tool Engine quanto para a `ToolInvocationPort`; parâmetros inválidos não executam a Tool ([ADR-013](../../adr/ADR-013-tool-invocation-port.md)).

Uma restrição é um predicado síncrono e sem I/O sobre um único parâmetro. A regra pertence à Tool, e o Core conhece somente o mecanismo. O `ParameterAdapter` não a repete.

## Responsabilidade

Cada Tool deve possuir responsabilidade única.

Ela existe para executar uma ação específica, não para coordenar processos completos.

## Tools que consultam dados

Uma Tool que consulta dados de aplicação consome o Repository do domínio, recebido por injeção, conforme a [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md). Ela não contém SQL nem conhece o Provider concreto ou a tecnologia de persistência, e não aplica regra de negócio. Quando a operação exigir regra de negócio, a responsabilidade pertence a um Business Module.

O Tool Engine não participa dessa relação: continua conhecendo somente o contrato da Tool.

O caso de referência é `OrderLookupTool`, em `infrastructure/tools/`, descrito no [relatório da Parte 6 da Sprint 7](../../reports/sprint-7/part-6-implementation-report.md).

---

# 8. Registro de Tools

O Tool Engine trabalha exclusivamente com Tools registradas na aplicação.

```mermaid
flowchart LR

ToolEngine -->|Consulta capacidades registradas| ToolRegistry["Tool Registry"]
ToolRegistry -->|Disponibiliza| ToolA["Tool A"]
ToolRegistry -->|Disponibiliza| ToolB["Tool B"]
ToolRegistry -->|Disponibiliza| ToolC["Tool C"]
ToolRegistry -->|Disponibiliza| ToolN["Tool N"]
```

O Tool Registry registra e disponibiliza somente Tools individuais como capacidades técnicas independentes. Ele não registra intenções semânticas, CapabilityBindings ou ToolFlows, não seleciona destinos e não executa capacidades. O Tool Engine utiliza o CapabilityBinding registrado na composição para resolver deterministicamente o `ExecutionTarget`; quando o destino contém uma Tool, consulta o Tool Registry.

Novas capacidades podem ser adicionadas registrando novas Tools, sem necessidade de alterar o funcionamento do Tool Engine.

Esse princípio favorece extensibilidade e reutilização.

## ToolFlows

Um ToolFlow compõe Tools em sequência linear e sequencial. Cada etapa referencia explicitamente uma Tool; mapeamentos de parâmetros e dependências entre etapas são declarados explicitamente. `output_step_id` seleciona o ToolResult final; na ausência dele, vale a última etapa. Não há agregação automática dos dados de todas as etapas. Na versão inicial, não há ramificações, condições ou ToolFlows aninhados. Se uma etapa falhar após as tentativas permitidas para ela, as etapas seguintes não são executadas. O retry, quando permitido, ocorre somente na etapa que falhou; etapas anteriores concluídas não são repetidas e não há retry automático do ToolFlow inteiro. A política e os critérios de segurança estão definidos na [ADR-016](../../adr/ADR-016-tool-retry-policy.md).

### Contratos de composição da Sprint 4

`ExecutionTarget` é a união de `ToolTarget(tool_id)` e `ToolFlowTarget(flow)`. O primeiro é resolvido pelo ToolRunner/ToolRegistry; o segundo carrega um ToolFlow configurado. `ToolFlow` tem tuple não vazia de etapas, IDs de etapa únicos dentro do Flow, referência somente a etapas anteriores e `output_step_id` opcional que deve identificar etapa existente. Mapeamentos são copiados ao construir a etapa e expostos como somente leitura; isso protege o mapping, não torna payloads profundamente imutáveis.

ToolFlowRunner coordena resolução de parâmetros e ordem das etapas, mas delega cada execução ao ToolRunner. Não valida `ParameterSpec` nem implementa retry. `FromInput` obtém da entrada original; `FromStep` obtém de `ToolSuccessResult.data` de etapa anterior, que deve ser Mapping. Falha de resolução encerra o fluxo com `ToolFailureResult(code="tool_flow.parameter_resolution_failed", retryable=False)`. Valor `None` presente em chave existente é encaminhado ao ToolRunner para validação de tipo. Sem `output_step_id`, o ToolResult de saída vem da última etapa; não há agregação automática.

### Conversão e fronteira de falhas

`ToolResultConverter` pertence ao CapabilityBinding. O Tool Engine envia ao conversor todo `ToolResult` produzido por Tool individual ou ToolFlow, incluindo falhas controladas de adaptação, lookup, validação e resolução de Flow. O conversor específico da capacidade produz o `Result` final.

Falhas anteriores à existência de ToolResult são responsabilidade direta do Tool Engine: ausência de intenção (`capability.intent_missing`), intenção inválida (`capability.invalid_intent`) e binding não encontrado (`capability.binding_not_found`) retornam `ControlledFailureResult`. Não se cria ToolResult artificial para essas situações. Ambiguidade é tratada pelo Decision Engine selecionando `AmbiguousIntentExecutor`, que retorna `ControlledFailureResult(code="decision.ambiguous_intent")`.

### Validação de composição

Depois de construir o ToolRegistry e os bindings, a Composition Root valida que cada `ToolFlowStep.tool_id` referenciado nos flows de `ToolFlowTarget` exista no Registry. Uma referência ausente invalida a composição antes da execução. ToolFlowRunner não recebe Registry para fazer essa validação. A composição também rejeita CapabilityKeys duplicadas e associações incompletas. A correspondência entre tipo concreto de payload e adapter é declarada explicitamente e validada pelo código tipado da composição quando possível; o adapter ainda verifica o payload em runtime, pois seu contrato público recebe `object`.

### Falhas técnicas consolidadas

| Código | Produtor | Resultado |
|---|---|---|
| `capability.intent_missing` | Tool Engine | `ControlledFailureResult` |
| `capability.invalid_intent` | Tool Engine | `ControlledFailureResult` |
| `capability.binding_not_found` | Tool Engine | `ControlledFailureResult` |
| `invocation.invalid_parameters` | ParameterAdapter ou ToolRunner | `ToolFailureResult`, não retryable |
| `invocation.tool_not_found` | ToolRunner | `ToolFailureResult`, não retryable |
| `tool_flow.parameter_resolution_failed` | ToolFlowRunner | `ToolFailureResult`, não retryable |
| `decision.ambiguous_intent` | AmbiguousIntentExecutor | `ControlledFailureResult` |

Exceções inesperadas propagam-se segundo as regras gerais; não são convertidas automaticamente em falhas retryable.

---

# 9. Dependências Permitidas

O Tool Engine pode conhecer:

* contratos das Tools;
* contratos genéricos de `CapabilityIntent`, `CapabilityKey`, `CapabilityBinding`, `ExecutionTarget` e `ParameterAdapter`;
* modelos internos da requisição;
* modelos internos do resultado;
* mecanismos de registro de Tools;
* componentes auxiliares necessários para execução.

Ele nunca depende de implementações concretas do Core.

---

# 10. Dependências Proibidas

O Tool Engine nunca deve conhecer diretamente:

* Decision Engine;
* Pipeline;
* Response Builder;
* canais de comunicação;
* provedores de IA;
* regras específicas de domínio;
* infraestrutura de comunicação.

Toda interação ocorre por contratos arquiteturais.

---

# 11. Ciclo de Vida

O Tool Engine participa apenas durante a execução da estratégia selecionada.

```mermaid
sequenceDiagram

participant Orchestrator

participant ToolEngine

participant Tool

Orchestrator->>ToolEngine: Executa estratégia

ToolEngine->>Tool: Executa capacidade

Tool-->>ToolEngine: ToolResult

ToolEngine->>ToolEngine: Interpreta ToolResult e consolida Result

ToolEngine-->>Orchestrator: Result
```

Após devolver o resultado, sua participação é encerrada.

---

# 12. Regras Arquiteturais

O Tool Engine deve obedecer às seguintes regras:

* executar exclusivamente Tools registradas;
* exigir uma intenção de capacidade única e compatível com Binding;
* não interpretar o payload semântico nem importar tipos concretos de domínio;
* utilizar ParameterAdapter apenas para transformação estrutural, síncrona e determinística;
* selecionar Tool ou ToolFlow deterministicamente dentro da estratégia;
* não selecionar a estratégia de execução;
* nunca implementar regras de negócio;
* nunca conhecer canais de comunicação;
* nunca comunicar-se diretamente com modelos de IA;
* devolver `Result` ao Orchestrator, sem encaminhar `ToolResult` diretamente.

Essas regras preservam a responsabilidade única do componente.

---

# 13. Relação com as Tools

O Tool Engine não implementa capacidades.

Ele apenas coordena sua execução.

Cada Tool é responsável exclusivamente pela ação que representa.

Essa separação permite que novas capacidades sejam incorporadas ao Assist Engine sem modificar o Tool Engine.

---

# 14. Possíveis Evoluções

A arquitetura permite diversas evoluções para o Tool Engine.

Entre elas:

* descoberta automática de Tools;
* carregamento por módulos;
* versionamento de Tools;
* políticas de autorização;
* métricas individuais;
* timeout por Tool;
* monitoramento de desempenho.

Essas evoluções não alteram a responsabilidade principal do componente.

---

# 15. Relação com as Demais Estratégias

O Tool Engine representa a estratégia utilizada quando a requisição exige a execução de uma capacidade do sistema.

Diferentemente do Rule Engine, que resolve problemas determinísticos, e do AI Engine, especializado em linguagem natural, o Tool Engine executa ações concretas sobre recursos internos ou externos.

Essa separação permite que o Assist Engine permaneça desacoplado das tecnologias utilizadas pelas integrações.

---

# 16. Considerações Finais

O Tool Engine estabelece um mecanismo padronizado para execução de capacidades dentro do Assist Engine.

Ao tratar cada Tool como uma unidade independente e reutilizável, a arquitetura preserva baixo acoplamento, alta coesão e facilidade de evolução.

Essa abordagem permite integrar novos serviços, APIs e recursos externos ao sistema sem alterar o Core, mantendo o Assist Engine modular e alinhado aos princípios definidos na Architecture v1.0.

## Integração com a continuidade

O Tool Engine continua implementando o contrato geral `async execute(request, context) -> Result`. Informações operacionais da política de esclarecimentos, como `clarification_attempt`, não são adicionadas a `Request` ou ao `Context` geral. Quando aplicável, a Application Layer fornece ao adapter específico do Tool Engine um `ToolEngineExecutionContext` auxiliar, conforme ADR-014. O adapter da Application Layer implementa o Executor geral e chama o contrato especializado do Tool Engine. A pré-validação semântica e a retomada obedecem à ADR-020; o Tool Engine não gerencia o Lifecycle nem persiste snapshots.

## Referências

- [ADR-010 — Tools como capacidades](../../adr/ADR-010-tools-as-capabilities.md)
- [ADR-013 — Porta de invocação técnica de Tools](../../adr/ADR-013-tool-invocation-port.md)
- [ADR-034 — Data Access Boundary and Provider Architecture](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)
- [Core Execution Contracts](../09-core-execution-contracts.md)
- [Tool Result Contract](../10-tool-result-contract.md)
