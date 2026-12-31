# Orchestrator

---

# Objetivo

Este documento define as dependências permitidas e proibidas do Orchestrator.

Seu objetivo é garantir que o Orchestrator permaneça exclusivamente responsável pela coordenação do fluxo arquitetural, preservando sua independência em relação às implementações concretas dos componentes do Assist Engine.

As regras aqui descritas complementam a documentação do componente, especificando exclusivamente seus relacionamentos arquiteturais.

---

# Visão Geral

O Orchestrator ocupa a posição central do Core.

Embora coordene praticamente todo o fluxo interno da arquitetura, seu conhecimento limita-se aos contratos dos componentes envolvidos no processamento.

```mermaid
flowchart LR

Pipeline

-->

Orchestrator

-->

Decision

-->

Executor

-->

Response
```

Essa posição não autoriza o Orchestrator a conhecer implementações concretas.

Seu papel é exclusivamente coordenar.

---

# Dependências Permitidas

O Orchestrator pode conhecer apenas os seguintes elementos.

| Dependência                                  | Tipo     | Justificativa                          |
| -------------------------------------------- | -------- | -------------------------------------- |
| ContextBuilder                               | Coordenação | Participa da construção do Context inicial sob coordenação do Orchestrator; isso não presume dependência direta obrigatória. |
| Pipeline                                     | Contrato | Coordenação sobre o Context inicial e recebimento do Context final. |
| Decision Engine                              | Contrato | Solicitação da estratégia de execução. |
| Executor                                     | Contrato | Execução da estratégia selecionada.    |
| Response Builder                             | Contrato | Construção da resposta padronizada.    |
| IMemoryRecorder                              | Contrato | Gravação do turno depois de construída a Response, conforme as ADRs [022](../../../../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md) e [027](../../../../adr/ADR-027-conversational-memory.md). Inclui a falha conhecida `MemoryProviderError`. |
| Modelos internos (Request, Result, Response) | Contrato | Coordenação do fluxo arquitetural.     |
| Executor já resolvido e `Context` preparado  | Contrato | Recebidos da Application Layer no modo de retomada, sem nova seleção de estratégia. |

O Orchestrator nunca deve depender de implementações concretas.

A Application Layer prepara o `Request` separadamente e inicia o fluxo pelo Orchestrator. Sob sua coordenação, o ContextBuilder constrói o `Context` inicial; o Orchestrator coordena o Pipeline sobre esse contexto e recebe o `Context` final. O Pipeline não recebe nem modifica o `Request`; o Orchestrator encaminha `Request` e `Context` como argumentos independentes ao Executor selecionado. A coordenação não exige dependência direta obrigatória entre todos os componentes.

Na execução inicial, o Orchestrator coordena o ContextBuilder e o Pipeline e consulta o Decision Engine. Na retomada de esclarecimento, recebe o Executor já resolvido e o `Context` preparado, não executa Pipeline nem Decision Engine e não acessa o Composition Catalog.

---

# Dependências Proibidas

O Orchestrator nunca deve conhecer diretamente:

| Componente          | Motivo                                           |
| ------------------- | ------------------------------------------------ |
| Communication Layer | Infraestrutura não pertence ao Core.             |
| Adapter Layer       | Conversão de formatos pertence à infraestrutura. |
| Rule Engine         | Deve conhecer apenas o contrato do Executor.     |
| Tool Engine         | Deve conhecer apenas o contrato do Executor.     |
| AI Engine           | Deve conhecer apenas o contrato do Executor.     |
| Business Modules concretos | O Orchestrator coordena somente por `Executor`, sem conhecer implementações ou domínios concretos. |
| AI Providers        | Implementações pertencem à infraestrutura.       |
| Tools               | Capacidades são abstraídas pelo Tool Engine.     |
| Memory Provider     | A recuperação pertence ao Pipeline, e a gravação, ao `IMemoryRecorder`. |
| Composition Catalog | A resolução do Executor pertence à Application Layer; o Orchestrator recebe o Executor já resolvido. |
| Estado de continuidade e pré-validação | Pertencem à Application Layer e não integram a coordenação do Orchestrator. |

Essas restrições preservam o baixo acoplamento entre o Core e suas implementações.

---

# Comunicação Permitida

O Orchestrator comunica-se apenas com contratos arquiteturais.

```mermaid
flowchart LR

Pipeline

-->

IOrchestrator

-->

IDecisionEngine

-->

Executor

-->

ResponseBuilder
```

Nenhuma comunicação direta com implementações concretas é permitida.

---

# Comunicação por Contratos

Todas as dependências do Orchestrator devem ocorrer por abstrações definidas pelo Core.

Exemplos:

```text
IOrchestrator

IDecisionEngine

Executor

ResponseBuilder

IMemoryRecorder
```

Essa abordagem permite substituir qualquer implementação sem modificar o Orchestrator.

A coordenação do fluxo permanece completamente independente das tecnologias utilizadas.

---

# Fluxo Arquitetural

O Orchestrator atua como coordenador do processamento interno.

```mermaid
flowchart LR

Pipeline

-->

Orchestrator

-->

Decision

-->

Executor

-->

ResponseBuilder["Response Builder"]
```

O componente nunca altera esse fluxo.

Seu papel limita-se a coordenar sua execução.

---

# Restrições Arquiteturais

O Orchestrator deve obedecer às seguintes restrições.

* Nunca tomar decisões arquiteturais.
* Nunca executar regras de negócio.
* Nunca executar Tools.
* Nunca comunicar-se com AI Providers.
* Nunca construir respostas.
* Nunca conhecer implementações concretas.
* Nunca modificar a estratégia selecionada pelo Decision Engine.
* Nunca resolver o Executor no Composition Catalog.
* Nunca executar Pipeline ou Decision Engine no modo de retomada.

Sua única responsabilidade é coordenar o fluxo do Core.

---

# Justificativa Arquitetural

O Orchestrator representa o ponto central de coordenação da arquitetura.

Naturalmente, ele precisa conhecer mais contratos do que qualquer outro componente.

Entretanto, esse conhecimento permanece limitado às abstrações definidas pelo Core.

Essa decisão impede que o Orchestrator se transforme em um componente excessivamente acoplado, preservando sua simplicidade e facilitando a evolução da arquitetura.

---

# Checklist Arquitetural

Antes de adicionar uma nova dependência ao Orchestrator, responda às seguintes perguntas:

* Essa dependência representa apenas um contrato?
* O Orchestrator realmente precisa conhecê-la?
* Ela altera a responsabilidade de coordenação?
* Ela introduz conhecimento sobre infraestrutura?
* Ela conhece uma implementação concreta?

Caso alguma resposta seja positiva para as duas últimas perguntas, a dependência não deve ser adicionada.

---

# Considerações Finais

O Orchestrator possui o maior número de relacionamentos arquiteturais do Assist Engine.

Entretanto, essas relações ocorrem exclusivamente por meio de contratos, preservando a independência entre coordenação e execução.

Esse princípio garante que o Core permaneça desacoplado das implementações concretas e permite que novos executores, estratégias e tecnologias sejam incorporados ao sistema sem alterar o componente responsável por coordenar o fluxo arquitetural.
