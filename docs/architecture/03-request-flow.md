# Request Flow

**Versão:** 1.0

**Status:** Estável

---

# 1. Objetivo

Este documento descreve o fluxo completo de processamento de uma solicitação dentro do Assist Engine.

Seu propósito é demonstrar como uma mensagem percorre o sistema desde sua entrada em um canal de comunicação até a geração da resposta final.

O fluxo apresentado é independente de linguagem de programação, frameworks ou provedores de Inteligência Artificial, representando exclusivamente o comportamento arquitetural do Assist Engine.

---

# 2. Visão Geral

A execução inicial de uma solicitação segue o fluxo previsível descrito neste documento.

A retomada de uma interação que aguardava esclarecimento possui um caminho próprio, definido na seção 4.6. Ela não reexecuta o Pipeline nem o Decision Engine e reutiliza a estratégia original.

Cada componente possui responsabilidade exclusiva e executa apenas uma parte do processamento.

Nenhum componente deve assumir responsabilidades pertencentes a outro.

Essa divisão permite que novas funcionalidades sejam incorporadas sem alterar o fluxo principal da arquitetura.

---

# 3. Fluxo Geral da Execução Inicial

```text
Usuário
    │
    ▼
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
    └── coordena Decision Engine → Executor selecionado → Result
Result → Typed Observer → Orchestrator → ResponseBuilder → IMemoryRecorder → ApplicationOutput
    │
    ▼
Adapter Layer
    │
    ▼
Communication Layer
    │
    ▼
Usuário
```

O Orchestrator coordena a participação do ContextBuilder e a execução do Pipeline. O Pipeline aguarda os PipelineSteps assincronamente e em sequência estrita, encaminhando o Context retornado por cada Step ao seguinte; não conhece nem depende do Orchestrator, e os Steps não precisam conhecê-lo. A execução não usa paralelismo implícito, conforme ADR-024. O diagrama expressa coordenação e fluxo, não dependências diretas obrigatórias entre todos os componentes. A composição concreta do ContextBuilder permanece pendente.

Todo atendimento inicial percorre obrigatoriamente esse fluxo.

Na execução da estratégia, o contrato de Executor é assíncrono e o Orchestrator aguarda sua conclusão antes de encaminhar `Result` ao ResponseBuilder. ContextBuilder, Decision Engine e ResponseBuilder permanecem síncronos. Pipeline e seus Steps são assíncronos e sequenciais conforme a ADR-024. Depois que ResponseBuilder produz a Response, o Orchestrator aguarda o Recorder para persistir o turno, quando há identidade de conversa. A ordem continua sequencial; async não introduz concorrência ou paralelismo, conforme a [ADR-024](../adr/ADR-024-async-core-execution.md).

A Application Layer aguarda a operação assíncrona do Orchestrator no ponto de invocação; isso não altera a responsabilidade ou a sincronidade das demais operações da Application Layer.

A estratégia escolhida pelo Decision Engine pode variar, mas a estrutura geral permanece a mesma.

A retomada de esclarecimento é a exceção explícita: ela não percorre novamente Pipeline e Decision Engine e está descrita na seção 4.6.

---

# 4. Etapas do Processamento

As etapas a seguir descrevem a execução inicial. A retomada é detalhada separadamente na seção 4.6.

## 4.1 Recebimento da Mensagem

O processo inicia quando um canal de comunicação recebe um evento.

Esse evento pode representar:

* uma mensagem de texto;
* um clique em botão;
* uma imagem;
* um áudio;
* um documento;
* qualquer outro tipo de interação suportada.

Nesse momento o Assist Engine ainda não conhece o formato da mensagem.

Ela pertence exclusivamente ao canal de origem.

---

## 4.2 Normalização

O Adapter converte a mensagem recebida para um modelo interno padronizado.

A partir desse momento o restante do sistema deixa de conhecer detalhes específicos do canal.

Independentemente de sua origem, todas as mensagens passam a possuir a mesma estrutura lógica.

Esse processo é conhecido como normalização.

---

## 4.3 Pipeline

Após a normalização, na execução inicial, a Application Layer prepara o `Request` e fornece opcionalmente `ConversationId` separadamente, sem adicioná-lo ao Request. O Orchestrator coordena o ContextBuilder e o Pipeline. O ContextBuilder constrói separadamente o `Context` inicial, transportando a identidade opcional, e o Pipeline executa assincronamente sobre esse contexto. A coordenação não exige dependência direta obrigatória entre todos os componentes, conforme a [ADR-022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md).

O Pipeline executa tarefas técnicas de preparação e enriquecimento do `Context`. Seus PipelineSteps não recebem nem modificam o `Request`.

Entre elas podem estar:

* autenticação;
* identificação da conversa;
* enriquecimento do contexto;
* recuperação da memória por meio de um PipelineStep especializado, conforme a [ADR-019 — Memory Retrieval as Pipeline Step](../adr/ADR-019-memory-retrieval-as-pipeline-step.md);
* logging;
* observabilidade;
* validações;
* monitoramento.

Cada etapa possui responsabilidade única e pode ser adicionada, removida ou reorganizada sem alterar o restante do sistema.

Ao término do Pipeline, o `Context` está preparado para processamento e é devolvido ao Orchestrator; o `Request` permanece separado e não é transformado pelo Pipeline. O MemoryRetrievalStep recupera as N entradas mais recentes da conversa em ordem cronológica crescente, conforme ADR-019 e ADR-027. Quando o Executor selecionado é o AI Engine, ele envia essas entradas ao AI Provider, seguidas da mensagem atual.

O Pipeline pertence ao caminho de execução inicial e não é executado novamente na retomada de esclarecimentos.

---

## 4.4 Orquestração

O Orchestrator coordena a construção do contexto inicial pelo ContextBuilder, a execução assíncrona do Pipeline, o processamento pelo Executor e a construção da Response pelo ResponseBuilder. Após a Response existir, coordena a gravação por IMemoryRecorder, passando ConversationId, Request e Result original sem interpretar variantes.

Na execução inicial, ele coordena o Pipeline e solicita ao Decision Engine a estratégia de execução. Na retomada de esclarecimento, recebe da Application Layer o Executor já resolvido e o `Context` preparado, sem executar Pipeline nem Decision Engine.

Sua função é coordenar o fluxo interno do Assist Engine. Essa responsabilidade não transfere ao Pipeline a coordenação global: o Pipeline permanece responsável exclusivamente pela execução assíncrona sequencial dos PipelineSteps e pela propagação do Context. O Recorder aplica a política de gravação e acessa IMemoryProvider; o Orchestrator não conhece o Provider.

Ele não interpreta mensagens.

Não executa regras de negócio.

Não consulta modelos de IA.

Sua responsabilidade consiste apenas em controlar a sequência de execução dos componentes arquiteturais.

---

## 4.5 Tomada de Decisão

O Decision Engine representa o principal ponto de decisão do sistema.

Seu papel é determinar qual estratégia deverá ser utilizada para atender a solicitação.

Como parte desta mesma etapa, o Decision Engine identifica a intenção da solicitação e analisa as informações disponíveis para avaliar as estratégias de execução possíveis. Essa identificação não constitui uma etapa ou componente independente.

Essa avaliação considera fatores como:

* tipo da mensagem;
* contexto da conversa;
* estado atual da sessão;
* políticas de negócio;
* disponibilidade de ferramentas;
* necessidade de utilização de IA.

Os mecanismos permitidos e seus limites estão registrados na [ADR-018 — Identificação de Intenção no Decision Engine](../adr/ADR-018-intent-identification-in-decision-engine.md) e detalhados em [Decision Engine](04-components/06-decision-engine.md).

Na execução inicial, o Orchestrator solicita sincronamente `ExecutorSelection` por `select_executor(request, context) -> ExecutorSelection`, conforme a [ADR-026](../adr/ADR-026-executor-selection-contract.md), e depois aguarda assincronamente `selection.executor.execute(request, selection.context)`. O objeto carrega o Context resultante do reconhecimento, sem transferir a seleção ao Orchestrator.

O Decision Engine nunca executa diretamente nenhuma ação.

Ele seleciona exatamente uma estratégia de execução que será responsável pelo atendimento. As estratégias permanecem independentes; selecionar o Tool Engine não significa que o Decision Engine selecione uma Tool individual.

O Decision Engine participa somente da execução inicial. Na retomada de esclarecimento, a estratégia original é recuperada pela Application Layer e o Decision Engine não é executado novamente nem seleciona estratégia alternativa.

---

## 4.6 Retomada de Esclarecimentos

A retomada ocorre quando uma interação persistida em `AwaitingClarification` recebe uma resposta. Ela possui caminho próprio:

```text
Adapter
    │
    ▼
Application Layer
    ├── valida a continuation_reference
    ├── recupera o estado de continuidade
    ├── resolve a composição original no Composition Catalog
    ├── verifica a compatibilidade da composição
    ├── executa a pré-validação semântica com a capacidade da composição
    ├── solicita o claim atômico
    ├── reconstrói o Context com os recursos da composição
    ├── persiste e confirma execution_start_committed_at
    └── entrega o Executor decorado e o contexto preparado
    │
    ▼
Orchestrator
    │
    ▼
Executor
    │
    ▼
Result
    │
    ▼
Typed Observer
    │
    ▼
Orchestrator
    │
    ▼
Response Builder
    │
    ▼
ApplicationOutput
    │
    ▼
Adapter
```

Na retomada:

* o Pipeline não é executado novamente;
* o Decision Engine não é executado novamente;
* nenhuma estratégia alternativa é selecionada;
* a Application Layer valida a referência, recupera o estado de continuidade, resolve a composição original no Composition Catalog e verifica sua compatibilidade antes da pré-validação semântica;
* a pré-validação usa a capacidade disponibilizada pela composição; uma composição ausente ou incompatível impede o consumo da interação;
* o claim é solicitado após a validação; o `Context` é reconstruído somente depois do claim; e o marcador é persistido e confirmado antes de qualquer invocação do Executor;
* o Orchestrator recebe o Executor já resolvido e o contexto preparado, sem conhecer o Composition Catalog;
* o contrato geral do Executor permanece `async execute(request: Request, context: Context) -> Result`.

Uma resposta semanticamente inválida não consome a referência, não incrementa tentativas, não altera o estado e não executa o Executor. A orientação para correção é transportada pela Application Layer como `ApplicationMessage`, sem passar pelo ResponseBuilder como resultado de execução.

A operação detalhada, o snapshot de claim, o marcador `execution_start_committed_at`, a compensação e as falhas estão em [Interaction Lifecycle](08-interaction-lifecycle.md). As decisões arquiteturais estão na [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md).

---

# 5. Estratégias de Atendimento

Após a tomada de decisão na execução inicial, diferentes caminhos podem ser seguidos. A retomada reutiliza a estratégia original, sem nova seleção.

---

## 5.1 Resposta por Regras

Solicitações simples podem ser respondidas diretamente pelo Rule Engine.

Exemplos:

* menu;
* ajuda;
* comandos conhecidos;
* respostas estáticas.

Nesse cenário nenhum modelo de IA é utilizado.

---

## 5.2 Execução de Ferramentas

Quando uma solicitação exige acesso a recursos externos, o Decision Engine pode delegar o processamento ao Tool Engine.

Ao ser selecionado como estratégia, o Tool Engine recupera a `CapabilityIntent` do Context, consulta o CapabilityBinding pela chave e adapta o payload. O Binding indica um destino de Tool individual ou ToolFlow. O ToolRunner executa Tools individuais e mantém validação e retry compartilhados; o ToolFlowRunner coordena etapas em sequência e delega cada Tool ao ToolRunner. O resultado técnico final passa pelo `ToolResultConverter` do Binding para produzir o `Result` da estratégia.

As Tools representam ações executadas fora do modelo de linguagem.

Exemplos:

* consultar banco de dados;
* chamar APIs;
* enviar e-mails;
* consultar agenda;
* emitir documentos;
* executar cálculos.

`ToolResult` não é encaminhado diretamente ao Orchestrator ou ao Response Builder. O Response Builder recebe o `Result` produzido pela estratégia, conforme o contrato geral do Core.

Falhas anteriores à existência de `ToolResult`, como intenção ausente ou binding inexistente, são retornadas diretamente pelo Tool Engine como `ControlledFailureResult`. Falhas já representadas por `ToolResult`, inclusive falhas de resolução de parâmetros do ToolFlow, passam pelo conversor específico do Binding. Exceções inesperadas propagam-se conforme o contrato geral de exceções.

---

## 5.3 Execução de Módulos de Negócio

Quando a solicitação pertence a um domínio específico da aplicação, o Decision Engine pode selecionar um Business Module como estratégia de execução. O módulo implementa diretamente `Executor`, sem adaptador intermediário, usando `async execute(request: Request, context: Context) -> Result`.

O Business Module encapsula as regras e os processos de seu domínio e produz seu próprio `Result`. O Orchestrator coordena a execução por `Executor` e não conhece a implementação concreta do módulo.

Um Business Module pode invocar Tools individuais por meio do `ToolInvocationPort`. A porta retorna `ToolResult`, que o módulo interpreta conforme suas regras de domínio. Essa capacidade interna não constitui uma estratégia adicional selecionada pelo Decision Engine; a porta não permite invocar ToolFlows diretamente nem encaminha `ToolResult` ao Orchestrator ou ao Response Builder.

---

## 5.4 Utilização de Inteligência Artificial

Quando a interpretação da linguagem natural ou a geração da resposta exigir um modelo de IA, o Decision Engine delega a execução ao AI Engine.

O AI Engine é o único componente autorizado a comunicar-se diretamente com provedores de Inteligência Artificial.

Todo acesso ocorre por meio dos contratos definidos pelo Core.

---

## 5.5 Encaminhamento para Atendimento Humano

Quando definido pelas regras da aplicação, a solicitação poderá ser encaminhada para atendimento humano.

Essa decisão também é responsabilidade do Decision Engine.

---

# 6. Construção da Resposta

O ResponseBuilder recebe `Result`, utiliza somente `content` e produz `Response`, conforme [Core Execution Contracts](09-core-execution-contracts.md) e [ADR-023](../adr/ADR-023-execution-and-response-contracts.md). Não interpreta `data` nem as variantes internas de `Result`. O Adapter recebe `Response` e não conhece essas variantes.

Independentemente da estratégia utilizada, o fluxo geral é `Executor → Result → Typed Observer → Orchestrator → ResponseBuilder → ApplicationOutput → Adapter`. No caminho de Tools, o Executor é o Tool Engine e o `Result` é produzido pelo conversor do CapabilityBinding a partir do `ToolResult` final. Quando selecionado, o Business Module implementa `Executor` e produz seu próprio `Result` conforme suas regras de domínio.

O mesmo contrato de construção de resposta é preservado na retomada: o Executor original produz `Result`, o Typed Observer o observa antes de devolvê-lo ao Orchestrator, o Orchestrator o encaminha ao ResponseBuilder, e o ResponseBuilder produz a `Response`. A Application Layer transporta a `Response` e os metadados de continuidade aplicáveis ao Adapter por `ApplicationOutput`.

Esse componente possui duas responsabilidades:

* padronizar a resposta produzida pelos diferentes componentes;
* preparar a resposta para envio ao canal de origem.

Dessa forma, o restante do sistema não precisa conhecer particularidades dos canais de comunicação.

Somente o ResponseBuilder produz `Response`. A `Response` pode ser acompanhada de metadados de continuidade, incluindo a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento. Mensagens produzidas diretamente pela Application Layer que não resultam de execução, como a orientação para corrigir um esclarecimento inválido, são transportadas como `ApplicationMessage` no mesmo contrato de saída, não passam pelo ResponseBuilder e não criam um `Result` artificial.

Os contratos principais de `Result` e `ToolResult` estão definidos, respectivamente, em [Core Execution Contracts](09-core-execution-contracts.md) e [Tool Result Contract](10-tool-result-contract.md). Os contratos específicos da retomada e do contrato de saída estão em [Core Execution Contracts](09-core-execution-contracts.md#7-contratos-específicos-da-application-layer-para-retomada).

---

# 7. Retorno ao Canal

Após a construção da resposta, o Adapter converte novamente o modelo interno para o formato esperado pelo canal que originou a solicitação.

Somente nesse momento detalhes específicos da plataforma voltam a ser considerados.

O canal então envia a resposta ao usuário, encerrando o ciclo da requisição.

---

# 8. Características do Fluxo

O Request Flow do Assist Engine foi projetado para possuir as seguintes propriedades:

* fluxo previsível, com caminho inicial e caminho de retomada explicitamente separados;
* responsabilidades claramente definidas;
* baixo acoplamento entre componentes;
* alta extensibilidade;
* independência dos canais de comunicação;
* independência dos provedores de IA;
* facilidade para testes;
* facilidade para observabilidade;
* possibilidade de evolução incremental.

Essas características permitem que novos componentes sejam adicionados ao sistema sem alterar o fluxo principal de processamento.

---

# 9. Considerações Arquiteturais

O Request Flow representa um dos pilares do Assist Engine.

A execução inicial percorre o caminho arquitetural descrito neste documento, independentemente do canal de origem ou da tecnologia utilizada.

A retomada de esclarecimento é um caminho próprio: não reexecuta Pipeline nem Decision Engine, reutiliza a estratégia original e preserva o contrato `Executor → Result → Typed Observer → Orchestrator → ResponseBuilder → ApplicationOutput → Adapter`. A principal diferença entre dois atendimentos iniciais permanece na estratégia escolhida pelo Decision Engine.

Esse modelo garante consistência, previsibilidade e desacoplamento, permitindo que o Assist Engine evolua continuamente sem comprometer a arquitetura definida na versão 1.0.

---

# 10. Referências

* [Interaction Lifecycle](08-interaction-lifecycle.md)
* [Core Execution Contracts](09-core-execution-contracts.md)
* [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
* [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md)
