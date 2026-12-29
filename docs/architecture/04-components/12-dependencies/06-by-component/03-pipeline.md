# Pipeline

---

# Objetivo

Este documento define as dependências permitidas e proibidas do Pipeline.

Seu objetivo é garantir que o Pipeline permaneça exclusivamente responsável pela execução sequencial de etapas técnicas sobre `Context` e pela propagação do contexto retornado, preservando sua independência em relação ao Orchestrator, às estratégias de execução e aos domínios de negócio.

As regras aqui descritas complementam a documentação do componente, especificando exclusivamente seus relacionamentos arquiteturais.

---

# Visão Geral

O Pipeline executa etapas técnicas sequenciais sobre `Context`. O Orchestrator coordena sua execução; essa coordenação não significa que o Pipeline dependa do Orchestrator.

```mermaid
flowchart LR

Orchestrator["Orchestrator"]
Pipeline["Pipeline"]
Steps["PipelineSteps"]
Context["Context (contrato)"]

Orchestrator -. coordena .-> Pipeline
Pipeline --> Steps
Pipeline --> Context
```

---

# Dependências Permitidas

O Pipeline pode conhecer apenas os seguintes elementos.

| Relação/contrato                    | Tipo          | Justificativa                                                                  |
| ----------------------------------- | ------------- | ------------------------------------------------------------------------------ |
| Orchestrator                        | Coordenação externa | Coordena a execução do Pipeline; não é dependência do Pipeline.          |
| PipelineSteps                      | Contrato      | Execução sequencial das etapas técnicas sobre Context.                         |
| `Context`                           | Contrato      | Entrada e saída imutável propagada entre as etapas.                            |
| Serviços técnicos de infraestrutura | Contrato      | Operações técnicas necessárias durante o processamento de uma etapa.           |

O Pipeline executa seus PipelineSteps por meio dos contratos estabelecidos. Conforme a [ADR-019 — Memory Retrieval as Pipeline Step](../../../../adr/ADR-019-memory-retrieval-as-pipeline-step.md), o PipelineStep especializado de recuperação de memória utiliza a abstração de Memory Provider aprovada pela [ADR-005 — Abstração de Provedores de Memória](../../../../adr/ADR-005-memory-abstraction.md). Essa relação pertence ao PipelineStep especializado; não representa uma dependência direta do componente Pipeline com uma implementação concreta de Memory Provider. A implementação concreta do provedor permanece selecionada pela configuração da aplicação ou pela Composition Layer.

O ContextBuilder participa do fluxo sob coordenação do Orchestrator e produz o `Context` inicial fora do Pipeline. Cada PipelineStep recebe `Context` e usa o contrato `async execute(context: Context) -> Context`. O Pipeline não recebe `Request` como objeto de processamento das etapas; `Request` e `Context` são argumentos independentes do fluxo geral.

---

# Dependências Proibidas

O Pipeline nunca deve conhecer diretamente:

| Componente       | Motivo                                           |
| ---------------- | ------------------------------------------------ |
| Decision Engine  | O Pipeline não toma decisões.                    |
| Rule Engine      | O Pipeline não executa regras.                   |
| Tool Engine      | O Pipeline não executa capacidades.              |
| AI Engine        | O Pipeline não utiliza IA.                       |
| Business Modules | O Pipeline não conhece domínios de negócio.      |
| Response Builder | O Pipeline atua apenas na entrada da requisição. |

Essas restrições preservam a separação entre preparação técnica e processamento funcional.

---

# Coordenação e comunicação interna

O Orchestrator coordena a chamada ao Pipeline e a participação do ContextBuilder no fluxo global. O Pipeline não chama o Orchestrator e não possui dependência direta dele. Os PipelineSteps também não precisam conhecer o Orchestrator.

```mermaid
flowchart LR

Orchestrator --> Pipeline --> PipelineSteps
```

Internamente, o Pipeline comunica-se com seus PipelineSteps e propaga o Context retornado de cada etapa para a próxima.

Nenhuma comunicação direta com executores é permitida.

---

# Comunicação por Contratos

Toda comunicação realizada pelo Pipeline deve ocorrer por contratos arquiteturais.

Exemplos:

```text
Pipeline
        │
        ▼
PipelineStep
```

```text
PipelineStep
        │
        ▼
Context (recebe e retorna)
```

O Orchestrator depende do contrato de coordenação do Pipeline; não se afirma uma dependência do Pipeline em relação a um contrato do Orchestrator. Os PipelineSteps nunca devem conhecer uns aos outros.

Cada PipelineStep recebe uma instância imutável de `Context` e retorna uma nova instância quando houver enriquecimento, ou a mesma instância quando não houver alterações.

---

# Fluxo Arquitetural

O Orchestrator inicia a execução do Pipeline com o Context inicial. O Pipeline executa as etapas e devolve o Context final ao Orchestrator.

```mermaid
flowchart LR

Orchestrator --> Pipeline
Pipeline --> Step1["PipelineStep 1"]
Step1 --> Context1["Context retornado"]
Context1 --> Step2["PipelineStep 2"]
Step2 --> Context2["Context retornado"]
Context2 --> StepN["PipelineStep N"]
StepN --> FinalContext["Context final"]
FinalContext --> Orchestrator

```

Após devolver o Context final ao Orchestrator, a execução sequencial do Pipeline se encerra. O diagrama representa coordenação e fluxo de dados arquiteturais, não uma integração já implementada.

---

# Restrições Arquiteturais

O Pipeline deve obedecer às seguintes restrições.

* Nunca executar lógica de negócio.
* Nunca interpretar linguagem natural.
* Nunca selecionar estratégias de execução.
* Nunca acessar executores.
* Nunca conhecer Business Modules.
* Nunca construir respostas.
* Nunca alterar o fluxo arquitetural.

Cada PipelineStep deve possuir responsabilidade única e executar exclusivamente tarefas técnicas.

---

# Justificativa Arquitetural

O Pipeline concentra as responsabilidades técnicas executadas por suas etapas sobre o Context, sem assumir a coordenação global que pertence ao Orchestrator.

Ao limitar rigorosamente suas dependências, impede que decisões de negócio ou estratégias de execução sejam incorporadas às etapas técnicas.

Essa separação preserva a simplicidade do componente e facilita sua evolução incremental por meio da adição ou remoção de PipelineSteps independentes.

---

# Checklist Arquitetural

Antes de adicionar uma nova dependência ao Pipeline, responda às seguintes perguntas:

* Essa dependência participa do processamento técnico de Context?
* Ela pode ser implementada como um PipelineStep?
* Ela introduz conhecimento sobre regras de negócio?
* Ela toma alguma decisão arquitetural?
* Ela depende de um executor?

Caso alguma resposta seja positiva para as duas últimas perguntas, a dependência não deve ser adicionada ao Pipeline.

---

# Considerações Finais

O Pipeline deve permanecer um componente estritamente técnico, responsável por executar etapas sequenciais e propagar Context.

Ao limitar suas dependências aos elementos necessários para essas etapas, preserva a separação entre infraestrutura e Core, evita o crescimento indevido de responsabilidades e garante que toda decisão arquitetural continue concentrada nos componentes apropriados.

Essa disciplina é fundamental para manter o Assist Engine modular, previsível e alinhado aos princípios definidos na Architecture v1.0.
