# Human Handoff

---

# Objetivo

Este documento define as dependências permitidas e proibidas do Human Handoff.

Seu objetivo é preservar o isolamento do Human Handoff em relação às integrações externas, ao controle operacional da integração do canal, ao Interaction Lifecycle e às implementações concretas, mantendo a estratégia comunicável apenas por contratos.

As regras aqui descritas complementam a [documentação do componente](../../../11-human-handoff.md) e a [ADR-017 — Human Handoff](../../../../adr/ADR-017-human-handoff.md), especificando exclusivamente seus relacionamentos arquiteturais. Fluxos, estados e demais decisões normativas permanecem nas fontes referenciadas.

---

# Visão Geral

O Human Handoff é uma estratégia de execução que implementa diretamente o contrato geral `Executor`, sem adaptador intermediário. Recebe `Request` e `Context` e produz seu próprio `Result`. Não é Tool, ToolFlow, PipelineStep nem parte do Interaction Lifecycle.

A estratégia coordena o processo de transferência para atendimento humano e consome três portas independentes:

- `HumanHandoffPort`: solicita a operação externa de transferência;
- `HandoffReferencePort`: gerencia as referências externas de transferência; `HumanHandoff` é seu consumidor direto e coordena o uso dessas referências durante a transferência;
- `HandoffOperationalControlPort`: estabelece a comunicação com o controle operacional da integração do canal.

As implementações dessas portas permanecem fora do Core. O componente de controle operacional da integração do canal é a única autoridade sobre a suspensão e a liberação da automação e sobre a persistência dos estados operacionais; permanece fora do Core, do Adapter Layer e do Interaction Lifecycle.

```mermaid
flowchart LR
    Executor[Executor]
    HH[HumanHandoff]
    HP[HumanHandoffPort]
    HRP[HandoffReferencePort]
    HOCP[HandoffOperationalControlPort]

    HH -.->|implementa| Executor
    HH --> HP
    HH --> HRP
    HH --> HOCP
```

---

# Dependências Permitidas

O Human Handoff pode conhecer apenas os seguintes elementos.

| Dependência | Tipo | Justificativa |
| --- | --- | --- |
| `Executor` | Contrato implementado | Participar do fluxo geral de execução como estratégia selecionada pelo Decision Engine e coordenada pelo Orchestrator. |
| `HumanHandoffPort` | Contrato | Solicitar a operação externa de transferência ao destino resolvido. A implementação concreta permanece fora do Core. |
| `HandoffReferencePort` | Contrato | Consumir diretamente a porta que gerencia as referências externas de transferência, com uso coordenado pela estratégia. A porta gerencia emissão, validação, consumo e associação segura ao registro de Handoff; a implementação concreta permanece fora do Core e suas responsabilidades não incluem a transferência externa nem o controle operacional do canal. |
| `HandoffOperationalControlPort` | Contrato | Solicitar a preparação operacional e comunicar o resultado da transferência ao controle operacional da integração do canal. |
| Modelos internos (`Request`, `Context` e `Result`) | Contrato | Receber a execução e produzir o resultado conforme o contrato geral. |

Os contratos `HumanHandoffPort`, `HandoffReferencePort` e `HandoffOperationalControlPort` são independentes entre si e não devem ser tratados como uma única porta. Nenhum deles autoriza o Human Handoff a conhecer a implementação concreta, o estado operacional persistido ou a plataforma externa.

`HumanHandoff` é o consumidor direto de `HandoffReferencePort` e coordena o uso das referências externas como parte da estratégia de transferência. Essa coordenação não é delegada à integração do canal nem à Application Layer. A implementação concreta permanece restrita ao gerenciamento das referências e fora do Core.

A configuração dos destinos humanos pertence à Application Layer e permanece fora do Core; esta ficha não a representa como dependência adicional da estratégia.

---

# Responsabilidades das Implementações Externas

As implementações das portas pertencem a camadas externas ao Core e não são conhecidas pelo Human Handoff.

| Contrato | Implementação externa | Responsabilidade |
| --- | --- | --- |
| `HumanHandoffPort` | Integração com a plataforma de atendimento | Realizar a operação externa de transferência e retornar o resultado conforme o contrato, sem coordenar a estratégia ou o controle operacional. |
| `HandoffReferencePort` | Implementação externa de referências | Emitir, validar, consumir atomicamente e associar referências externas de transferência ao registro correspondente de Handoff. |
| `HandoffOperationalControlPort` | Componente de controle operacional da integração do canal | Suspender novos processamentos automatizados, drenar execuções concorrentes conforme as regras aplicáveis, persistir o estado operacional, manter ou liberar o bloqueio e garantir idempotência e exclusão de concorrência. |

O controle operacional não executa a transferência externa nem gerencia referências. Da mesma forma, `HumanHandoffPort` não persiste o estado operacional e `HandoffReferencePort` não realiza a transferência. O uso das referências externas é coordenado por `HumanHandoff`; a implementação de `HandoffReferencePort` permanece restrita ao gerenciamento dessas referências e não assume a coordenação da transferência. O estado operacional do Handoff é independente do Interaction Lifecycle.

Métodos, assinaturas, tipos de retorno, protocolos e detalhes de falha das portas não estão definidos nesta ficha nem pela ADR-017.

---

# Dependências Proibidas

O Human Handoff não deve depender diretamente dos componentes do Engine nem de implementações concretas.

| Componente ou dependência | Motivo |
| --- | --- |
| Communication Layer | A comunicação pertence à infraestrutura do Engine. |
| Adapter Layer | A conversão de formatos pertence ao Engine; o Adapter não é proprietário do estado operacional do Handoff. |
| Pipeline | O Pipeline prepara o Context; o Request é preparado separadamente pela Application Layer. |
| Orchestrator | A coordenação do fluxo pertence ao Core e ocorre via `Executor`. |
| Decision Engine | A seleção ocorre por `Executor`; a estratégia não depende diretamente do componente. |
| Rule Engine, Tool Engine, AI Engine e Business Modules | Executores e estratégias permanecem independentes entre si. |
| Response Builder | A construção de resposta pertence ao Engine. |
| Interaction Lifecycle | O estado operacional do Handoff é independente do Lifecycle; continuidade, claim, Execution Lease e recuperação de interações persistidas pertencem ao Lifecycle. |
| Implementações concretas de `HumanHandoffPort`, `HandoffReferencePort` e `HandoffOperationalControlPort` | Devem ser acessadas apenas por contrato e permanecem fora do Core. |
| Composition Catalog, estado de continuidade e pré-validação | São responsabilidades da Application Layer e do fluxo de retomada, não da estratégia de Handoff. |
| Canais concretos, SDKs, protocolos e tecnologias de persistência | O Core não depende de tecnologias ou integrações específicas. |

O estado operacional do Handoff não é armazenado no `Context`, no Memory Provider nem no estado do Interaction Lifecycle.

---

# Comunicação por Contratos

O Human Handoff comunica-se com as integrações exclusivamente por contratos arquiteturais.

```mermaid
flowchart LR
    HH[HumanHandoff] --> HP[HumanHandoffPort]
    HH --> HRP[HandoffReferencePort]
    HH --> HOCP[HandoffOperationalControlPort]

    HP -.-> EXT[Implementação externa]
    HRP -.-> REF[Implementação externa de referências]
    HOCP -.-> CTRL[Controle operacional da integração do canal]
```

A separação preserva três responsabilidades distintas:

- `HumanHandoffPort` solicita a operação externa de transferência;
- `HandoffReferencePort` é consumido diretamente por `HumanHandoff`, que coordena o uso das referências externas durante a transferência; a porta gerencia emissão, validação, consumo e associação segura ao registro de Handoff;
- `HandoffOperationalControlPort` estabelece a comunicação com o controle operacional da integração do canal.

O Human Handoff não conhece detalhes de implementação, métodos, assinaturas, tipos de retorno, protocolos ou tecnologias de armazenamento desses contratos.

---

# Restrições Arquiteturais

O Human Handoff deve:

* implementar diretamente `Executor` com `async execute(request: Request, context: Context) -> Result`;
* produzir `Result` conforme as semânticas existentes, sem criar variante própria de resultado;
* consumir diretamente as três portas apenas por seus contratos, sem conhecer implementações concretas;
* coordenar diretamente o uso de `HandoffReferencePort` na transferência, sem delegar essa coordenação à integração do canal ou à Application Layer;
* manter o estado operacional, o bloqueio e a persistência sob responsabilidade do controle operacional da integração do canal;
* não coordenar o fluxo global da aplicação nem executar Pipeline ou Decision Engine;
* não selecionar estratégia alternativa;
* não construir `Response`;
* não administrar continuidade, claim, Execution Lease ou transições do Interaction Lifecycle;
* não reutilizar `continuation_reference` como referência de Handoff;
* não expor identificadores internos por meio das referências externas.

A seleção do Human Handoff pelo Decision Engine e sua coordenação pelo Orchestrator ocorrem por meio do contrato geral `Executor` e não criam dependências diretas desses componentes com a estratégia.

---

# Referências

* [Human Handoff](../../../11-human-handoff.md)
* [ADR-017 — Human Handoff](../../../../adr/ADR-017-human-handoff.md)
* [ADR-002 — Arquitetura Hexagonal](../../../../adr/ADR-002-hexagonal-architecture.md)
* [ADR-011 — Orquestração baseada em contratos](../../../../adr/ADR-011-contract-based-orchestration.md)
* [ADR-014 — Ciclo de Vida das Interações](../../../../adr/ADR-014-interaction-lifecycle.md)
* [ADR-015 — Business Modules como estratégias de execução](../../../../adr/ADR-015-business-modules-as-executors.md)
* [Matriz de Dependências](../05-dependency-matrix.md)
* [Core Execution Contracts](../../../09-core-execution-contracts.md)
