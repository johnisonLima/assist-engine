# AI Engine

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor                     |
| ------------- | ------------------------- |
| Categoria     | Serviço                   |
| Tipo          | Executor                  |
| Estado        | Estável                   |
| Introduzido   | Architecture v1.0         |
| Depende de    | `IAIProvider`; `IKnowledgeRetriever` e `KnowledgePolicy` (opcionais, fornecidos juntos; integração pendente) |
| Utilizado por | Orchestrator              |

---

# 1. Objetivo

O AI Engine é o executor responsável por realizar tarefas que exigem capacidades de Inteligência Artificial, especialmente aquelas relacionadas à interpretação e geração de linguagem natural.

Seu objetivo é fornecer ao Assist Engine uma interface arquitetural única para utilização de modelos de IA, mantendo o Core completamente independente de provedores, modelos e tecnologias específicas.

O AI Engine representa a capacidade de processamento de linguagem natural da arquitetura, e não um provedor específico de Inteligência Artificial.

## Estado da integração com Knowledge

| Aspecto | Situação |
|---|---|
| Arquitetura aprovada | O AI Engine poderá receber `IKnowledgeRetriever` e `KnowledgePolicy`, sempre juntos, ou nenhum dos dois. `KnowledgePolicy` contém `KnowledgeMode` e os limites de recuperação e de fontes. Quando habilitado, fará a recuperação antes da geração, de forma sequencial. O comportamento está definido pela [ADR-029](../../adr/ADR-029-knowledge-integration-in-ai-engine.md). |
| Implementação atual | O AI Engine depende somente de `IAIProvider` e não consome Knowledge. Os contratos existem em `core/knowledge/`, e o Retriever concreto, em `infrastructure/knowledge/`, mas não há ligação entre eles e o AI Engine. A integração será implementada em etapa posterior da Sprint 6. |

Neste documento, as descrições de comportamento com Knowledge referem-se à arquitetura aprovada. O comportamento "sem Knowledge" corresponde ao da implementação atual.

---

# 2. Papel na Arquitetura

O AI Engine é um dos executores disponíveis ao Decision Engine e implementa o contrato assíncrono `Executor` definido pela [ADR-024](../../adr/ADR-024-async-core-execution.md).

```mermaid
flowchart LR

DecisionEngine
    --> AIEngine

AIEngine -->|AIProviderRequest via IAIProvider| IAIProvider
IAIProvider -. implementado por .-> ProviderAdapter["Adapter do provedor"]
ProviderAdapter -->|SDK e API específicos| ExternalProvider["Provedor externo\n(OpenAI, Claude, Gemini, Ollama etc.)"]
CompositionRoot["Composition Root"] -->|Seleciona e instancia| ProviderAdapter
CompositionRoot -->|Injeta implementação de IAIProvider| AIEngine

AIEngine --> Result[Result]
Result --> Orchestrator
```

Quando selecionado, o AI Engine constrói `AIProviderRequest`, aguarda a chamada assíncrona ao contrato `IAIProvider` e recebe `AIProviderResponse`. Em seguida, interpreta a resposta normalizada e a converte em `Result`, conforme a [ADR-025](../../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md). O Adapter implementa esse contrato e encapsula o SDK e os detalhes do provedor externo. O Composition Root seleciona, instancia e injeta o Adapter configurado. O AI Engine devolve `Result` ao Orchestrator sem conhecer o Adapter ou o provedor concreto.

`AIProviderRequest` e `AIProviderResponse` pertencem à fronteira `IAIProvider`; sua definição normativa está em [AI Provider Contracts](../11-ai-provider-contracts.md). O AI Engine constrói a requisição, `IAIProvider` a recebe e retorna `AIProviderResponse`, e o Adapter implementador traduz os contratos para o provedor externo. Esses contratos não são sinônimos de `Request`, `Context` ou `Result`. O AI Engine converte `AIProviderResponse` em `Result`; o Adapter não conhece `Result`.

---

# 3. Responsabilidades

Compete exclusivamente ao AI Engine:

* validar que o conteúdo é textual antes de qualquer outra operação;
* construir `AIProviderRequest` a partir do histórico conversacional disponível em `Context.memory_entries`, seguido de `Request.message`, e utilizar assincronamente o contrato `IAIProvider`;
* interpretar `AIProviderResponse` normalizada e convertê-la em uma variante de `Result`;
* converter as exceções conhecidas do provider em `ControlledFailureResult` conforme códigos estáveis;
* deixar propagar exceções inesperadas, sem captura genérica;
* devolver `Result` ao Orchestrator.

Com a integração de Knowledge, ainda pendente, também competirá ao AI Engine consultar `IKnowledgeRetriever`, aplicar a `KnowledgePolicy` (que contém `KnowledgeMode` e os limites configurados) quando habilitado, e coordenar recuperação e geração sequencialmente.

O Adapter que implementa `IAIProvider` encapsula as diferenças entre modelos, fornecedores, SDKs e APIs. A seleção e a injeção dessa implementação pertencem ao Composition Root.

O AI Engine não toma decisões sobre quando utilizar Inteligência Artificial e não constrói `Response`.

Essa responsabilidade pertence exclusivamente ao Decision Engine.

---

# 4. Fora do Escopo

O AI Engine nunca deve:

* selecionar estratégias de execução;
* coordenar o fluxo arquitetural;
* executar regras determinísticas;
* implementar regras de negócio;
* construir respostas finais;
* comunicar-se diretamente com canais externos.

Sua responsabilidade limita-se à utilização da capacidade de processamento de linguagem natural disponibilizada pelos provedores de IA.

---

# 5. Entradas

O AI Engine recebe do Orchestrator:

* `Request`;
* `Context` preparado pelo Pipeline, que pode conter `memory_entries` recuperadas pelo MemoryRetrievalStep.

O AI Engine projeta as entradas de `Context.memory_entries` como mensagens anteriores, preservando papéis, textos e ordem cronológica. Em seguida, acrescenta `Request.message` por último, como mensagem do usuário. `MemoryEntry.sequence` não é usado na projeção. Nenhum outro campo de Context é incorporado.

Na arquitetura aprovada, com Knowledge habilitado, o AI Engine validará primeiro que o conteúdo é textual e codificável em UTF-8 estrito, consultará o Retriever com a mensagem atual e preparará instruções SYSTEM confiáveis e evidências USER não confiáveis, mantendo a pergunta original separada. A ordem será: SYSTEM, histórico integral, evidências, quando existirem, e pergunta. Sem Knowledge, a projeção permanecerá exatamente a atual.

O AI Engine não consulta o Memory Provider: a recuperação ocorre no Pipeline, antes da seleção do Executor, e chega como dado do `Context`. Assim, o AI Engine não conhece o armazenamento nem o limite de histórico, e uma falha de recuperação não impede a geração. Sem identidade de conversa, sem turnos anteriores ou após uma falha de recuperação, `memory_entries` está vazio e somente a mensagem atual é enviada.

O AI Engine envia todo o histórico recebido, sem verificar se ele cabe na capacidade do modelo. O gerenciamento dessa janela depende de decisão arquitetural futura, registrada como [S5-01](../../sprints/sprint-05-memory-provider.md#s5-01).

A mensagem atual não é duplicada porque o turno é persistido somente depois da construção da Response. Sem Knowledge, não cria mensagem SYSTEM nem fontes. Com Knowledge habilitado, aplicará as regras de SYSTEM e de evidências definidas em [AI Provider Contracts](../11-ai-provider-contracts.md) e nas ADRs 029, 031 e 032. A política de ausência de evidências está na ADR-031.

---

# 6. Saídas

Após aguardar a geração do modelo, o AI Engine converte a resposta normalizada em `Result` e o devolve ao Orchestrator.

Conforme a [ADR-025](../../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md), geração concluída produz `SuccessResult` somente quando `content` não é `None` e `content.strip()` não é vazio. `None`, `""` e somente espaços produzem `ControlledFailureResult(code="ai_empty_response")`. Limite de saída, bloqueio de conteúdo e exceção conhecida do provider também produzem `ControlledFailureResult`. Texto de recusa numa geração concluída com texto válido é conteúdo normal. O AI Engine não usa `NegativeResult` nem `NeedsInputResult` para classificar texto gerado. Exceções inesperadas propagam-se.

O AI Engine não depende de `Interpretation`, `InterpretationPolicy` ou `AIGenerationData`. Não atribui dados de geração a `Result.data`.

Na arquitetura aprovada, com Knowledge habilitado, a ausência de evidências seguirá a política configurada na composição (`STRICT_GROUNDED` ou `CONVERSATIONAL_WITH_NOTICE`). Falha operacional conhecida do Retriever produzirá `ControlledFailureResult(code="knowledge.retrieval_failed")`; exceções inesperadas serão propagadas. Fontes serão anexadas somente a respostas funcionais válidas com evidências. Os textos fixos e o formato das fontes estão na [ADR-031](../../adr/ADR-031-rag-evidence-policy.md).

O restante da arquitetura permanece completamente independente do formato utilizado pelo provedor.

---

# 7. AI Providers

O AI Engine depende do contrato `IAIProvider` para geração. A arquitetura aprovada acrescenta as dependências opcionais `IKnowledgeRetriever` e `KnowledgePolicy`, fornecidas juntas, para recuperação documental e aplicação de `KnowledgeMode` e dos limites. O AI Engine não conhece implementações concretas.

```mermaid
flowchart LR

CompositionRoot["Composition Root"] -->|Seleciona e instancia| ProviderAdapter["Adapter configurado"]
CompositionRoot -->|Injeta implementação de IAIProvider| AIEngine
AIEngine -->|AIProviderRequest| IAIProvider["Contrato IAIProvider"]
IAIProvider -. implementado por .-> ProviderAdapter
ProviderAdapter -->|SDK/API específicos| ExternalProvider["OpenAI, Claude, Gemini, Ollama ou outro provedor"]
```

O Adapter de IA implementa `IAIProvider` e traduz o contrato para o provedor externo. O Composition Root seleciona, instancia e injeta a implementação; na arquitetura aprovada, fará o mesmo com a de `IKnowledgeRetriever`, quando Knowledge estiver habilitado.

Isso permite substituir modelos sem modificar qualquer outro componente do Assist Engine.

---

# 8. Independência dos Provedores

O Assist Engine não possui dependência arquitetural de qualquer fornecedor específico de Inteligência Artificial.

O AI Engine depende de `IAIProvider` para geração. O Adapter de IA implementa o contrato `IAIProvider` e encapsula o SDK e os detalhes específicos do provedor externo; o Composition Root seleciona e injeta a implementação configurada.

Essa abordagem permite:

* substituir provedores;
* utilizar múltiplos modelos;
* executar modelos locais;
* incorporar novos fornecedores futuramente.

O Core permanece completamente independente dessas decisões.

---

# 9. Dependências Permitidas

O AI Engine pode conhecer:

* o contrato `IAIProvider`;
* modelos internos da requisição;
* modelos internos do resultado;
* `AIProviderRequest` e `AIProviderResponse`, definidos para a fronteira `IAIProvider`;
* exceções conhecidas da fronteira `IAIProvider`;
* `KnowledgePolicy` e `KnowledgeMode`, `IKnowledgeRetriever`, seus modelos e `KnowledgeRetrievalError`, conforme a ADR-029, quando a integração for implementada.

Nenhuma implementação concreta deve ser conhecida pelo restante do Core.

---

# 10. Dependências Proibidas

O AI Engine nunca deve conhecer diretamente:

* canais de comunicação;
* Pipeline;
* Decision Engine;
* Response Builder;
* Memory Provider;
* implementação concreta de Knowledge, índice ou mecanismo de busca;
* Tool Engine;
* Rule Engine;
* módulos de negócio.

Sua responsabilidade limita-se ao processamento de linguagem natural.

---

# 11. Ciclo de Vida

O AI Engine participa apenas durante a execução da estratégia selecionada.

```mermaid
sequenceDiagram

participant Orchestrator

participant AIEngine

participant IAIProvider
participant ProviderAdapter
participant ExternalProvider

Orchestrator->>AIEngine: await execute(Request, Context com memory_entries)

AIEngine->>AIEngine: Projeta histórico + mensagem atual

AIEngine->>IAIProvider: await generate(AIProviderRequest)

IAIProvider->>ProviderAdapter: Chamada do contrato

ProviderAdapter->>ExternalProvider: Solicitação via SDK/API

ExternalProvider-->>ProviderAdapter: Resposta do provedor

ProviderAdapter-->>IAIProvider: Resposta conforme contrato

IAIProvider-->>AIEngine: Resposta

AIEngine-->>Orchestrator: Result
```

Após devolver o resultado ao Orchestrator, sua participação é encerrada. A execução é sequencial; async não implica concorrência ou paralelismo.

---

# 12. Regras Arquiteturais

O AI Engine deve obedecer às seguintes regras:

* depender somente de contratos do Core: `IAIProvider` para geração e, conforme a ADR-029, `IKnowledgeRetriever` e `KnowledgePolicy` como dependências opcionais fornecidas juntas para recuperação;
* nunca conhecer implementações concretas do Core;
* nunca conhecer Adapters, provedores externos ou SDKs;
* nunca decidir quando utilizar IA;
* nunca implementar regras de negócio;
* devolver resultados padronizados ao Orchestrator;
* permanecer independente de qualquer fornecedor específico.

Essas regras garantem a substituição transparente dos provedores de IA.

---

# 13. Relação com os AI Providers

O AI Engine representa a camada arquitetural responsável pelo processamento de linguagem natural. Para a geração, depende exclusivamente do contrato `IAIProvider`.

O Adapter implementa `IAIProvider` e encapsula a integração com o provedor externo e seu SDK. O Composition Root seleciona, instancia e injeta a implementação configurada; o AI Engine não conhece provedores concretos.

Essa separação permite que o Assist Engine evolua tecnologicamente sem comprometer sua arquitetura.

---

# 14. Relação com os Demais Executores

O AI Engine representa a estratégia utilizada quando uma requisição exige capacidades que não podem ser atendidas por regras determinísticas ou ferramentas.

Conforme estabelecido pelas decisões arquiteturais do projeto, a Inteligência Artificial deve ser utilizada apenas quando as demais estratégias não forem suficientes para atender a solicitação.

Essa filosofia reduz custos operacionais, aumenta previsibilidade e preserva o caráter determinístico da arquitetura sempre que possível.

---

# 15. Possíveis Evoluções

A arquitetura permite diversas evoluções para o AI Engine.

Entre elas:

* múltiplos provedores simultâneos;
* seleção dinâmica de modelos;
* fallback entre provedores;
* balanceamento de carga;
* cache de respostas;
* observabilidade específica;
* métricas de consumo;
* monitoramento de tokens;
* otimização automática de prompts.

Todas essas evoluções permanecem restritas ao AI Engine e aos contratos dos AI Providers.

---

# 16. Considerações Finais

O AI Engine representa a capacidade arquitetural de processamento de linguagem natural do Assist Engine.

Ao abstrair completamente os provedores de Inteligência Artificial, preserva a independência tecnológica do Core e garante que novos modelos possam ser incorporados sem alterações na arquitetura.

Essa abordagem reforça um dos princípios fundamentais do projeto: a Inteligência Artificial é uma capacidade especializada do sistema, e não o seu elemento central. O Assist Engine permanece responsável pela coordenação, pelas decisões arquiteturais e pela lógica da aplicação, utilizando IA apenas quando essa for a estratégia mais adequada para atender uma requisição.

---

## Referências Knowledge

- [ADR-028 — Contrato e Fronteira da Capacidade Knowledge](../../adr/ADR-028-knowledge-retrieval-contracts.md)
- [ADR-029 — Integração de Knowledge no AIEngine](../../adr/ADR-029-knowledge-integration-in-ai-engine.md)
- [ADR-031 — Política de Evidências e Ausência de Resultados](../../adr/ADR-031-rag-evidence-policy.md)
- [ADR-032 — Segurança e Rastreabilidade de Evidências RAG](../../adr/ADR-032-rag-security-and-traceability.md)
