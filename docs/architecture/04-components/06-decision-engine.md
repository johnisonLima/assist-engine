# Decision Engine

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor                    |
| ------------- | ------------------------ |
| Categoria     | Core                     |
| Tipo          | Componente               |
| Estado        | Estável                  |
| Introduzido   | Architecture v1.0        |
| Depende de    | `Executor`, `CapabilityRecognizer` (contratos) |
| Utilizado por | Orchestrator             |

---

# 1. Objetivo

O Decision Engine é o componente responsável por determinar qual estratégia de execução será utilizada para atender uma requisição.

Sua responsabilidade consiste em analisar o contexto disponível e selecionar exatamente um executor capaz de processar a solicitação.

O Decision Engine não executa a estratégia escolhida. Sua responsabilidade termina no momento em que a decisão é tomada. Quando a seleção exigir uma intenção tipada, ele coordena reconhecedores fornecidos pela composição e devolve o Context enriquecido junto ao Executor em `ExecutorSelection`.

A seleção ocorre na execução inicial. Na retomada de esclarecimento, a estratégia original é recuperada pela Application Layer; o Decision Engine não participa, não é executado novamente e não seleciona estratégia alternativa.

---

# 2. Papel na Arquitetura

O Decision Engine representa o mecanismo de tomada de decisão do Assist Engine.

Seu contrato mínimo com o Orchestrator é síncrono:

```python
@dataclass(frozen=True)
class ExecutorSelection:
    executor: Executor
    context: Context


def select_executor(
    request: Request,
    context: Context,
) -> ExecutorSelection:
    ...
```

O contrato e seus limites estão aprovados pela [ADR-026](../../adr/ADR-026-executor-selection-contract.md). Ele seleciona e retorna exatamente um Executor junto do Context resultante da identificação; não executa essa estratégia. O Executor retornado é aguardado assincronamente pelo Orchestrator conforme ADR-024.

```mermaid
flowchart LR

Orchestrator[Orchestrator]
Decision[Decision Engine]
ExecutorContract["Executor contract<br/>async execute(Request, Context) -> Result"]
Result[Result]

RuleEngine[Rule Engine]
ToolEngine[Tool Engine]
AIEngine[AI Engine]
BusinessModules[Business Modules]
HumanHandoff[Human Handoff]

Orchestrator -->|solicita seleção| Decision
Decision -->|select_executor(Request, Context), síncrono| ExecutorContract
Decision -->|retorna ExecutorSelection| Orchestrator
Orchestrator -->|await execução selecionada por contrato| ExecutorContract
ExecutorContract -->|produz| Result
Result -->|retorna ao Orchestrator| Orchestrator

RuleEngine -.->|implementa| ExecutorContract
ToolEngine -.->|implementa| ExecutorContract
AIEngine -.->|implementa| ExecutorContract
BusinessModules -.->|implementa| ExecutorContract
HumanHandoff -.->|implementa| ExecutorContract
```

As setas contínuas representam o fluxo de seleção e execução por contrato; as tracejadas representam a implementação do contrato `Executor`. Elas não indicam dependências estruturais do Decision Engine em relação às implementações concretas.

---

# 3. Responsabilidades

Compete exclusivamente ao Decision Engine:

* identificar a intenção da solicitação;
* analisar as informações disponíveis;
* avaliar as estratégias de execução possíveis;
* selecionar exatamente uma estratégia de execução e o Executor correspondente;
* devolver `ExecutorSelection` ao Orchestrator, contendo exatamente um Executor e o Context resultante da seleção;
* preservar os princípios arquiteturais de seleção.

O Decision Engine nunca participa da execução da estratégia escolhida.

---

# 4. Fora do Escopo

O Decision Engine nunca deve:

* executar regras de negócio ou regras pertencentes aos componentes responsáveis por sua aplicação;
* comunicar-se diretamente com provedores de Inteligência Artificial;
* executar ferramentas;
* construir respostas;
* coordenar o fluxo arquitetural;
* comunicar-se com canais externos;
* modificar a requisição;
* participar da retomada de esclarecimento ou selecionar estratégia alternativa;
* acessar o Composition Catalog, o estado de continuidade ou a capacidade de pré-validação.

Seu papel limita-se exclusivamente à tomada de decisão.

---

# 5. Entradas

O Decision Engine recebe `Request` e `Context` como argumentos independentes encaminhados pelo Orchestrator. Ambos são modelos de dados de entrada, não serviços ou dependências externas. `Request` contém a mensagem e, quando aplicável, o `interaction_id` validado; `Context` transporta informações transitórias explicitamente estruturadas que sejam necessárias à execução.

A chamada de seleção é síncrona e retorna `ExecutorSelection`; sua assinatura não inclui a execução da estratégia. O Orchestrator realiza essa chamada e depois aguarda a operação assíncrona do Executor, utilizando o Context retornado.

O Decision Engine não consulta diretamente Memory ou RAG, Tool Engine ou ferramentas, AI Engine ou AI Providers, Composition Catalog, nem serviços externos ou APIs. A recuperação de memória permanece responsabilidade do Pipeline, conforme a ADR-019. A estrutura concreta de `Context` permanece explícita e tipada; o transporte conceitual de `CapabilityIntent` está aprovado pelas ADRs-010, 012 e 018, enquanto a estrutura física do modelo ainda precisa ser implementada.

---

# 6. Saídas

O resultado produzido pelo Decision Engine é `ExecutorSelection`, que contém exatamente um Executor selecionado e o Context correspondente à execução. O Context pode ser a mesma instância recebida ou uma nova instância imutável enriquecida com dados estruturados reconhecidos durante a seleção.

Nenhuma lógica de processamento é executada nesta etapa.

---

# 7. Estratégia Única de Execução

O Assist Engine estabelece como princípio arquitetural que cada execução inicial seja atendida por uma única estratégia de execução.

Assim, para cada execução inicial, o Decision Engine seleciona exatamente um dos seguintes executores:

* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules que implementam diretamente o contrato `Executor`;
* Human Handoff.

O Decision Engine seleciona a estratégia por meio do contrato geral `Executor`, sem depender de implementações concretas. A invocação de Tools por um Business Module ocorre internamente e não constitui estratégia adicional. Após a seleção, nenhuma outra estratégia é avaliada durante o processamento da mesma requisição.

A retomada de esclarecimento não reabre a decisão: ela continua a execução da estratégia originalmente selecionada. O Decision Engine não participa desse caminho.

Essa decisão garante previsibilidade, simplicidade e baixo acoplamento entre os componentes do Core.

---

# 8. Critérios de Decisão

A identificação de intenção poderá utilizar mecanismos determinísticos, classificadores ou modelos de Inteligência Artificial, conforme a necessidade. A utilização de IA não é obrigatória; mecanismos determinísticos devem ser utilizados sempre que forem suficientes.

O uso de modelos não autoriza o Decision Engine a acessar diretamente modelos ou provedores de IA. A comunicação direta com provedores permanece responsabilidade do AI Engine. Esta definição não introduz um contrato ou uma dependência nova para a identificação de intenção.

A utilização de IA para identificação de intenção permanece uma possibilidade futura, não uma dependência atualmente aprovada. Uma eventual integração com modelos ou provedores de IA dependerá de decisão arquitetural complementar que estabeleça o caminho de mediação e, se necessário, o contrato correspondente; essa pendência não altera as dependências atuais do Decision Engine.

A arquitetura não define o mecanismo concreto de identificação nem a política de decisão completa. Quando o reconhecimento de uma capacidade semântica exigir tipos definidos por módulos, a Composition Root fornece colaboradores que implementam `CapabilityRecognizer[T]`. Cada reconhecedor produz uma `CapabilityIntent[T]` ou indica ausência de correspondência. O Decision Engine coordena esses contratos, sem importar tipos concretos de domínio, e inclui a intenção no Context retornado por `ExecutorSelection`. O payload permanece opaco ao Decision Engine.

O mecanismo utilizado pode evoluir ao longo do tempo, desde que preserve o contrato do componente.

Exemplos de critérios possíveis:

* tipo da mensagem;
* estado da conversa;
* contexto disponível;
* políticas configuradas;
* regras arquiteturais;
* capacidades dos executores.

O restante da arquitetura permanece independente da estratégia utilizada para decidir.

Um reconhecimento sem correspondência ou com múltiplas correspondências não autoriza a escolha arbitrária de uma capacidade. A política para resolver ambiguidades entre estratégias diferentes ainda precisa de decisão própria; até sua definição, esses casos não podem iniciar execução de Tool. Quando uma capacidade já estiver identificada, mas faltarem dados semânticos, a estratégia selecionada poderá retornar `NeedsInputResult` conforme ADR-020.

Quando a estratégia selecionada for o Tool Engine, o Decision Engine coordena os reconhecedores registrados pela Composition Root. Cada reconhecedor é implementado pelo módulo que conhece o tipo semântico e retorna uma `CapabilityIntent[T]` ou ausência de correspondência. O Decision Engine não interpreta o payload; transporta a intenção no Context retornado por `ExecutorSelection`. A composição não é o Composition Catalog de continuidade e não deve ser confundida com ele. Reconhecimento sem correspondência única não autoriza seleção arbitrária de uma capacidade.

---

# 9. Dependências Permitidas

O Decision Engine possui uma única dependência arquitetural aprovada:

* `Executor`: contrato geral para seleção da estratégia de execução;
* `CapabilityRecognizer`: contrato genérico de reconhecimento, fornecido como colaborador pela Composition Root quando a seleção precisar produzir uma intenção tipada.

`Request` e `Context` são modelos de dados de entrada, recebidos como argumentos independentes do Orchestrator, e não constituem dependências externas, serviços ou contratos de componentes. Políticas de decisão e estratégias de seleção permanecem mecanismos internos. Os reconhecedores são recebidos por injeção na composição e dependem somente de contratos do Core; o Decision Engine não importa tipos ou implementações concretas de módulos.

O Decision Engine não consulta diretamente Memory ou RAG, Tool Engine ou ferramentas, AI Engine ou AI Providers, Composition Catalog, nem serviços externos ou APIs. A recuperação de memória permanece responsabilidade do Pipeline, conforme a ADR-019.

Essa dependência existe exclusivamente para permitir a tomada de decisão na execução inicial. O Decision Engine não conhece o Composition Catalog, o estado de continuidade, a capacidade de pré-validação ou o mecanismo de retomada.

---

# 10. Dependências Proibidas

O Decision Engine nunca deve conhecer diretamente:

* implementações concretas dos executores, incluindo AI Engine, Tool Engine e Rule Engine;
* Memory Provider, RAG ou outros mecanismos de recuperação de memória;
* SDKs e ferramentas concretas;
* provedores e modelos de IA acessados diretamente;
* APIs e serviços externos;
* canais de comunicação;
* regras específicas de domínio;
* infraestrutura do sistema;
* Composition Catalog e estado durável de continuidade;
* capacidade de pré-validação semântica e mecanismos de retomada da Application Layer.

Sua comunicação deve ocorrer exclusivamente por contratos arquiteturais.

---

# 11. Ciclo de Vida

O Decision Engine participa de apenas um momento do processamento da requisição inicial.

```mermaid
sequenceDiagram

participant Orchestrator
participant DecisionEngine

Orchestrator->>DecisionEngine: Solicita estratégia

DecisionEngine-->>Orchestrator: ExecutorSelection (Executor + Context)
```

Após retornar sua decisão, o componente encerra sua participação. A retomada de esclarecimento não reativa o Decision Engine.

---

# 12. Regras Arquiteturais

O Decision Engine deve obedecer às seguintes regras:

* selecionar exatamente uma estratégia;
* nunca executar a estratégia escolhida;
* nunca coordenar o fluxo arquitetural;
* participar somente da execução inicial;
* nunca reavaliar estratégia na retomada de esclarecimento;
* comunicar-se apenas por contratos;
* manter independência das implementações concretas;
* produzir decisões determinísticas quando aplicável.

Essas regras preservam a responsabilidade única do componente.

---

# 13. Relação com os Executores

O Decision Engine não possui conhecimento sobre o funcionamento interno dos executores. Ele pode transportar dados semânticos reconhecidos no Context, mas não os interpreta depois da seleção.

Seu papel limita-se a identificar a intenção, avaliar as estratégias e selecionar qual Executor é capaz de atender a requisição.

Essa separação garante que novos executores possam ser adicionados sem alterar a arquitetura do Core.

---

# 14. Possíveis Evoluções

A arquitetura permite diversas evoluções para o Decision Engine.

Entre elas:

* mecanismos baseados em regras;
* políticas configuráveis;
* estratégias hierárquicas;
* seleção baseada em capacidades;
* aprendizado sobre decisões anteriores;
* mecanismos de pontuação;
* múltiplos perfis de decisão.

Independentemente da evolução adotada, o contrato arquitetural permanece o mesmo: selecionar exatamente uma estratégia de execução.

Políticas configuráveis e estratégias de seleção permanecem mecanismos internos do Decision Engine e não introduzem dependências externas ou contratos não previstos na matriz de dependências.

---

# 15. Relação com os Demais Componentes

O Decision Engine atua entre o Orchestrator e os executores.

Ele não recebe mensagens diretamente do Pipeline nem envia respostas ao Response Builder.

Sua única responsabilidade é fornecer ao Orchestrator a decisão necessária para a continuidade da execução inicial. A retomada de esclarecimento não passa pelo Decision Engine e reutiliza o Executor original resolvido pela Application Layer.

Essa posição garante que o mecanismo de decisão permaneça isolado da coordenação e da execução.

---

# 16. Considerações Finais

O Decision Engine representa o mecanismo de tomada de decisão do Assist Engine.

Ao separar completamente a escolha da estratégia de sua execução, a arquitetura preserva responsabilidades bem definidas, reduz o acoplamento entre os componentes do Core e permite que novas estratégias de decisão sejam incorporadas sem alterar o fluxo arquitetural.

Essa separação torna o Assist Engine flexível para evoluções futuras, mantendo a simplicidade e a previsibilidade estabelecidas pela Architecture v1.0.
