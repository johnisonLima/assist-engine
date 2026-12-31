# Assist Engine Architecture v1.0

**Versão:** 1.0

**Status:** Estável

**Última atualização:** Dezembro de 2026

---

# 1. Objetivo

Este documento define a arquitetura de alto nível do Assist Engine.

Seu propósito é estabelecer os princípios, componentes e responsabilidades que compõem o núcleo da plataforma, servindo como referência para todo o desenvolvimento do projeto.

A arquitetura aqui descrita é independente de linguagem de programação, frameworks, bibliotecas ou provedores de Inteligência Artificial. Esses elementos são considerados detalhes de implementação e podem evoluir ao longo do tempo sem comprometer a estrutura do sistema.

---

# 2. Visão Geral

O Assist Engine é um motor para construção de assistentes inteligentes multicanal.

Sua principal característica é separar completamente a lógica de negócio dos canais de comunicação e dos modelos de Inteligência Artificial.

Essa separação permite que diferentes aplicações utilizem o mesmo núcleo de processamento, reduzindo duplicação de código, facilitando testes e permitindo a evolução independente de cada componente.

O Assist Engine adota uma arquitetura modular baseada em componentes substituíveis, onde cada módulo possui responsabilidades bem definidas e se comunica exclusivamente por contratos.

---

# 3. Princípios Arquiteturais

Toda implementação do Assist Engine deverá respeitar os seguintes princípios:

* Arquitetura modular.
* Baixo acoplamento.
* Alta coesão.
* Separação de responsabilidades.
* Independência dos canais de comunicação.
* Independência dos provedores de IA.
* Independência dos módulos de negócio.
* Evolução incremental.
* Facilidade para testes.
* Escalabilidade horizontal.
* Componentes substituíveis por meio de contratos.
* Cada execução inicial é atendida por uma única estratégia de execução, escolhida pelo Decision Engine; a retomada de esclarecimento reutiliza a estratégia original.

Esses princípios possuem prioridade sobre decisões tecnológicas específicas.

---

# 4. Filosofia

O Assist Engine parte de um princípio fundamental:

> A Inteligência Artificial não é o sistema.

A IA representa apenas um mecanismo especializado em interpretação e geração de linguagem natural.

Toda a lógica de negócio, controle do fluxo, gerenciamento de contexto, execução de ferramentas, persistência de dados e integração com sistemas externos permanece sob responsabilidade da engenharia de software.

Dessa forma, o Assist Engine continua funcional mesmo quando determinadas interações não exigem a utilização de modelos de linguagem.

---

# 5. Objetivos da Arquitetura

A arquitetura foi projetada para responder às seguintes necessidades:

* Permitir múltiplos canais utilizando o mesmo núcleo.
* Possibilitar a troca de provedores de IA sem alterar o Core.
* Minimizar o consumo de tokens utilizando IA apenas quando necessário.
* Facilitar a criação de novos módulos de negócio.
* Permitir integração com bancos de dados, APIs e sistemas externos.
* Suportar memória conversacional.
* Suportar recuperação de conhecimento externo por RAG, separada da memória conversacional e integrada ao AIEngine por contratos do Core, conforme ADRs 028–033.
* Permitir testes isolados de cada componente.
* Favorecer manutenção e evolução contínua.

---

# 6. Visão Arquitetural

A arquitetura do Assist Engine está organizada em camadas independentes.

Cada camada possui responsabilidades específicas e depende apenas dos contratos definidos pelo Core.

Na execução inicial, o fluxo passa pela Application Layer até o Orchestrator, que coordena a construção do contexto, o Pipeline e a execução da estratégia:

```text
Communication Layer
        │
        ▼
Adapter Layer
        │
        ▼
Application Layer
        │
        ▼
Orchestrator
  ├── coordena ContextBuilder → Context inicial
  ├── coordena Pipeline → PipelineSteps → Context final
  └── coordena Decision Engine → Executor selecionado → Result → Orchestrator
Orchestrator → Response Builder → Response → Adapter Layer → Communication Layer

Business Modules (domínios de aplicação que implementam Executor)
```

O diagrama representa o fluxo coordenado, não dependências diretas obrigatórias entre todos os participantes. O Pipeline não conhece nem depende do Orchestrator, e os PipelineSteps não precisam conhecê-lo. O Pipeline executa os Steps sequencialmente e propaga cada Context retornado ao Step seguinte. A forma concreta de composição do ContextBuilder permanece pendente.

Cada componente possui responsabilidades específicas descritas nas próximas seções.

O Orchestrator, o Pipeline com seus PipelineSteps e o Executor usam operação assíncrona para permitir I/O externo sem bloqueio implícito. ContextBuilder, Decision Engine e ResponseBuilder permanecem síncronos; a coordenação continua sequencial e não implica concorrência ou paralelismo, conforme a [ADR-024](../adr/ADR-024-async-core-execution.md).

A retomada de esclarecimento possui caminho próprio: não reexecuta o Pipeline nem o Decision Engine e reutiliza a estratégia original, conforme [Request Flow](03-request-flow.md) e [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md).

---

# 7. Componentes da Arquitetura

## 7.1 Communication Layer

Representa todos os canais pelos quais mensagens podem entrar ou sair do sistema.

Exemplos:

* Web
* API REST
* WhatsApp
* Telegram
* Instagram
* CLI
* Aplicações Desktop

Essa camada não possui qualquer regra de negócio.

Sua única responsabilidade é enviar e receber mensagens.

---

## 7.2 Adapter Layer

Responsável por converter mensagens específicas de cada canal para um modelo interno padronizado.

Independentemente da origem, toda mensagem será transformada em um objeto comum compreendido pelo Assist Engine.

Da mesma forma, as respostas produzidas pelo Core serão convertidas novamente para o formato esperado pelo canal de origem.

---

## 7.3 Pipeline

O Orchestrator coordena o fluxo que inclui a construção do `Context` inicial pelo ContextBuilder, a execução do Pipeline, o processamento pelo Executor selecionado e a construção da resposta pelo ResponseBuilder, conforme a [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md). O `Request` e o `Context` permanecem argumentos independentes. O Pipeline executa somente os PipelineSteps em sequência e propaga o `Context` retornado; não depende do Orchestrator. A coordenação não exige dependência direta entre todos os componentes.

Cada etapa possui responsabilidade única e pode ser adicionada, removida ou reorganizada sem modificar os demais componentes.

Exemplos de etapas:

* Autenticação
* Rate Limiting
* Enriquecimento do Contexto
* Recuperação da Memória por meio de um PipelineStep especializado, conforme a [ADR-019 — Memory Retrieval as Pipeline Step](../adr/ADR-019-memory-retrieval-as-pipeline-step.md)
* Logging
* Observabilidade
* Validações

O Pipeline não toma decisões de negócio, não constrói o `Context` inicial e não transforma o `Request`; seus PipelineSteps preparam e enriquecem o `Context`.

---

## 7.4 Orchestrator

O Orchestrator coordena todo o fluxo interno do Assist Engine.

Sua responsabilidade é controlar a execução dos componentes, garantindo que cada etapa seja executada na ordem correta.

O Orchestrator não implementa regras de negócio nem interpreta mensagens.

Ele apenas organiza o fluxo de processamento.

---

## 7.5 Decision Engine

O Decision Engine determina qual estratégia deverá ser utilizada para atender cada solicitação na execução inicial. Como parte dessa decisão, identifica a intenção, analisa as informações disponíveis, avalia as estratégias de execução possíveis e seleciona exatamente uma estratégia de execução e o Executor correspondente. A retomada de esclarecimento não reabre a decisão: reutiliza a estratégia original já selecionada.

A identificação de intenção integra a decisão do Decision Engine e não constitui um componente independente. Os mecanismos permitidos e seus limites estão registrados na [ADR-018 — Identificação de Intenção no Decision Engine](../adr/ADR-018-intent-identification-in-decision-engine.md) e detalhados em [Decision Engine](04-components/06-decision-engine.md).

Entre suas possíveis decisões estão:

* Responder diretamente por regras.
* Selecionar o Tool Engine como estratégia de execução.
* Acionar um modelo de IA.
* Encaminhar para atendimento humano.

A recuperação de memória ocorre por meio de um PipelineStep especializado, conforme a [ADR-019 — Memory Retrieval as Pipeline Step](../adr/ADR-019-memory-retrieval-as-pipeline-step.md); não constitui uma decisão ou estratégia de execução do Decision Engine. RAG é uma capacidade de recuperação documental consumida pelo AIEngine no MVP, conforme ADRs [028–032](../adr/ADR-028-knowledge-retrieval-contracts.md) e [ADR-033 — Estratégia de Recuperação Textual](../adr/ADR-033-textual-retrieval-strategy.md). Não constitui Executor nem estratégia selecionável pelo Decision Engine. A busca documental permanece separada da memória conversacional e é realizada por contrato próprio.

Esse componente é responsável por minimizar chamadas desnecessárias aos modelos de linguagem.

O Decision Engine seleciona a estratégia de execução, não uma Tool individual. Quando a estratégia selecionada é o Tool Engine, esse componente seleciona deterministicamente a Tool ou o ToolFlow por CapabilityBinding e converte o `ToolResult` final pelo conversor do binding para produzir o `Result` da estratégia. As estratégias de execução permanecem independentes entre si. Os contratos de execução e de resultados estão especificados em [Core Execution Contracts](09-core-execution-contracts.md) e [Tool Result Contract](10-tool-result-contract.md).

---

## 7.6 Rule Engine

Executa regras determinísticas previamente definidas.

Sempre que possível, respostas simples devem ser produzidas sem utilização de Inteligência Artificial.

---

## 7.7 AI Engine

Responsável pela coordenação da preparação de contexto de geração, recuperação de evidências Knowledge quando habilitada e comunicação com provedores de Inteligência Artificial.

Na arquitetura aprovada, o AIEngine consome somente os contratos do Core: `IKnowledgeRetriever` para recuperar evidências e `IAIProvider` para geração. A recuperação e a geração são sequenciais. Quando Knowledge não está habilitado, o comportamento anterior é preservado. Nenhum outro componente acessa diretamente um modelo de IA ou a implementação concreta do Retriever. A integração com Knowledge ainda não está implementada: hoje o AIEngine depende somente de `IAIProvider`, conforme o [AI Engine](04-components/09-ai-engine.md#estado-da-integração-com-knowledge).

A capacidade Knowledge é independente da memória conversacional: Memory recupera turnos da conversa; Knowledge recupera documentos externos.

---

## 7.8 Business Modules

Representam os domínios específicos das aplicações construídas sobre o Assist Engine.

Exemplos:

* Agenda
* CRM
* Financeiro
* Pedidos
* Atendimento
* Catálogo de Produtos

O Core não possui conhecimento sobre esses domínios. Um Business Module implementa diretamente o contrato `Executor` para poder ser selecionado pelo Decision Engine; o módulo mantém as regras de domínio e produz seu próprio `Result`, enquanto a coordenação permanece no Orchestrator.

---

## 7.9 Response Builder

Responsável por transformar o resultado do processamento em uma resposta padronizada.

Esse componente garante que diferentes estratégias produzam respostas consistentes antes de retornarem ao canal de origem.

---

# 8. Independência Tecnológica

Nenhum componente arquitetural depende de tecnologias específicas.

A implementação poderá utilizar diferentes linguagens, frameworks, bancos de dados, provedores de IA ou mecanismos de armazenamento, desde que respeite os contratos definidos pelo Core.

Essa independência garante longevidade à arquitetura e reduz impactos causados pela evolução tecnológica.

---

# 9. Evolução da Arquitetura

A arquitetura descrita neste documento representa a versão 1.0 do Assist Engine.

Alterações estruturais deverão ocorrer apenas quando houver ganhos claros de simplicidade, extensibilidade ou manutenção.

Mudanças de implementação, adoção de novas tecnologias ou inclusão de novos componentes não implicam necessariamente em alterações desta arquitetura.

Toda decisão arquitetural deverá ser registrada por meio de um Architecture Decision Record (ADR), garantindo rastreabilidade e preservação do histórico técnico do projeto.
