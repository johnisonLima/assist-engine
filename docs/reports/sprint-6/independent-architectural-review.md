# Revisão Arquitetural Independente — Sprint 6 (RAG)

**Data da revisão:** 2026-12-30  
**Natureza:** Parecer técnico independente e crítico sobre as propostas D1–D14 para a Sprint 6 (RAG).  
**Caráter:** Não normativo. Nenhuma decisão está aprovada, nenhuma ADR foi criada e nenhum arquivo de código ou documentação oficial foi alterado.

**Convenção epistêmica:**  
- **[Fato]** — verificado diretamente no código-fonte, em testes ou em ADRs/documentação do repositório.  
- **[Interpretação]** — inferência arquitetural sustentada pelos fatos e princípios vigentes.  
- **[Hipótese]** — projeção ou efeito provável que depende de validação empírica.  
- **[Em aberto]** — ponto que exige decisão humana antes da implementação.

---

## 1. Escopo e Metodologia

Esta revisão avalia criticamente as 14 propostas arquiteturais (D1–D14) apresentadas para o MVP de RAG do Assist Engine, confrontando-as diretamente com:

- O código efetivamente implementado em `system/src/` e os contratos testados em `system/tests/`.
- Os ADRs aceitos: **ADR-002**, **ADR-004**, **ADR-005**, **ADR-007**, **ADR-008**, **ADR-009**, **ADR-011**, **ADR-012**, **ADR-018**, **ADR-019**, **ADR-021**, **ADR-022**, **ADR-023**, **ADR-024**, **ADR-025**, **ADR-026** e **ADR-027**.
- A documentação normativa vigente (especialmente `11-ai-provider-contracts.md`, `09-core-execution-contracts.md`, `02-architecture-v1.md`, `04-components/09-ai-engine.md`, `04-components/05-orchestrator.md`, `04-components/06-decision-engine.md` e `09-forbidden-dependencies.md`).

Foram priorizados: detecção de falhas concretas de modelagem, conflitos com ADRs ou testes existentes, riscos de comportamento silenciosamente incorreto, acoplamentos ocultos, responsabilidades excessivas e abstrações prematuras.

---

## 2. Arquivos e Contratos Examinados

### Código e configuração (`system/`)
- [composition_root.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L1-L194)
- [pyproject.toml](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml#L1-L22)
- [context.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/context.py#L1-L25), [request.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/request.py#L1-L19), [message.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/message.py#L1-L19), [result.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L1-L40), [response.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L1-L12), [memory_entry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L1-L32), [capability.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/capability.py#L1-L18)
- [orchestrator.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L1-L53), [decision_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L1-L65), [executor.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/executor.py#L1-L13), [capability_recognizer.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/capability_recognizer.py#L1-L21)
- [pipeline.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline.py#L1-L51), [pipeline_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline_step.py#L1-L11), [context_builder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/context_builder.py#L1-L8), [response_builder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L1-L7)
- [ai_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L1-L153), [ai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L1-L69), [ai/exceptions.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/exceptions.py#L1-L26)
- [openai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L1-L139)
- [memory_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_provider.py#L1-L43), [memory_retrieval_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L1-L41), [conversation_memory_recorder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L1-L38), [memory/logging.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/logging.py#L1-L19)
- [tools/contracts.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L1-L165), [tools/registry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L1-L28), [tools/tool_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/tool_engine.py#L1-L89)

### Testes examinados
- [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py#L1-L58)
- [test_ai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_provider.py#L1-L83)
- [test_ai_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L1-L276)
- [test_openai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/infrastructure/ai/test_openai_provider.py#L1-L222)

### Documentação e ADRs
- `ADR-002`, `ADR-004`, `ADR-005`, `ADR-007`, `ADR-008`, `ADR-009`, `ADR-011`, `ADR-012`, `ADR-019`, `ADR-021`, `ADR-022`, `ADR-023`, `ADR-024`, `ADR-025`, `ADR-026`, `ADR-027`.
- `docs/architecture/02-architecture-v1.md`, `09-core-execution-contracts.md`, `11-ai-provider-contracts.md`, `04-components/04-pipeline.md`, `05-orchestrator.md`, `06-decision-engine.md`, `09-ai-engine.md`, `12-dependencies/05-dependency-matrix.md`, `12-dependencies/09-forbidden-dependencies.md`.
- `docs/project-status.md`, `docs/sprints/sprint-05-memory-provider.md`.
- Relatórios anteriores da Fase 1: [phase-1-architectural-analysis.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/reports/sprint-6/phase-1-architectural-analysis.md) e [phase-1-complementary-analysis.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/reports/sprint-6/phase-1-complementary-analysis.md).

---

## 3. Constatações sobre a Arquitetura Atual

Fatos verificados diretamente no código e nos testes que impactam a proposta D1–D14:

1. **[Fato] Armadilha concreta no `OpenAIProvider` para novos papéis de mensagem:**  
   Em [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100):
   ```python
   def _to_openai_message(message: AIProviderMessage) -> ChatCompletionMessageParam:
       if message.role is AIProviderMessageRole.USER:
           return ChatCompletionUserMessageParam(role="user", content=message.content)

       return ChatCompletionAssistantMessageParam(
           role="assistant", content=message.content
       )
   ```
   Se `AIProviderMessageRole.SYSTEM` for adicionado sem atualizar esse `if/else`, **toda mensagem `SYSTEM` será silenciosamente enviada à OpenAI como `role="assistant"`**.

2. **[Fato] Contrato de `AIEngine` exige envio integral do histórico recuperado:**  
   [test_ai_engine.py:130-137](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L130-L137) (`test_whole_history_is_sent`) fixa explicitamente a regra de que o `AIEngine` **não corta** `Context.memory_entries` — o limite pertence à recuperação (`MemoryRetrievalStep`).

3. **[Fato] `AIProviderRequest` não valida presença de mensagem `user`:**  
   [ai_provider.py:34-46](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L34-L46) valida apenas `if not self.messages`. Se `SYSTEM` for incluído no enum, uma requisição contendo **somente** `SYSTEM` será aceita pelo contrato.

4. **[Fato] `ControlledFailureResult` é automaticamente ignorado pela memória:**  
   [conversation_memory_recorder.py:16,28-29](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L16) grava apenas `SuccessResult`, `NegativeResult` e `NeedsInputResult`. Logo, um `ControlledFailureResult(code="knowledge.retrieval_failed")` não polui o histórico da conversa.

5. **[Fato] `ConversationMemoryRecorder` grava `result.content` na íntegra:**  
   Qualquer seção textual de "Fontes consultadas" anexada a `Result.content` será gravada em todas as respostas futuras no banco SQLite de memória e reenviada nos turnos seguintes ao LLM (interação direta com **S5-01**).

6. **[Fato] Isolamento do Core e de `core.domain` é garantido por AST:**  
   [test_core_isolation.py:8-58](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py#L8-L58) impede importações de infraestrutura no Core, impede que `core.domain` importe outras camadas do Core e garante que apenas `core.memory` importe `core.memory.memory_provider`. [test_ai_engine.py:170-180](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L170-L180) também verifica que `core.ai.ai_engine` não importa `core.memory`.

7. **[Fato] `AIEngine` atual não tem *tool calling* nem execução de ações:**  
   [openai_provider.py:67-71](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L67-L71) envia apenas `model` e `messages`. No estado atual, *prompt injection* indireto não consegue disparar Tools diretamente — seu impacto concentra-se em manipulação da resposta textual, desobediência a instruções de ancoragem e eventual vazamento de instruções do prompt.

8. **[Fato] `DecisionEngine` é síncrono e não possui política geral de seleção:**  
   [decision_engine.py:29-65](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L29-L65) apenas consulta todos os `CapabilityRecognizer` recebidos: 0 → `fallback_executor`, >1 → `AmbiguousIntentExecutor`, 1 → `capability_executor`.

9. **[Fato] `Result` não tem `data` nem `Generic[T]`, e `Response` tem apenas `content` e `id`:**  
   [result.py:5-40](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L5-L40), [response.py:5-12](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L5-L12) e [response_builder.py:5-7](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L5-L7).

---

## 4. Análise Individual das Decisões D1–D14

### D1 — Fronteira da capacidade Knowledge
- **Veredicto:** **Aprovável**
- **Problema:** Evitar acoplar conhecimento documental externo à memória conversacional (`IMemoryProvider`).
- **Avaliação:** **[Fato]** `ADR-005`, `ADR-012`, `ADR-019` e `ADR-027` excluem explicitamente RAG da memória conversacional. Criar uma fronteira própria (`core/knowledge/`) respeita `ADR-002` (Hexagonal) e `ADR-007` (Core agnóstico a negócio), mantém `Knowledge` independente de `Memory` e permite evolução independente.
- **Ressalva:** Evitar criar um pacote inchado — no MVP, basta o mínimo para a porta de consulta, exceção da fronteira e modelos estritamente necessários. Não colocar modelos em `core/domain/` se não forem trafegar em `Context` ou ser compartilhados por múltiplas camadas (para evitar poluir `core/domain/` sem necessidade).
- **Alternativas:** (a) reutilizar `IMemoryProvider` — rejeitada por conflito direto com `ADR-019`/`ADR-027`; (b) embutir no `core/ai/` — enfraquece reuso futuro fora do caminho de IA.
- **Compatibilidade ADR:** Totalmente compatível com `ADR-002`, `ADR-005`, `ADR-007`, `ADR-012`, `ADR-019`, `ADR-027`.

### D2 — Responsabilidade pela recuperação (`AIEngine` consome `IKnowledgeRetriever`)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Conectar a pergunta do usuário (`Request.message`) à porta assíncrona de recuperação sem quebrar `Pipeline`, `Orchestrator` ou `DecisionEngine`.
- **Avaliação:** **[Interpretação]** Do ponto de vista pragmático para o MVP, é a alternativa de **menor raio de impacto**: `AIEngine` já recebe `Request` e `Context`, já é `async`, já só roda quando `DecisionEngine` escolhe o fallback de IA, e mantém `Orchestrator`/`Pipeline` intactos.
- **Tensões reais que exigem registro em ADR:**
  1. **Ampliação de responsabilidade do `AIEngine`:** [09-ai-engine.md:54-62,166-190](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L54-L62) e [02-architecture-v1.md:223](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L223) definem o `AIEngine` como responsável *exclusivamente* pela comunicação com `IAIProvider`. Essa mudança precisa ser explicitada em ADR e na ficha de dependências do `AIEngine`.
  2. **Tensão com ADR-009:** se no futuro existir uma estratégia determinística que responda diretamente a partir de documentos (prioridade 4 da ADR-009) sem chamar LLM (prioridade 7), acoplar a consulta exclusivamente ao `AIEngine` obrigará refatoração ou extração posterior.
  3. **Injeção explícita e opcional:** `knowledge_retriever: IKnowledgeRetriever | None = None` (ou obrigatório sem default silencioso, seguindo o rigor de `Orchestrator.__init__` em [orchestrator.py:20-26](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L20-L26), onde `memory_recorder: IMemoryRecorder | None` **não tem default** para evitar omissão acidental na composição).
- **Alternativas:** `PipelineStep` (exige alterar ADR-008/022/024 para dar acesso à query e roda antes da decisão); `Orchestrator` pós-decisão (vaza conhecimento de estratégia); Executor RAG próprio (esbarra no isolamento entre Executores ou duplica `ADR-025`).
- **Ajustes necessários:** (a) formalizar em ADR a permissão `AIEngine → IKnowledgeRetriever`, (b) manter `IKnowledgeRetriever` exclusivamente de **leitura**, (c) não dar valor padrão silencioso no construtor do `AIEngine` se a convenção do Core for composição explícita, e (d) reconhecer que é decisão de MVP revisável se houver resposta documental determinística.

### D3 — Coordenação entre recuperação e geração dentro do `AIEngine`
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Orquestrar a sequência `consulta → recuperação → prompt → provider → Result` sem introduzir um novo orquestrador global nem quebrar executores isolados.
- **Avaliação:** **[Interpretação]** Manter `Orchestrator` e `Pipeline` alheios a RAG é um ganho real de simplicidade e coesão no MVP. Porém, colocar todos os 6 passos diretamente em `AIEngine.execute` traz dois problemas:
  1. **O passo 2 ("Avaliar a necessidade de conhecimento externo") é o ponto mais frágil** (ver D4) e mistura decisão/roteamento dentro do Executor.
  2. **Risco de inflar `AIEngine`** (`ai_engine.py` hoje tem apenas 153 linhas, limpas e lineares). Misturar recuperação, orçamento de caracteres, delimitação contra injection, montagem de prompt, formatação de fontes e mapeamento de erros de `IAIProvider` em um único método compromete legibilidade e testabilidade.
- **Ajustes necessários:** (a) remover/reformular o passo 2 conforme D4, (b) isolar a construção de `AIProviderRequest` (projeção de histórico + evidências + instruções) e a formatação de fontes em funções puras/auxiliar interno testável, mantendo `AIEngine.execute` focado em coordenação linear, (c) respeitar estritamente `ADR-024` (tudo sequencial com `await`).
- **Compatibilidade ADR:** Compativel com `ADR-022` e `ADR-024`; exige evolução documentada de `09-ai-engine.md` (e nota de relação com `ADR-025`).

### D4 — Critério determinístico de recuperação ("saudação não recupera; regra/procedimento recupera")
- **Veredicto:** **Reformular**
- **Problema:** Evitar buscas documentais desnecessárias (ex.: em saudações) sem gastar uma chamada extra de LLM.
- **Avaliação crítica:** Esta é a **decisão mais frágil de toda a proposta**:
  1. **Cria um classificador de intenção improvisado dentro do `AIEngine`:** em [09-ai-engine.md:70,192](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L70) e na **ADR-018**, identificação de intenção e seleção de comportamento pertencem ao `DecisionEngine`, não ao `AIEngine`.
  2. **Risco elevado de falsos negativos silenciosos:** heurísticas léxicas/regex para distinguir "saudação" de "pergunta sobre regra/procedimento" falham em casos triviais de português natural (ex.: *"Oi, tudo bem? Qual o prazo de cancelamento?"*, *"Meu pedido veio errado, e agora?"*, *"Como faço isso?"*). Quando ocorre um falso negativo, **o sistema pula silenciosamente o RAG e responde sem evidência documental** — erro difícil de detectar pelo usuário.
  3. **Otimização prematura no MVP:** com busca textual local determinística (**D7**), o custo de consultar o índice é desprezível (microssegundos/milissegundos, offline, zero tokens). Introduzir uma política + interface substituível para evitar uma busca local barata adiciona complexidade, abstração e risco de bug sem ganho proporcional.
- **Alternativas viáveis:**
  - *Recomendada para o MVP:* **sempre consultar** `IKnowledgeRetriever` quando ele estiver composto/habilitado no `AIEngine` (com busca textual local, se a saudação *"Oi!"* não der match em nenhum termo documental, retorna `chunks=()` naturalmente, sem falso negativo em perguntas reais!).
  - *Evolução futura (quando houver custo real de embeddings/API externa):* mover o critério para política explícita de roteamento no `DecisionEngine` (ADR-009/ADR-018) ou decisão explícita baseada em sinais estruturados — não como classificador oculto dentro do `AIEngine`.
- **Compatibilidade ADR:** Em conflito conceitual com `ADR-018` e `09-ai-engine.md` (decisão/intenção fora do `AIEngine`).

### D5 — Modelos de domínio (`KnowledgeDocument`, `KnowledgeChunk`, `KnowledgeRetrievalRequest`, `KnowledgeRetrievalResult`)
- **Veredicto:** **Reformular**
- **Problema:** Representar de forma imutável, explícita e agnóstica à tecnologia os documentos, trechos, consulta e resultado da recuperação.
- **Defeito concreto encontrado:** **[Fato]** Na proposta:
  - `KnowledgeDocument` tem `document_id`, `source`, `title`.
  - `KnowledgeChunk` tem `chunk_id`, `document_id`, `content`, `position`.
  - `KnowledgeRetrievalResult` tem apenas `chunks`.
  - **Consequência:** `KnowledgeRetrievalResult` **não carrega `source` nem `title`!** O `AIEngine` não consegue produzir a lista legível de fontes pedida em **D12** usando apenas `KnowledgeRetrievalResult.chunks`, a menos que faça uma segunda chamada de lookup ao retriever (acoplamento/I/O extra não previsto) ou perca `source`/`title` (inviabilizando D12).
- **Outros pontos críticos:**
  - `KnowledgeDocument` não define `content` (nem regra de não vazio): se for apenas metadado de origem para citação, o nome `DocumentSource` ou `KnowledgeSource` é mais claro; se for unidade de ingestão, faltam dados e validações.
  - `KnowledgeRetrievalRequest` mistura `query` com `max_content_length` sem definir a semântica quando um único chunk excede `max_content_length` (descartar ou truncar? se truncar, risco de cortar frase/negação pela metade!).
  - Não fica explícito se `KnowledgeChunk` valida tipos/não vazio (atenção à lição da Sprint 5 em `S5-17`: [sprint-05-memory-provider.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/sprint-05-memory-provider.md#L166)) e se `chunks` é `tuple[KnowledgeChunk, ...]` (imutável, como `Context.memory_entries` e `AIProviderRequest.messages`).
  - Omitir `score` obrigatório no contrato inicial **é correto** — evita acoplar a porta a uma escala específica (BM25 vs. cosseno).
- **Recomendação de reformulação:**
  - Garantir que cada trecho retornado carregue sua origem (seja por composição `RetrievedChunk`/`KnowledgeEvidence` contendo `chunk` + `source`/`title`, ou por `KnowledgeRetrievalResult` contendo `chunks` + `documents` indexados/pareados de forma inequívoca e validada).
  - Definir `tuple` imutável e validações explícitas em `__post_init__` (texto não vazio, `position >= 0`, `limit >= 1`, `max_content_length >= 1`, rejeitar `bool` como `int`, seguindo [memory_entry.py:28-31](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L28-L31)).
  - Manter esses modelos em `core/knowledge/` (não em `core/domain/`) enquanto não precisarem entrar em `Context`.
- **Compatibilidade ADR:** Alinhado a `ADR-002` e `ADR-012` após correção da lacuna de origem.

### D6 — Contrato `AIProviderRequest` (adicionar papel `SYSTEM`)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Separar instruções confiáveis do engine da fala do usuário e das evidências documentais externas.
- **Avaliação:** **[Interpretação]** Adicionar `SYSTEM` ao contrato agnóstico é tecnicamente saudável e suportado pelas principais APIs (com tradução específica em cada Adapter: OpenAI Chat Completions usa `role="system"`, Anthropic usa campo `system` top-level, Gemini usa `system_instruction`, etc.).
- **Problemas concretos e ajustes obrigatórios:**
  1. **Defeito latente em [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100):** hoje `_to_openai_message` trata qualquer papel diferente de `USER` como `ASSISTANT`! É obrigatório substituir o `if/else` por mapeamento explícito (ou `match`/exceção para papel desconhecido) e adicionar teste de regressão em `test_openai_provider.py`.
  2. **Validação de `AIProviderRequest`:** [ai_provider.py:34-46](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L34-L46) aceitaria uma requisição contendo *apenas* mensagens `SYSTEM` (sem nenhuma mensagem `USER`/`ASSISTANT`). Vale definir se `SYSTEM` exige pelo menos uma mensagem não-`SYSTEM`, bem como regras de posição (ex.: `SYSTEM` apenas no início) e cardinalidade, para manter compatibilidade com provedores que não aceitam `system` intercalado no meio da conversa.
  3. **Atualização documental normativa (ADR-021):** [11-ai-provider-contracts.md:27-33](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/11-ai-provider-contracts.md#L27-L33) afirma explicitamente *"nenhum outro valor é aceito"* e *"Não há mensagem system"*. A evolução deve ser registrada ali (propriedade documental da ADR-021).
  4. **Atenção à posição das evidências recuperadas:** colocar documentos recuperados (conteúdo **não confiável**) dentro de uma mensagem `SYSTEM` seria um erro grave de segurança (eleva dado externo ao nível de instrução confiável!). Apenas instruções do engine vão em `SYSTEM`; evidências delimitadas devem ficar em mensagem `USER` (ou bloco claramente marcado como dados não confiáveis, separado da instrução `SYSTEM`).
  5. **Compatibilidade com `ADR-027`:** o histórico em `Context.memory_entries` continua restrito a `MessageRole` (`USER` e `ASSISTANT`) — `SYSTEM` pertence somente a `AIProviderMessageRole`, não a `MessageRole` nem `MemoryEntry`!
- **Compatibilidade ADR:** Compatível com `ADR-004` e `ADR-021` mediante atualização de `11-ai-provider-contracts.md` e preservação de `MessageRole`.

### D7 — Estratégia de recuperação (busca textual determinística no MVP)
- **Veredicto:** **Aprovável**
- **Problema:** Validar a arquitetura e entregar a primeira resposta com documentos externos sem introduzir banco vetorial, embeddings e custo/infraestrutura prematuros.
- **Avaliação:** **[Interpretação]** Excelente escolha para MVP: zero novas dependências em [pyproject.toml](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml), 100% determinística, rápida, offline, fácil de testar e alinhada à `ADR-009` e ao princípio de simplicidade.
- **Limitações que devem ser reconhecidas explicitamente:**
  - Não resolve sinônimos, paráfrases nem perguntas sem sobreposição lexical com o documento.
  - Em português, flexão verbal/plural e acentuação podem derrubar recall se a normalização for ingênua.
  - Não valida abstração de embeddings nem reindexação vetorial.
  - O contrato `IKnowledgeRetriever` **não** pode expor termos específicos de busca textual (keywords obrigatórias, sintaxe SQL/FTS).
- **Compatibilidade ADR:** Totalmente compatível com `ADR-002`, `ADR-007` e `ADR-009`.

### D8 — Ingestão documental (separada de recuperação, TXT/MD)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Alimentar o índice documental sem acoplar o caminho crítico de consulta a parsers, leitura de disco ou administração de corpus.
- **Avaliação:** **[Interpretação]** Separar ingestão (offline / infraestrutura) de recuperação (online / porta no Core) e restringir o MVP a `.txt` e `.md` é proporcional e sensato.
- **Lacunas e ajustes necessários:**
  1. **Onde mora a ingestão:** deve ficar explicitamente fora de `core/` (ex.: `infrastructure/knowledge/`), invocada na composição/bootstrap — não como dependência do `AIEngine`.
  2. **Regras mínimas que faltam para evitar comportamento silenciosamente quebrado:**
     - o que fazer com arquivo vazio ou composto apenas por espaços (rejeitar ou ignorar com registro?);
     - encoding inválido (ex.: não UTF-8 ou surrogates isolados, análogo a `S5-09`);
     - deduplicação de `document_id` (recusar como `InMemoryToolRegistry` em [registry.py:22-23](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L22-L23) ou substituir?);
     - geração estável de `chunk_id` (ex.: derivada deterministicamente de `document_id` + `position`, para não variar a cada execução);
     - consistência: nenhum chunk órfão sem documento correspondente.
  3. **Contrato mínimo de fronteira:** definir claramente se o MVP usa uma única classe de índice na infraestrutura que recebe documentos no bootstrap e expõe `IKnowledgeRetriever`, evitando criar uma porta `IKnowledgeIndexer` no Core antes de existir mais de um consumidor/caso de uso real.
- **Compatibilidade ADR:** Compatível com `ADR-002` e `ADR-007`.

### D9 — Ausência de resultados e falhas (`knowledge.retrieval_failed`)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Distinguir claramente sucesso com evidências, ausência legítima de evidências e falha operacional da fonte de conhecimento.
- **Avaliação:** **[Fato]** Usar `ControlledFailureResult(code="knowledge.retrieval_failed")` para falha conhecida de recuperação combina perfeitamente com [conversation_memory_recorder.py:16](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L16) (falha controlada não é gravada na memória) e é mais seguro do que degradar silenciosamente como `MemoryRetrievalStep` (que em RAG poderia induzir o modelo a responder com conhecimento paramétrico fingindo base documental).
- **Ajustes necessários:**
  1. **Política para ausência de resultados (`chunks == ()`) ainda está vaga:** o texto diz que "é válida, não é uma falha", mas **não diz o que o `AIEngine` faz**. Há duas opções muito diferentes:
     - *(a)* chamar o `IAIProvider` normalmente (o modelo pode responder com conhecimento geral — mas isso conflita com a promessa de "resposta fundamentada" caso o usuário espere resposta restrita ao corpus);
     - *(b)* chamar o `IAIProvider` com instrução explícita de que **não foram encontrados documentos relevantes** (ou responder deterministicamente sem chamar o LLM — economizando tokens e evitando alucinação, em linha com `ADR-009`!).
     Essa escolha **precisa** estar explícita antes da implementação.
  2. **Exceções conhecidas vs. inesperadas:** definir uma exceção específica da fronteira (ex.: `KnowledgeRetrievalError`), capturada exclusivamente pelo `AIEngine` para converter em `ControlledFailureResult(code="knowledge.retrieval_failed")`; **exceções inesperadas devem propagar** (nunca `except Exception`), seguindo `ADR-025` e `09-core-execution-contracts.md`.
  3. **Logging seguro:** análogo a [ai_engine.py:139-153](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L139-L153), registrar apenas código e tipos de exceção, sem texto de consulta, conteúdo documental nem caminhos sensíveis.
  4. **Sobre degradação em falha:** para o MVP de RAG, **falhar explicitamente (`knowledge.retrieval_failed`) é mais seguro** do que degradar silenciosamente. Degradação opcional só faria sentido no futuro se o modo de operação admitir explicitamente respostas sem base documental *e* sinalizar isso claramente ao usuário.
- **Compatibilidade ADR:** Totalmente compatível com `ADR-023` e `ADR-025`.

### D10 — Limites de recuperação
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Evitar buscas ilimitadas, resultados não determinísticos e estouro da janela de contexto (agravando `S5-01`).
- **Avaliação:** **[Fato]** Exigir limites explícitos na composição segue o precedente de `ADR-027` (`MEMORY_HISTORY_LIMIT` obrigatório, sem default ilimitado). Usar caracteres como aproximação inicial evita puxar biblioteca de tokenização (`tiktoken`, etc.) no MVP.
- **Conflito/ambiguidade detectada:**
  1. D10 inclui *"Limite de conteúdo enviado ao provedor"*, mas **hoje [test_ai_engine.py:130-137](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L130-L137) garante que `AIEngine` NÃO corta `Context.memory_entries`!** Se D10 tentar limitar o tamanho *total* do prompt (histórico + evidências + pergunta), entrará em conflito direto com o contrato vigente da Sprint 5 (`test_whole_history_is_sent` / `S5-01`).
  2. D10 deve separar claramente:
     - **Limite de recuperação** (`limit` / `top_k` e `max_content_length` para o conjunto de chunks) — responsabilidade da consulta/configuração da porta de conhecimento.
     - **Orçamento total do prompt** (incluindo histórico conversacional) — pertence ao débito já aberto **S5-01** e não deve ser alterado silenciosamente dentro do `AIEngine` nesta Sprint.
  3. **Falta definir ordenação determinística em empate:** quando dois chunks tiverem o mesmo score (ou quando não houver score), especificar tie-breaker estável (ex.: `(document_id, position, chunk_id)`).
  4. **Falta definir semântica de `max_content_length`:** ao atingir o teto, o próximo chunk é descartado inteiro (mais seguro semanticamente) ou truncado? Descartar chunks excedentes (exceto eventualmente política explícita para um único chunk maior que o teto) evita frases cortadas ao meio.
- **Compatibilidade ADR:** Compatível com `ADR-027` desde que não altere silenciosamente a política de `memory_entries`.

### D11 — Segurança
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Reduzir riscos de *prompt injection* indireto, envenenamento e vazamento de conteúdo documental.
- **Avaliação crítica:** Os princípios listados são corretos — e a advertência de que `SYSTEM` não é defesa completa está certa —, **porém a maior parte do texto é declarativa** (*"não executar instruções presentes nos documentos"*, *"evitar que conteúdo documental substitua instruções internas"*), sem especificar salvaguardas verificáveis.
- **Ajustes concretos recomendados para o MVP:**
  1. **Escaping/neutralização de delimitadores:** se o prompt envolver evidências em marcadores (ex.: `<evidence>...</evidence>`), garantir que conteúdo documental contendo o marcador de fechamento não quebre a delimitação (escaping ou delimitador único/não colidente).
  2. **Não elevar evidência ao papel `SYSTEM`:** reforçar explicitamente que instruções confiáveis vão em `SYSTEM` e evidências documentais vão em seção rotulada como dados externos não confiáveis.
  3. **Logging seguro obrigatório:** a proposta D11 **omitiu** prevenção de vazamento de conteúdo documental em logs (padrão já obrigatório em `memory/logging.py` e `ai_engine.py`).
  4. **Validação de texto/encoding na ingestão e na saída da porta:** tratar surrogates isolados/UTF-8 inválido (pendência `S5-09` em [sprint-05-memory-provider.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/sprint-05-memory-provider.md#L126)) para não derrubar o `OpenAIProvider` com `UnicodeEncodeError`.
  5. **Reconhecer a limitação real:** hoje o Assist Engine não expõe *tool calling* ao LLM, o que reduz drasticamente o impacto de *prompt injection*; essa premissa deve ser reavaliada quando *tool calling* ou ações automáticas forem introduzidos.
- **Compatibilidade ADR:** Compatível com `ADR-021`, `ADR-025` e padrões de segurança já adotados na Sprint 5.

### D12 — Rastreabilidade (seção textual de fontes sem alterar `Result`/`Response`)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Permitir que o usuário veja de quais documentos vieram as evidências sem alterar `Result` nem `Response` no MVP.
- **Avaliação:** **[Interpretação]** Não alterar `Result`/`Response` no MVP evita antecipar a pendência de `Result.data` ([project-status.md:141](file:///home/john/projectServ/www/projetos/assist-engine/docs/project-status.md#L141)) e mantém `ResponseBuilder` intacto (`ADR-023`). Gerar a seção de fontes **deterministicamente** no código (em vez de pedir ao LLM que copie nomes de arquivos) evita alucinação de citações inexistentes!
- **Problemas encontrados:**
  1. **Bloqueada pela lacuna de D5:** D12 não pode ser implementada enquanto `KnowledgeRetrievalResult`/`KnowledgeChunk` não carregarem `source` e/ou `title`.
  2. **Risco real de falsa impressão de fundamentação:** se o retriever devolver um chunk pouco relevante e o modelo responder usando conhecimento paramétrico (ou ignorar o chunk), anexar *"Fontes consultadas: Doc X"* ainda pode induzir o usuário a acreditar que a resposta foi *validada* por X. O rótulo deve deixar claro o sentido exato (ex.: *"Fontes consultadas (trechos recuperados):"* — nunca *"Fontes que confirmam esta resposta"*), e não deve ser exibido quando `chunks == ()`!
  3. **Efeito na memória conversacional (`R17`):** **[Fato]** Como `ConversationMemoryRecorder` grava `result.content` inteiro ([conversation_memory_recorder.py:31-37](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L31-L37)), a lista de fontes anexada passará a fazer parte do histórico enviado em todos os turnos seguintes. Limitar/compactar essa seção (ex.: deduplicar por `document_id`, exibindo apenas `title`/`source` curtos) é recomendável.
- **Compatibilidade ADR:** Compatível com `ADR-023` e `ADR-025` (mas ver tensão com D13 abaixo).

### D13 — Decision Engine e ADR-009 (RAG não é Executor)
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Evitar reestruturar `DecisionEngine` e criar um novo Executor antes de haver necessidade comprovada.
- **Avaliação:** Manter `DecisionEngine` selecionando apenas os Executores existentes é coerente com o estágio atual (o `DecisionEngine` nem possui política geral além de `CapabilityRecognizer` — [decision_engine.py:29-65](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L29-L65)).
- **Duas tensões reais identificadas:**
  1. **Contradição parcial com D3 + D12:** D13 afirma *"Preservar a distinção entre: respostas determinísticas, respostas geradas sem evidências externas e respostas geradas com evidências recuperadas"*. Porém, com D3 (tudo dentro do `AIEngine`) e D12 (sem alteração em `Result`/`Response`), **nenhum componente fora do `AIEngine` consegue distinguir estruturalmente** uma resposta gerada *com* evidências de uma resposta gerada *sem* evidências! Essa distinção só existiria internamente (e eventualmente em log/texto formatado), o que precisa ser assumido honestamente em vez de afirmado como garantia estrutural do Core.
  2. **Tensão de longo prazo com a ordem de prioridade da ADR-009:** na [ADR-009:44-50](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-009-ai-last-resort.md#L44-L50), "4. Buscas locais e consultas estruturadas" precedem "7. Inteligência Artificial". No MVP, RAG requer síntese em linguagem natural (logo usa IA). Porém, a ADR deve registrar que essa colocação não proíbe que, futuramente, buscas documentais puramente determinísticas sejam selecionadas antes da IA pelo `DecisionEngine`.
- **Compatibilidade ADR:** Aceitável como decisão pragmática de MVP, desde que esclareça explicitamente as duas limitações acima.

### D14 — Testes
- **Veredicto:** **Aprovável com ajustes**
- **Problema:** Garantir confiabilidade, regressão zero e independência de serviços externos reais.
- **Avaliação:** A lista cobre bem os eixos principais e respeita o princípio da suíte atual (offline, sem credenciais).
- **Lacunas específicas que precisam ser incluídas:**
  1. **Isolamento arquitetural via AST:** estender [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py) para garantir que `core.knowledge` não importe `infrastructure`/`memory`, e que nenhum outro pacote indevido importe o adaptador concreto.
  2. **Regressão de `SYSTEM` no `OpenAIProvider`:** verificar no transporte HTTP simulado que `AIProviderMessageRole.SYSTEM` é serializado exatamente como `"role": "system"` (proteção contra o `if/else` de `openai_provider.py:93-100`).
  3. **Logging seguro:** teste análogo ao de [test_conversation_flow.py:206-216](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L206-L216) garantindo em nível `DEBUG` que conteúdo de documentos e consultas não chegam aos logs em sucesso ou falha.
  4. **Interação com memória conversacional:** testar que (a) em `knowledge.retrieval_failed` o turno **não** é gravado na memória, e (b) chunks brutos recuperados **não** entram em `memory_entries`.
  5. **Regressão de `test_whole_history_is_sent`:** garantir que `AIEngine` continua enviando todo `Context.memory_entries` recebido (não alterando silenciosamente a Sprint 5).
  6. **Escaping de delimitadores e surrogates/encoding inválido (S5-09)** em documentos e consultas.
  7. **Compatibilidade com Python 3.10** (versão mínima em [pyproject.toml:9](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml#L9)).
  8. **Testes da ingestão mínima:** arquivo vazio, encoding inválido, chunking determinístico, deduplicação de `document_id` e ordenação estável em empate.

---

## 5. Alternativas Arquiteturais Identificadas

| Questão | Proposta original | Alternativa recomendada / comparada | Ganho principal |
|---|---|---|---|
| **Onde disparar RAG (D2/D3)** | `AIEngine` via `IKnowledgeRetriever` | *(a)* Manter no `AIEngine` (MVP); *(b)* `PipelineStep` (exige query no `Pipeline`); *(c)* Executor RAG dedicado (exige extrair geração de `AIEngine` para evitar duplicar `ADR-025`). | **(a)** tem menor impacto no código atual; **(c)** é mais limpa para evoluir com `ADR-009` no longo prazo. |
| **Critério de recuperação (D4)** | Heurística determinística saudação vs. regra/procedimento dentro do `AIEngine` | **Sempre consultar** `IKnowledgeRetriever` no MVP (busca local determinística); só adicionar roteamento seletivo no `DecisionEngine` quando houver custo real (embeddings/API). | Elimina classificador improvisado e falsos negativos silenciosos. |
| **Origem no retorno (D5/D12)** | `KnowledgeRetrievalResult(chunks)` sem `source`/`title` | **Incluir origem no resultado** (`RetrievedChunk(chunk, source, title)` ou `documents` em `KnowledgeRetrievalResult`). | Torna D12 implementável sem segundo I/O nem perda de rastreabilidade. |
| **Ausência de resultados (D9)** | "Válida, não é falha" (comportamento indefinido) | Política explícita na composição/ADR: **(a)** resposta determinística sem chamar LLM (*"Não encontrei..."*), ou **(b)** instrução restritiva explícita ao LLM. | Evita alucinação e ambiguidade sobre o que ocorre com `chunks == ()`. |
| **Limite total vs. histórico (D10)** | "Limite enviado ao provedor" dentro da proposta RAG | Separar limite de **recuperação** (Sprint 6) do gerenciamento de **janela total + histórico** (`S5-01`). | Preserva `test_whole_history_is_sent` e evita refatoração escondida da Sprint 5. |

---

## 6. Conflitos com ADRs e Documentação Existente

| Proposta | Documento / ADR / Teste em conflito | Natureza do conflito |
|---|---|---|
| **D2 / D3** | [09-ai-engine.md:54-62,166-190](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L54-L62), [02-architecture-v1.md:223](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L223) | Define que `AIEngine` cuida *exclusivamente* da comunicação com `IAIProvider`. Exige ADR evolutiva e atualização da ficha de dependências. |
| **D4** | [ADR-018](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-018-intent-identification-in-decision-engine.md), [09-ai-engine.md:70,192](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L70) | Coloca classificação de intenção dentro do `AIEngine` em vez do `DecisionEngine`. |
| **D6** | [11-ai-provider-contracts.md:27-33](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/11-ai-provider-contracts.md#L27-L33) (`ADR-021`) e [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100) | Contrato normativo proíbe papel diferente de `user`/`assistant`; código do Adapter OpenAI mapeia não-`USER` para `assistant`. |
| **D10** | [test_ai_engine.py:130-137](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L130-L137) e [ADR-027](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-027-conversational-memory.md) | Teste garante que `AIEngine` não corta `memory_entries`; impor teto total no `AIEngine` quebraria esse contrato sem resolver `S5-01`. |
| **D13** | [ADR-009:44-50](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-009-ai-last-resort.md#L44-L50) e `D3`/`D12` | ADR-009 prioriza buscas locais antes de IA; além disso, D13 promete preservar distinção que `D3+D12` não expõem estruturalmente fora do `AIEngine`. |

> **Nota sobre compatibilidade positiva:** `D1`, `D7`, `D8` (após ajustes) e o código `knowledge.retrieval_failed` de `D9` estão em boa harmonia com `ADR-002`, `ADR-005`, `ADR-007`, `ADR-012`, `ADR-019`, `ADR-022`, `ADR-023`, `ADR-024`, `ADR-025`, `ADR-026` e `ADR-027`.

---

## 7. Omissões Relevantes

Avaliação do que não está coberto nas 14 propostas — distinguindo **necessário no MVP** vs. **adiável**:

| Omissão | Necessário no MVP? | Justificativa |
|---|---|---|
| **Configuração no `composition_root.py`** (variáveis obrigatórias, sem default silencioso, espelhando `compose_sqlite_memory`) | **Sim** | Sem isso, risco de defaults implícitos ou configuração espalhada fora do Composition Root. |
| **Ciclo de vida do índice** (quando é carregado/construído, leitura imutável durante atendimento vs. recarga) | **Sim (mínimo)** | No MVP, definir que o índice é construído na inicialização/composição e é somente leitura durante `Orchestrator.process`. |
| **Identidade e deduplicação de `document_id` e `chunk_id`** | **Sim (mínimo)** | Evita resultados duplicados e citações instáveis entre execuções. |
| **Documentos vazios, binários ou com encoding inválido (UTF-8 / surrogates `S5-09`)** | **Sim** | Sem validação explícita, falhas aparecem tardiamente no `OpenAIProvider` como `UnicodeEncodeError`. |
| **Consistência entre documento e trechos** (nenhum chunk órfão) | **Sim** | Essencial para a rastreabilidade exigida por D12. |
| **Comportamento com múltiplos documentos** (mesmo chunk/score, diversidade vs. ranking puro, deduplicação de fontes na exibição) | **Sim (básico)** | Garantir tie-breaker determinístico e não repetir o mesmo documento 5 vezes na seção de fontes. |
| **Concorrência / segurança assíncrona** | **Sim (nota explícita)** | Confirmar se o índice em memória/local é imutável após carga (seguro para `asyncio.gather` entre conversas, como em `test_conversation_flow.py:124`) ou se precisa proteção. |
| **Logging seguro e observabilidade mínima** (sem texto de documentos/consultas) | **Sim** | Já é padrão de segurança do projeto (`S5-14`, `S5-37`). |
| **Atualização e remoção em tempo de execução** | **Adiar** | Desnecessário enquanto o índice for estático/carregado no bootstrap; reavaliar junto com API/gestão documental. |
| **Persistência do índice em disco / migração de schema (`S5-19`)** | **Adiar** | Se o MVP usar índice em memória a partir de arquivos TXT/MD locais, não há migração de schema nesta Sprint. |
| **Política de proteção/permissão de arquivos locais (análogo a `S5-02`)** | **Documentar** | Registrar cuidado operacional caso documentos contenham dados internos/sensíveis (e não versionar dados privados no repositório). |

---

## 8. Riscos Encontrados (Priorizados)

| Prioridade | Risco | Origem | Consequência principal |
|---|---|---|---|
| **Alta** | **Rebaixamento silencioso de `SYSTEM` para `assistant`** | `openai_provider.py:93-100` | Se D6 for implementada sem atualizar o `if/else` de todos os adaptadores, instruções confiáveis chegam como fala do assistente — **bug silencioso grave**. |
| **Alta** | **Falsos negativos silenciosos de D4** | D4 (classificador heurístico no `AIEngine`) | Perguntas reais classificadas como saudação/genéricas pulam o RAG e produzem resposta sem evidência sem aviso. |
| **Alta** | **Lacuna estrutural entre D5 e D12** | D5 (`chunks` sem `source`/`title`) | Inviabiliza rastreabilidade sem segundo lookup ou refatoração imediata dos modelos recém-criados. |
| **Alta** | **Ambiguidade de `chunks == ()` em D9** | D9 (sem política explícita) | O LLM pode responder com conhecimento paramétrico mesmo sem documento relevante, quebrando a confiança no RAG. |
| **Média** | **Agravamento de `S5-01` e conflito com `test_whole_history_is_sent`** | D10 + D12 (fontes gravadas em `memory_entries`) | Estouro de janela de contexto por soma de histórico + evidências + listas de fontes gravadas em turnos anteriores. |
| **Média** | **Falsa impressão de fundamentação na seção de fontes** | D12 | Listar fontes recuperadas como se confirmassem toda a resposta quando o modelo pode ter ignorado parte delas. |
| **Média** | **Vazamento de conteúdo documental em logs ou `UnicodeEncodeError` (S5-09)** | D8 / D11 sem regra explícita | Exposição de texto confidencial em `DEBUG`/`ERROR` ou falha inesperada ao montar requisição OpenAI. |
| **Média** | **Dificuldade de evolução para `ADR-009` (busca sem IA)** | D2 / D3 / D13 | Prender a única chamada de recuperação dentro do `AIEngine` exige extração futura caso surja resposta documental determinística. |
| **Baixa** | **Exposição de `knowledge.retrieval_failed` como código fixo sem exceção formalizada** | D9 | Mistura de erro conhecido vs. bug inesperado se não houver `KnowledgeRetrievalError` específica. |

---

## 9. Recomendações Independentes

Antes de redigir ADR(s) e iniciar a implementação da Sprint 6:

1. **Corrigir D5 antes de qualquer código:** garantir que o retorno da recuperação transporte a origem legível (`source`, `title`) junto de cada trecho (ou em coleção pareada e validada) — com `tuple` imutável e validações explícitas em `__post_init__`.
2. **Remover o classificador heurístico de D4 no MVP:** executar a busca textual local sempre que `IKnowledgeRetriever` estiver composto no `AIEngine`. Reavaliar roteamento seletivo apenas no `DecisionEngine` quando surgir custo real (embeddings/API externa).
3. **Fechar a política para `chunks == ()` (D9):** definir explicitamente se ausência de evidências gera resposta determinística sem chamar o LLM (mais seguro e fiel à `ADR-009`) ou chamada ao LLM com instrução restritiva padronizada.
4. **Endurecer D6 no contrato e no Adapter:** ao adicionar `AIProviderMessageRole.SYSTEM`, atualizar `11-ai-provider-contracts.md` (`ADR-021`), substituir o `if/else` de `openai_provider.py` por mapeamento explícito, exigir ao menos uma mensagem não-`SYSTEM` e proibir que documentos externos entrem em mensagens `SYSTEM`.
5. **Enxugar o escopo de D10:** deixar `max_content_length` e `limit` exclusivamente na recuperação (mantendo `test_whole_history_is_sent` intacto) e registrar `S5-01` como problema separado de orçamento global do prompt.
6. **Modularizar internamente em D3:** extrair a montagem de `AIProviderRequest` (separação `SYSTEM` / histórico / evidências delimitadas / pergunta) e a formatação deduplicada de fontes para helpers/componentes internos coesos, evitando transformar `AIEngine.execute` em método monolítico.
7. **Explicitar os itens mínimos omitidos (seção 7):** validação UTF-8/não vazio, deduplicação por `document_id`, `chunk_id` determinístico, tie-breaker estável, índice imutável pós-carga, configuração obrigatória no `composition_root.py` e logging seguro.
8. **Assumir honestamente a limitação de D12 e D13:** rotular a seção como *"Fontes consultadas"* (nunca *"confirmadas"*), omiti-la quando não houver trechos recuperados, e registrar que a distinção estrutural entre resposta com/sem evidência só existirá fora do `AIEngine` quando `Result.data` for decidido.

---

## 10. Matriz Final de Avaliação

| ID | Decisão | Classificação | Justificativa objetiva |
|---|---|---|---|
| **D1** | Fronteira da capacidade Knowledge | **Aprovável** | Alinhada a `ADR-002`, `005`, `007`, `012`, `019` e `027`. Mantém conhecimento externo separado de memória conversacional. |
| **D2** | `AIEngine` consome `IKnowledgeRetriever` | **Aprovável com ajustes** | Pragmática e de menor impacto para o MVP, mas amplia responsabilidades de `09-ai-engine.md` e tensiona `ADR-009` no longo prazo; exige ADR explícita e porta exclusivamente de leitura. |
| **D3** | Coordenação recuperação ↔ geração no `AIEngine` | **Aprovável com ajustes** | Simples para o MVP e preserva `Orchestrator`/`Pipeline`, mas precisa remover o passo 2 (ver D4) e extrair montagem de prompt/fontes para evitar inflar `AIEngine.execute`. |
| **D4** | Critério determinístico de recuperação no `AIEngine` | **Reformular** | Cria classificador de intenção improvisado dentro do `AIEngine` (conflito com `ADR-018`/`09-ai-engine.md`), com alto risco de falsos negativos silenciosos e ganho mínimo sobre busca textual local. |
| **D5** | Modelos de domínio propostos | **Reformular** | Lacuna concreta: `KnowledgeRetrievalResult` retorna apenas `chunks`, que não possuem `source` nem `title`, inviabilizando D12. Também faltam validações, imutabilidade via `tuple` e semântica de `max_content_length`. |
| **D6** | Adicionar papel `SYSTEM` em `AIProviderRequest` | **Aprovável com ajustes** | Correto para separar instruções confiáveis, mas exige atualizar `11-ai-provider-contracts.md` (`ADR-021`), corrigir o `if/else` de `openai_provider.py:93-100` (que rebaixaria `SYSTEM` a `assistant`), validar ordenação/presença de mensagem não-`SYSTEM` e não colocar evidências em `SYSTEM`. |
| **D7** | Busca textual determinística no MVP | **Aprovável** | Zero novas dependências, determinística, offline, testável e coerente com `ADR-009`, desde que a porta permaneça agnóstica à estratégia. |
| **D8** | Ingestão documental separada (TXT/MD) | **Aprovável com ajustes** | Separação e recorte de formatos são adequados, mas faltam regras mínimas de deduplicação, arquivos vazios/UTF-8, `chunk_id` determinístico e fronteira explícita fora de `core/`. |
| **D9** | Ausência de resultados e `knowledge.retrieval_failed` | **Aprovável com ajustes** | Boa distinção e sinergia com `ConversationMemoryRecorder` (não grava falha controlada). Falta definir explicitamente a ação para `chunks == ()`, criar `KnowledgeRetrievalError` específica e preservar propagação de exceções inesperadas. |
| **D10** | Limites de recuperação e orçamento | **Aprovável com ajustes** | Limites explícitos seguem `ADR-027`. Ajustar para separar limite de recuperação de orçamento global (conflito com `test_whole_history_is_sent` / `S5-01`), definir desempate determinístico e regra de descarte/truncamento de chunk. |
| **D11** | Segurança contra conteúdo não confiável | **Aprovável com ajustes** | Princípios corretos e realistas sobre `SYSTEM`, mas precisa concretizar escaping de delimitadores, logging seguro (ausente na proposta) e validação UTF-8/surrogates (`S5-09`). |
| **D12** | Rastreabilidade textual sem mudar `Result`/`Response` | **Aprovável com ajustes** | Proporcional ao MVP e compatível com `ADR-023`/`025`, porém depende de corrigir D5, requer rótulo honesto (*"Fontes consultadas"*), omissão quando vazio e atenção ao crescimento da memória (`R17`). |
| **D13** | Manter `DecisionEngine`; RAG não é Executor | **Aprovável com ajustes** | Coerente com o estágio atual do `DecisionEngine`, mas precisa assumir que `D3+D12` não expõem distinção estrutural fora do `AIEngine` e registrar a tensão futura com a prioridade 4 → 7 da `ADR-009`. |
| **D14** | Estratégia de testes | **Aprovável com ajustes** | Boa base offline, mas deve incluir isolamento AST, `SYSTEM` no `OpenAIProvider`, logging `DEBUG` sem conteúdo, não-gravação em `knowledge.retrieval_failed`, regressão de `test_whole_history_is_sent`, escaping, surrogates (`S5-09`), ingestão e Python 3.10. |
