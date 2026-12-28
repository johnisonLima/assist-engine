# Architecture Rules

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item        | Valor                                 |
| ----------- | ------------------------------------- |
| Categoria   | Arquitetura                           |
| Tipo        | Especificação                         |
| Estado      | Estável                               |
| Introduzido | Architecture v1.0                     |
| Aplica-se a | Todos os componentes do Assist Engine |

---

# 1. Objetivo

Este documento estabelece as regras arquiteturais que devem ser obedecidas por todos os componentes do Assist Engine.

Enquanto os documentos individuais descrevem responsabilidades específicas, este documento consolida os princípios comuns que orientam a construção, evolução e relacionamento entre os componentes da arquitetura.

As regras aqui definidas possuem caráter normativo e devem ser consideradas durante a implementação, revisão de código e evolução do sistema.

---

# 2. Responsabilidade Única

Todo componente deve possuir uma única responsabilidade arquitetural claramente definida.

Um componente existe para resolver um único problema da arquitetura.

Sempre que um componente passar a concentrar responsabilidades distintas, sua estrutura deverá ser reavaliada.

---

# 3. Comunicação por Contratos

Os componentes devem comunicar-se preferencialmente por contratos.

Implementações concretas não devem ser conhecidas diretamente pelo Core.

Essa abordagem preserva o desacoplamento e permite substituir implementações sem alterar os consumidores.

O Core depende de contratos arquiteturais, não de implementações concretas. A seleção em tempo de execução não deve ser representada como dependência entre estratégias.

---

# 4. Dependências Controladas

Todo componente deve conhecer apenas os elementos indispensáveis para cumprir sua responsabilidade.

Dependências desnecessárias aumentam o acoplamento da arquitetura e dificultam sua evolução.

Sempre que possível, as dependências devem apontar para abstrações estáveis.

---

# 5. Independência da Infraestrutura

Os componentes do Core não devem depender diretamente de tecnologias específicas.

Bibliotecas, SDKs, bancos de dados, provedores de IA e demais recursos tecnológicos pertencem às implementações externas da arquitetura.

Essa separação garante a independência tecnológica do Assist Engine.

---

# 6. Direção das Dependências

As dependências devem seguir a direção estabelecida pela arquitetura.

Nenhum componente pode inverter o fluxo arquitetural ou criar dependências circulares.

Toda relação entre componentes deve possuir direção única e claramente definida.

---

# 7. Separação entre Coordenação e Execução

Os componentes responsáveis por coordenar o fluxo não executam regras de negócio.

Da mesma forma, os componentes responsáveis pela execução não coordenam o fluxo arquitetural.

Essa separação mantém a arquitetura previsível e reduz o acoplamento entre suas responsabilidades.

---

# 8. Separação entre Engine e Aplicação

O Core do Assist Engine permanece completamente independente dos domínios de negócio.

Toda lógica específica da aplicação pertence aos Business Modules.

Essa regra garante que o mesmo Engine possa ser reutilizado em diferentes contextos sem alterações estruturais.

---

# 9. Evolução por Extensão

A arquitetura deve evoluir por extensão e composição.

Novas capacidades devem ser adicionadas por meio de novos componentes, contratos ou implementações, evitando alterações desnecessárias nos componentes já consolidados.

Essa estratégia preserva a estabilidade da arquitetura ao longo do tempo.

---

# 10. Componentes Produzem Resultados

Cada componente produz apenas o resultado correspondente à sua responsabilidade.

Os executores produzem um `Result`.

Somente o Response Builder produz uma `Response`.

Essa distinção estabelece um contrato único de saída para o Core e elimina duplicação de responsabilidades.

`Result` e `ToolResult` são contratos independentes. O Orchestrator encaminha `Result` sem interpretar suas variantes; o Response Builder recebe `Result` e utiliza exclusivamente `Result.content`. O Adapter recebe `Response` e a converte para o formato do canal, sem receber `Result` ou `ToolResult`.

Na retomada de esclarecimentos, a Application Layer pode entregar ao Adapter, por `ApplicationOutput`, uma `ApplicationMessage` produzida diretamente pela Application Layer. Isso não altera a exclusividade do Response Builder na produção de `Response`: a `ApplicationMessage` não é resultado de execução e não é produzida pelo Response Builder. A `Response` pode ser acompanhada de metadados de continuidade, incluindo a nova `continuation_reference` de uma próxima etapa, sem alterar essa exclusividade, conforme a [ADR-020](../../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md).

---

# 11. Componentes Não Conhecem o Fluxo Completo

Nenhum componente deve possuir conhecimento sobre todo o ciclo de processamento de uma requisição.

Cada componente conhece apenas a etapa necessária para cumprir sua responsabilidade.

Essa limitação reduz significativamente o acoplamento da arquitetura.

---

# 12. Extensibilidade como Princípio

Todo componente deve ser projetado considerando a possibilidade de evolução futura.

Sempre que possível, novas funcionalidades devem ser incorporadas por meio de contratos e extensões, preservando a estabilidade do Core.

A extensibilidade é um requisito arquitetural, e não apenas uma característica desejável.

---

# 13. Conformidade Arquitetural

Todo novo componente incorporado ao Assist Engine deve respeitar as regras estabelecidas neste documento.

Caso uma nova necessidade exija a violação de algum desses princípios, a arquitetura deverá ser reavaliada antes da implementação.

A evolução do sistema deve preservar sua coerência estrutural, mantendo o equilíbrio entre flexibilidade e simplicidade.

---

---

# 14. Estratégias, Tools e domínios

O Decision Engine seleciona a estratégia de execução, não uma Tool individual. Quando a estratégia selecionada é o Tool Engine, ele consulta deterministicamente o CapabilityBinding, seleciona Tool ou ToolFlow, coordena a execução e encaminha o ToolResult final ao conversor do Binding para produzir Result. As estratégias de execução permanecem independentes.

Tools são capacidades técnicas e não implementam regras de negócio. Na versão inicial, ToolFlows são sequenciais, sem ramificações, condições ou aninhamento. Etapas, mapeamentos e dependências são explícitos. O resultado final corresponde à etapa indicada por output_step_id ou à última etapa, sem agregação automática dos resultados. Uma falha interrompe as etapas seguintes.

Business Modules concentram regras e processos de domínio e implementam diretamente o contrato geral `Executor`, produzindo seu próprio `Result`. Quando necessário, podem invocar Tools individuais pelo `ToolInvocationPort`, que retorna `ToolResult`; o módulo interpreta esse resultado conforme o domínio. Essa invocação é interna à estratégia, não é uma estratégia adicional, e a porta não permite invocar ToolFlows diretamente.

---

# 15. Contexto e continuidade

`Context` é imutável e representa uma única execução. Não representa memória ou histórico conversacional nem estado operacional do Interaction Lifecycle. O Interaction Lifecycle, na Application Layer, mantém a continuidade e o estado das interações persistidas; o Memory Provider permanece responsável pela memória conversacional.

---

# 16. Referências normativas

- [ADR-006 — Sistema de Tools](../../adr/ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](../../adr/ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](../../adr/ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](../../adr/ADR-012-context-as-execution-context.md)
- [ADR-013 — Porta de invocação técnica de Tools](../../adr/ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](../../adr/ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](../../adr/ADR-015-business-modules-as-executors.md)
- [Core Execution Contracts](../09-core-execution-contracts.md)
- [Tool Result Contract](../10-tool-result-contract.md)
- [Interaction Lifecycle](../08-interaction-lifecycle.md)

---

# 17. Considerações Finais

As regras apresentadas neste documento representam os princípios fundamentais que orientam a construção dos componentes do Assist Engine.

Mais do que restrições de implementação, elas estabelecem uma linguagem comum para a evolução da arquitetura, garantindo que novos componentes sejam incorporados de maneira consistente e alinhada aos objetivos definidos para a versão 1.0.

Ao aplicar essas regras de forma contínua, o Assist Engine preserva suas principais características: modularidade, baixo acoplamento, alta coesão, independência tecnológica e capacidade de evolução incremental. Esses princípios constituem a base sobre a qual toda a arquitetura do projeto é construída.
