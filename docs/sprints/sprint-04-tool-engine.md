# Sprint 4 — Tool Engine

- **Fase:** 2 — Inteligência Artificial
- **Estado:** Concluída
- **Conclusão registrada em:** 2026-12-27
- **Pergunta orientadora:** O Tool Engine consegue executar deterministicamente uma capacidade selecionada dentro da estratégia de Tools?

## Objetivo

Permitir que o Assist Engine reconheça capacidades solicitadas, selecione o Executor adequado e execute Tools individuais ou sequências de Tools por meio de uma arquitetura desacoplada.

## Missões

- Tool Engine como implementação de `Executor`.
- Contratos de Tool, `ToolResult`, `ParameterSpec` e `RetryPolicy`.
- Tool Registry e ToolRunner compartilhado.
- `ToolInvocationPort` para Tools individuais.
- Intenção de capacidade e CapabilityBinding.
- ToolFlow linear.
- ToolResultConverter.
- Integração com `ExecutorSelection` e Composition Root.

O escopo planejado está no [planejamento das Sprints](README.md#sprint-4--tool-engine), e as decisões que orientaram a implementação, no [contexto de implementação](../implementation/sprint-4-tool-engine-implementation-context.md).

**Restrições:** sem Tools concretas, Business Modules, canais de entrada, ramificações ou ToolFlows aninhados.

## Entrega esperada

Tool Engine, selecionado pelo Decision Engine como estratégia, seleciona deterministicamente uma Tool ou ToolFlow linear, executa as capacidades e retorna `Result`. A invocação por `ToolInvocationPort` reutiliza o mecanismo técnico compartilhado e retorna `ToolResult`; regras de domínio permanecem nos Business Modules.

## Entregas por fase

### Fase 1 — Fundamentos e Context

- **Objetivo:** estabelecer os contratos de dados usados pelas fases seguintes.
- **Componentes:** `CapabilityKey`, `CapabilityIntent`, `Tool`, `ToolResult` e suas variantes, `ParameterSpec` e `RetryPolicy`.
- **Responsabilidades:** representar a intenção reconhecida, a definição de uma Tool e o resultado técnico da sua execução.
- **Resultado:** `Context` transporta opcionalmente uma `CapabilityIntent`, sem depender do subsistema de Tools.

### Fase 2 — Tool Registry e ToolRunner

- **Objetivo:** registrar e executar Tools individuais.
- **Componentes:** `ToolRegistry`, `InMemoryToolRegistry`, `ToolRunner` e a leitura validada dos metadados das Tools.
- **Responsabilidades:** o Registry registra e disponibiliza Tools; o ToolRunner valida parâmetros, executa e aplica retry.
- **Resultado:** a execução técnica e a política de retry da [ADR-016](../adr/ADR-016-tool-retry-policy.md) ficam em um único componente.

### Fase 3 — ToolInvocationPort

- **Objetivo:** oferecer uma porta para a invocação de Tools individuais.
- **Componentes:** `ToolInvocationPort` e `ToolInvocationPortAdapter`.
- **Responsabilidades:** a porta define o contrato disponível aos Business Modules; o Adapter delega ao ToolRunner.
- **Resultado:** Tools individuais podem ser invocadas sem conhecer o ToolRunner ou o Tool Engine, conforme a [ADR-013](../adr/ADR-013-tool-invocation-port.md).

### Fase 4 — CapabilityBinding, CapabilityRecognizer e ExecutorSelection

- **Objetivo:** reconhecer a capacidade solicitada e associá-la à sua execução.
- **Componentes:** `CapabilityRecognizer`, `DecisionEngine`, `ExecutorSelection`, `AmbiguousIntentExecutor`, `CapabilityBinding`, `CapabilityBindingCatalog`, `ToolTarget`, `ParameterAdapter` e `ToolResultConverter`.
- **Responsabilidades:** o Decision Engine coordena os reconhecedores e seleciona o Executor; o Binding associa a capacidade ao destino, à adaptação dos parâmetros e à conversão do resultado.
- **Resultado:** nenhuma intenção seleciona o fallback, uma seleciona o Executor de capacidades e múltiplas produzem uma falha controlada de ambiguidade, conforme as ADRs [018](../adr/ADR-018-intent-identification-in-decision-engine.md) e [026](../adr/ADR-026-executor-selection-contract.md).

### Fase 5 — ToolFlow e ToolFlowRunner

- **Objetivo:** executar sequências lineares de Tools.
- **Componentes:** `ToolFlow`, `ToolFlowStep`, `FromInput`, `FromStep` e `ToolFlowRunner`.
- **Responsabilidades:** o ToolFlow declara etapas e origens dos parâmetros; o ToolFlowRunner resolve os parâmetros e coordena a ordem, delegando cada execução ao ToolRunner.
- **Resultado:** o fluxo é interrompido na primeira falha e devolve o `ToolResult` da etapa de saída, sem repetir etapas concluídas.

### Fase 6 — Tool Engine e Composition Root

- **Objetivo:** integrar o subsistema de Tools ao fluxo principal.
- **Componentes:** `ToolEngine`, `ToolFlowTarget` e as funções de composição em `composition_root.py`.
- **Responsabilidades:** o Tool Engine executa a capacidade indicada no `Context`; a Composition Root registra, valida e conecta os componentes.
- **Resultado:** o Orchestrator processa uma solicitação do reconhecimento da capacidade à `Response`, com o Decision Engine real.

## Arquitetura implementada

```mermaid
flowchart TD

CompositionRoot["Composition Root"] -. compõe .-> Orchestrator
Orchestrator --> DecisionEngine["Decision Engine"]
DecisionEngine --> CapabilityRecognizer
CapabilityRecognizer -->|CapabilityIntent| DecisionEngine
DecisionEngine -->|ExecutorSelection| Orchestrator
Orchestrator -->|executa o Executor selecionado| ToolEngine
ToolEngine --> CapabilityBindingCatalog
CapabilityBindingCatalog --> CapabilityBinding
CapabilityBinding --> ParameterAdapter
CapabilityBinding --> ToolTarget
CapabilityBinding --> ToolFlowTarget
CapabilityBinding --> ToolResultConverter
ToolFlowTarget --> ToolFlow
ToolEngine --> ToolRunner
ToolEngine --> ToolFlowRunner
ToolFlowRunner --> ToolRunner
ToolRunner --> ToolRegistry
BusinessModules["Business Modules (futuro)"] -.-> ToolInvocationPort
ToolInvocationPortAdapter -. implementa .-> ToolInvocationPort
ToolInvocationPortAdapter --> ToolRunner
```

O diagrama resume as relações entre os componentes. As dependências permitidas estão na [matriz de dependências](../architecture/04-components/12-dependencies/05-dependency-matrix.md) e os contratos, em [Tool Engine](../architecture/04-components/08-tool-engine.md) e [Tool Result Contract](../architecture/10-tool-result-contract.md).

Decisões preservadas na implementação:

- O Decision Engine seleciona o Executor, mas não executa Tools; o Tool Engine executa as capacidades.
- O ToolRunner é o único responsável pela execução técnica e pelo retry; o ToolFlowRunner apenas coordena etapas sequenciais.
- `ToolInvocationPort` é a abstração disponível aos Business Modules. O Tool Engine usa diretamente o ToolRunner, conforme a matriz de dependências.
- A Composition Root compartilha a mesma instância de ToolRunner entre o Tool Engine, o ToolFlowRunner e o `ToolInvocationPortAdapter`, e recusa configurações inválidas.
- Todo `ToolResult` é convertido em `Result` pelo conversor do Binding. Falhas anteriores a um `ToolResult` são controladas pelo Tool Engine.
- O Core não depende das Tools concretas, fornecidas na composição. O domínio, o Decision Engine e o Orchestrator não importam o subsistema de Tools.

## Testes e revisão

Resultados da validação final, em 2026-12-27:

| Execução | Resultado |
|---|---|
| Suíte completa — Python 3.14 | 533 aprovados, 1 ignorado |
| Core — Python 3.10.12 | 466 aprovados |
| Fluxo integrado de Tools — Python 3.10.12 | 17 aprovados |

O teste ignorado é o opcional, com chamada real à OpenAI.

As dependências do ambiente virtual foram instaladas para o Python 3.14. Por isso, no Python 3.10.12, o fluxo integrado de Tools foi executado com um substituto temporário do SDK da OpenAI, e o Adapter e o fluxo da OpenAI não foram testados nessa versão.

Verificações complementares, realizadas fora da suíte automatizada:

- 120 solicitações simultâneas processadas, sem mistura de respostas.
- 46 defeitos injetados em cópias do projeto: 45 detectados inicialmente pelos testes e o restante coberto após a inclusão de um teste.
- Ausência de ciclos de importação e conformidade com a matriz de dependências.
- `git diff --check` sem problemas.

## Pendências e limitações

As pendências abaixo não impedem o encerramento da Sprint:

- Os critérios de seleção entre as estratégias previstas na [ADR-009](../adr/ADR-009-ai-last-resort.md) ainda precisam ser detalhados; há um único Executor de fallback.
- A [ADR-010](../adr/ADR-010-tools-as-capabilities.md) cita configurações como origem de parâmetros de ToolFlow, o que não está contemplado nos contratos atuais.
- `FromStep` permite referência a qualquer etapa anterior, conforme a ADR-010, e não somente à imediatamente anterior.
- Um conversor que não devolva `Result` só falha no ResponseBuilder; essa validação pode ser aprimorada.
- Um ParameterAdapter que não devolva um `Mapping` produz `invocation.invalid_parameters` em uma Tool individual e `tool_flow.parameter_resolution_failed` em um ToolFlow.
- Não há Tools concretas, Business Modules nem canais reais; o fluxo é exercitado nos testes com Tools simuladas, e `system/src/main.py` ainda não executa o fluxo completo.

**Evolução futura:** Rule Engine, memória, RAG, Business Modules, canais de comunicação, retomada de esclarecimento, verificador de tipos e linter, timeout por Tool e ambiente Python 3.10 completo para testes.

## Resultado alcançado

A Sprint 4 foi concluída e aprovada após a implementação das seis fases e a validação arquitetural. O Assist Engine reconhece uma capacidade por meio dos reconhecedores fornecidos na composição, seleciona o Tool Engine e executa deterministicamente uma Tool ou um ToolFlow linear, devolvendo `Result` ao fluxo coordenado pelo Orchestrator.

## Checklist de encerramento

- [x] Contratos de Tool, `ToolResult`, `ParameterSpec` e `RetryPolicy` implementados.
- [x] `CapabilityIntent` transportada pelo `Context`.
- [x] ToolRegistry e ToolRunner implementados, com validação de parâmetros e retry conforme a ADR-016.
- [x] `ToolInvocationPort` e seu Adapter implementados.
- [x] `CapabilityRecognizer` e `ExecutorSelection` integrados ao Decision Engine.
- [x] Ausência de intenção e ambiguidade tratadas conforme a ADR-018.
- [x] `CapabilityBinding`, catálogo, `ParameterAdapter` e `ToolResultConverter` implementados.
- [x] ToolFlow, ToolFlowRunner e `ToolFlowTarget` implementados e integrados.
- [x] Tool Engine implementado como Executor assíncrono.
- [x] Dependências montadas e configurações inválidas recusadas pela Composition Root.
- [x] Fluxo integrado com o Orchestrator validado com o Decision Engine real.
- [x] Testes automatizados dos contratos, componentes e integração aprovados.
- [x] Validação arquitetural final realizada.
- [x] Documentação atualizada.
