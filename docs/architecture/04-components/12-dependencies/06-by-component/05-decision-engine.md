# Decision Engine

---

# Objetivo

Este documento define as dependências permitidas e proibidas do Decision Engine.

Seu objetivo é garantir que o mecanismo de tomada de decisão permaneça completamente desacoplado das implementações concretas dos executores, preservando sua responsabilidade exclusiva de selecionar uma estratégia de execução.

As regras aqui descritas complementam a documentação do componente, especificando exclusivamente seus relacionamentos arquiteturais.

---

# Visão Geral

O Decision Engine ocupa uma posição estratégica no Core.

Sua função é analisar a requisição e determinar qual estratégia de execução deverá ser utilizada.

Apesar dessa responsabilidade, ele não possui conhecimento sobre o funcionamento interno dos executores.

```mermaid
flowchart LR

Orchestrator

-->

Decision

-->

Executor
```

Sua decisão sempre resulta na seleção de um contrato de execução.

---

# Dependências Permitidas

O Decision Engine possui uma única dependência arquitetural aprovada.

| Dependência | Tipo     | Justificativa                       |
| ----------- | -------- | ----------------------------------- |
| Executor    | Contrato | Seleção da estratégia de execução.  |

O contrato síncrono de seleção é `select_executor(request: Request, context: Context) -> ExecutorSelection`, conforme a [ADR-026](../../../../adr/ADR-026-executor-selection-contract.md). O Decision Engine retorna a estratégia; não a executa. O Executor é assíncrono conforme ADR-024, mas isso não altera a sincronidade do Decision Engine.

`Request` e `Context` são modelos de dados de entrada recebidos como argumentos independentes do Orchestrator; não são serviços, componentes ou dependências externas do Decision Engine.

O Decision Engine permanece síncrono. O contrato `Executor` que ele seleciona é assíncrono, conforme a [ADR-024](../../../../adr/ADR-024-async-core-execution.md); seleção e execução continuam responsabilidades distintas.

Políticas de decisão e estratégias de seleção são mecanismos internos do Decision Engine e não constituem dependências arquiteturais ou contratos formalizados enquanto não houver decisão arquitetural específica.

Nenhuma implementação concreta de executor deve ser conhecida.

A seleção ocorre exclusivamente na execução inicial. Na retomada de esclarecimento, a Application Layer recupera a estratégia original e o Decision Engine não participa; por isso ele não depende do Composition Catalog, do estado de continuidade nem da capacidade de pré-validação.

---

# Dependências Proibidas

O Decision Engine nunca deve conhecer diretamente:

| Componente          | Motivo                                           |
| ------------------- | ------------------------------------------------ |
| Communication Layer | Infraestrutura não participa da decisão.         |
| Adapter Layer       | Conversão de formatos pertence à infraestrutura. |
| Pipeline            | A preparação do Context já foi concluída.        |
| Orchestrator        | O fluxo é coordenado externamente.               |
| Rule Engine         | Deve conhecer apenas o contrato do Executor.     |
| Tool Engine         | Deve conhecer apenas o contrato do Executor.     |
| AI Engine           | Deve conhecer apenas o contrato do Executor.     |
| Business Modules concretos | A seleção ocorre por `Executor`, sem dependência de implementações ou domínios concretos. |
| Response Builder    | A construção da resposta ocorre após a execução. |
| AI Providers        | Implementações pertencem à infraestrutura.       |
| Tools               | Capacidades concretas pertencem ao Tool Engine.  |
| Memory Provider e RAG | A recuperação de memória pertence ao Pipeline, conforme a ADR-019, e a recuperação documental (RAG) será consumida pelo AI Engine, conforme a ADR-029, sem dependência do Decision Engine; o Decision Engine não os consulta diretamente. |
| Composition Catalog | A retomada resolve o Executor original na Application Layer, sem nova decisão. |
| Estado de continuidade e pré-validação | Pertencem à Application Layer e não participam da seleção de estratégia. |
| Serviços externos e APIs | O Decision Engine recebe os dados necessários por `Request` e `Context` e não obtém informações por conta própria. |

Essas restrições garantem que a decisão permaneça independente da implementação da estratégia escolhida.

A utilização de IA para identificação de intenção permanece uma possibilidade futura, não uma dependência atualmente aprovada. Uma eventual integração com modelos ou provedores de IA dependerá de decisão arquitetural complementar e não altera as dependências desta ficha.

---

# Comunicação Permitida

O Decision Engine comunica-se exclusivamente por contratos.

```mermaid
flowchart LR

Decision

-->

Executor
```

Nenhuma comunicação direta com implementações concretas é permitida.

---

# Comunicação por Contratos

Toda decisão produzida pelo Decision Engine deve referenciar apenas o contrato arquitetural aprovado:

```text
Executor
```

Políticas de decisão e estratégias de seleção permanecem mecanismos internos do componente e não constituem contratos externos formalizados. Essa abordagem permite incorporar novos executores sem modificar o mecanismo de decisão.

---

# Fluxo Arquitetural

O Decision Engine participa exclusivamente da seleção da estratégia.

```mermaid
flowchart LR

Orchestrator

-->

Decision

-->

Executor
```

Após devolver a estratégia selecionada, sua participação é encerrada.

---

# Restrições Arquiteturais

O Decision Engine deve obedecer às seguintes restrições.

* Nunca executar estratégias.
* Nunca conhecer implementações concretas.
* Nunca comunicar-se com infraestrutura.
* Nunca acessar AI Providers, AI Engine ou modelos de IA diretamente.
* Nunca acessar Tools ou o Tool Engine.
* Nunca consultar Memory Provider ou RAG.
* Nunca acessar serviços externos ou APIs.
* Nunca construir respostas.
* Nunca coordenar o fluxo arquitetural.
* Nunca participar da retomada de esclarecimento.
* Nunca selecionar estratégia alternativa após a execução inicial.

Sua única responsabilidade é selecionar uma estratégia de execução.

---

# Justificativa Arquitetural

O Decision Engine constitui o mecanismo de tomada de decisão do Assist Engine.

Ao limitar sua dependência arquitetural ao contrato `Executor` e manter políticas e estratégias como mecanismos internos, a arquitetura preserva a independência entre decidir e executar.

Essa separação permite que novas estratégias sejam adicionadas sem alterar o mecanismo responsável por selecioná-las.

---

# Checklist Arquitetural

Antes de adicionar uma nova dependência ao Decision Engine, responda às seguintes perguntas:

* Essa dependência influencia a tomada de decisão?
* Ela representa apenas um contrato?
* Ela introduz conhecimento sobre implementações concretas?
* Ela altera a responsabilidade de decidir?
* Ela depende de infraestrutura?

Caso alguma resposta seja positiva para as duas últimas perguntas, a dependência não deve ser adicionada.

---

# Considerações Finais

O Decision Engine possui um conjunto reduzido de dependências porque sua responsabilidade limita-se à seleção da estratégia de execução.

Ao conhecer exclusivamente o contrato `Executor` e manter políticas e estratégias como mecanismos internos, preserva o desacoplamento entre a tomada de decisão e a execução das estratégias, permitindo que o Assist Engine evolua continuamente sem comprometer sua arquitetura.

## Reconhecedores de capacidade e ambiguidade

Quando precisar de intenção de capacidade, o Decision Engine recebe `CapabilityRecognizer` por contrato, fornecido pela Composition Root. O payload continua opaco. Para múltiplas intenções, recebe pela composição um Executor terminal de ambiguidade e o devolve em `ExecutorSelection`; não executa Tool nem depende de Tool Engine concreto. A política e o código `decision.ambiguous_intent` estão definidos na ADR-018.
