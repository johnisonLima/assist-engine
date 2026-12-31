# Segunda Revisão Arquitetural Independente — Sprint 6 (RAG)

**Data da revisão:** 2026-12-30  
**Natureza:** Parecer técnico independente e crítico sobre as propostas revisadas **D1–D20** para o MVP de RAG do Assist Engine.  
**Caráter:** Não normativo. Nenhum código, teste, contrato, ADR ou documentação oficial foi alterado.  
**Versão mínima de Python considerada:** Python 3.10 ([pyproject.toml:9](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml#L9)).

**Convenção epistêmica:**  
- **[Fato]** — verificado diretamente no código, nos testes, em ADRs ou na documentação oficial.  
- **[Interpretação]** — leitura arquitetural sustentada pelos fatos e decisões aprovadas.  
- **[Hipótese]** — efeito ou comportamento provável que depende de validação prática ou decisão de produto.  
- **[Em aberto]** — questão ainda sem decisão suficiente, que exige definição humana antes da implementação.

---

## 1. Escopo e Metodologia

Esta segunda revisão confronta as **20 propostas revisadas (D1–D20)** diretamente com o estado atual do repositório (`system/` e `docs/`), verificando:

1. Se as correções propostas sobre a revisão anterior realmente fecharam as lacunas apontadas (especialmente D4, D5, D6, D10 e D12).
2. Se novos conflitos ou abstrações desnecessárias surgiram com D15–D20.
3. **Análise especial de D9:** confiabilidade real da política de ausência de evidências quando o LLM decide entre pergunta geral e pergunta documental.
4. Compatibilidade com os ADRs **002, 004, 007, 008, 009, 011, 012, 018, 019, 021, 022, 023, 024, 025, 026 e 027**.
5. Compatibilidade com Python 3.10 e impacto em todos os *call sites* e testes existentes.

---

## 2. Arquivos Examinados

### Código e configuração (`system/`)
- [pyproject.toml](file:///home/john/projectServ/www/projetos/assist-engine/system/pyproject.toml#L1-L22)
- [composition_root.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L1-L194)
- [context.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/context.py#L1-L25), [request.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/request.py#L1-L19), [message.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/message.py#L1-L19), [result.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L1-L40), [response.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L1-L12), [memory_entry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L1-L32)
- [orchestrator.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L1-L53), [decision_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L1-L65), [executor.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/executor.py#L1-L13)
- [pipeline.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline.py#L1-L51), [pipeline_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline_step.py#L1-L11), [response_builder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L1-L7)
- [ai_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L1-L153), [ai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L1-L69), [ai/exceptions.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/exceptions.py#L1-L26)
- [openai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L1-L139)
- [memory_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_provider.py#L1-L43), [memory_retrieval_step.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L1-L41), [conversation_memory_recorder.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L1-L38), [memory/logging.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/logging.py#L1-L19)
- [tools/registry.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L1-L28), [tools/contracts.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L1-L165)

### Testes e *call sites* verificados
- [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py#L1-L58)
- [test_ai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_provider.py#L1-L83)
- [test_ai_engine.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L1-L276)
- [test_openai_provider.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/infrastructure/ai/test_openai_provider.py#L1-L222)
- [test_ai_flow.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_ai_flow.py#L1-L130)
- [test_conversation_flow.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L1-L216)
- Busca global por `AIEngine(`, `AIProviderMessageRole` e `compose_ai_engine` em `system/`.

### Documentação e ADRs
- `ADR-002`, `004`, `005`, `007`, `008`, `009`, `011`, `012`, `018`, `019`, `021`, `022`, `023`, `024`, `025`, `026`, `027`.
- `docs/architecture/02-architecture-v1.md`, `09-core-execution-contracts.md`, `11-ai-provider-contracts.md`, `04-components/09-ai-engine.md`, `04-components/05-orchestrator.md`, `04-components/06-decision-engine.md`, `12-dependencies/05-dependency-matrix.md`, `12-dependencies/09-forbidden-dependencies.md`.
- `docs/project-status.md`, `docs/sprints/sprint-05-memory-provider.md`.

---

## 3. Constatações sobre a Arquitetura Atual

Fatos relevantes verificados diretamente no código nesta segunda auditoria:

1. **[Fato] Impacto direto nos *call sites* de `AIEngine(...)`:**  
   Existem exatamente quatro pontos de instanciação em `system/`:
   - [composition_root.py:69](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L69): `AIEngine(provider=OpenAIProvider(config))`
   - [test_ai_engine.py:59](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L59): `AIEngine(provider)`
   - [test_ai_engine.py:69](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L69): `AIEngine(StubProvider(completed("Oi")))`
   - [test_conversation_flow.py:71](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L71): `AIEngine(self.provider)`  
   Se `knowledge_retriever` seguir o padrão explícito de `Orchestrator.__init__` (`memory_recorder: IMemoryRecorder | None` **sem default**, [orchestrator.py:20-26](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L20-L26)), esses 4 locais precisarão passar `knowledge_retriever=None` explicitamente.

2. **[Fato] Testes existentes que assumem ausência de mensagem `SYSTEM`:**  
   - [test_ai_flow.py:52](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_ai_flow.py#L52): `FakeProvider.generate` faz `text = request.messages[0].content`. Se `AIEngine` passar a incluir `SYSTEM` mesmo *sem* `knowledge_retriever`, **esse teste quebra imediatamente**.
   - [test_conversation_flow.py:92-145](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L92-L145): todas as asserções esperam listas exatas `[(USER, "p1")]`, sem mensagem `SYSTEM`.
   - [test_ai_engine.py:100-165](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L100-L165): verifica projeção exata de `(*memory_entries, current)`.

3. **[Fato] Defeito confirmado em [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100):**  
   Qualquer `AIProviderMessageRole` diferente de `USER` cai no `return ChatCompletionAssistantMessageParam(role="assistant", ...)`. D6 identifica corretamente esse bug real.

4. **[Fato] Compatibilidade Python 3.10:**  
   O repositório já usa `Enum` (nunca `StrEnum`, que é Python 3.11+), `dataclass(frozen=True)`, `kw_only=True`, `X | None` e `tuple[T, ...]`. Tudo isso é compatível com Python 3.10.

5. **[Fato] `ControlledFailureResult` não é gravado na memória** ([conversation_memory_recorder.py:16](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L16)), mas **`SuccessResult.content` é gravado integralmente** (incluindo eventual seção de fontes).

6. **[Fato] `AIEngine` continua proibido de cortar `Context.memory_entries`** ([test_ai_engine.py:130-137](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L130-L137)) e de importar `core.memory` ([test_ai_engine.py:170-180](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/ai/test_ai_engine.py#L170-L180)).

---

## 4. Análise Individual das Propostas D1–D20

### D1 — Fronteira da capacidade Knowledge
- **Classificação:** **Aprovável**
- **Avaliação:** Separar `core/knowledge/` e `infrastructure/knowledge/` mantém coerência total com `core/ai/` ↔ `infrastructure/ai/` e `core/memory/` ↔ `infrastructure/memory/`, respeita `ADR-002`, `ADR-005`, `ADR-007`, `ADR-012`, `ADR-019` e `ADR-027` e mantém o pacote enxuto para o MVP.
- **Observação:** Incluir proteção AST em `test_core_isolation.py` garantindo que `core.knowledge` não importe `infrastructure`/`memory` e que `core.memory` não importe `core.knowledge`.

### D2 — Responsabilidade pela recuperação (`AIEngine` → `IKnowledgeRetriever`)
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Pragmática para o MVP e respeita isolamento de infraestrutura.
- **Ajustes necessários:**
  1. Formalizar na ADR o ajuste sobre `09-ai-engine.md` e `02-architecture-v1.md:223` (o `AIEngine` deixa de conhecer apenas `IAIProvider`).
  2. Esclarecer a convenção do construtor: `knowledge_retriever: IKnowledgeRetriever | None` **sem default silencioso** (consistente com `Orchestrator.__init__`, atualizando os 4 *call sites* listados na seção 3) *ou* justificar explicitamente o default `= None`.
  3. Definir se `compose_ai_engine` recebe `knowledge: KnowledgeRetrievalConfig | None` (ou equivalente) ou permanece separado.

### D3 — Coordenação entre recuperação e geração no `AIEngine`
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Remover o classificador improvisado e isolar montagem de prompt/fontes em auxiliares internos coesos resolve bem os problemas apontados na primeira revisão.
- **Ajustes necessários:**
  1. Especificar explicitamente que **quando `knowledge_retriever is None`, o `AIEngine` preserva 100% do comportamento atual** (sem mensagem `SYSTEM` e sem seção de fontes), garantindo zero regressão em `test_ai_flow.py`, `test_conversation_flow.py` e `test_ai_engine.py`.
  2. Deixar claro que exceções inesperadas do retriever e do provider propagam-se sem captura genérica (`ADR-025`).

### D4 — Política de recuperação (sempre consultar quando habilitado)
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Excelente correção em relação à proposta anterior — remove o classificador improvisado dentro do `AIEngine` (elimina conflito com `ADR-018`) e evita falsos negativos por heurística de saudação.
- **Efeitos colaterais não considerados na proposta:**
  1. **Perguntas de acompanhamento (*follow-ups*) com memória conversacional:** como a consulta usa apenas `Request.message.content`, mensagens como *"Pode explicar melhor?"* ou *"E qual o prazo nesse caso?"* quase certamente retornarão `evidences=()` na busca textual, mesmo quando o assunto principal está em `Context.memory_entries`! Essa limitação deve ser documentada explicitamente (não tentar reescrever query com LLM no MVP).
  2. **Toda saudação/conversa geral cai no fluxo de D9 (`evidences == ()`)**: isso eleva drasticamente a importância crítica da decisão **D9** (ver seção 5).
  3. **Mensagens não textuais (`not isinstance(message.content, str)`):** a checagem `_UNSUPPORTED_CONTENT` ([ai_engine.py:101](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L101)) deve ocorrer **antes** de consultar o `IKnowledgeRetriever`! (Ordem ausente na lista de passos de D3.)

### D5 — Modelos de domínio (`KnowledgeEvidence`, `KnowledgeRetrievalResult`, `KnowledgeDocument`)
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** **[Fato]** Embutir `title` e `source` em `KnowledgeEvidence` **resolve integralmente** a lacuna estrutural da primeira revisão entre D5 e D12. Manter `score` fora do contrato inicial continua correto.
- **Resposta direta sobre `KnowledgeDocument`:** **Não é necessário como modelo independente no Core no MVP.** Enquanto não houver porta `IKnowledgeIndexer` no Core (D8) nem consumidor que manipule documentos inteiros dentro do Core, criar `KnowledgeDocument` em `core/knowledge/` gera uma abstração sem uso real. Ele pode existir apenas em `infrastructure/knowledge/` (ingestão) até que haja necessidade concreta no Core.
- **Ajustes necessários:**
  1. Usar `Enum` (não `StrEnum`) caso algum enum surja (Python 3.10).
  2. Em `KnowledgeEvidence.__post_init__`: validar `isinstance(..., str)` e `.strip()` para `chunk_id`, `document_id`, `title`, `source` e `content`, e `not isinstance(position, bool) and isinstance(position, int) and position >= 0` (seguindo [memory_entry.py:28-31](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L28-L31)).
  3. Em `KnowledgeRetrievalResult.__post_init__`: converter `evidences` para `tuple` (como `Context.memory_entries` e `AIProviderRequest.messages`) e validar que cada item é `KnowledgeEvidence`.
  4. **Incluir o modelo `KnowledgeRetrievalRequest`** (citado na revisão anterior, mas omitido no texto de D5!) ou explicitar a assinatura direta `retrieve(request: KnowledgeRetrievalRequest) -> KnowledgeRetrievalResult` vs. parâmetros nomeados (`query`, `limit`, `max_content_length`), validando `limit >= 1`, `max_content_length >= 1` e rejeitando `bool`.
  5. Garantir coerência opcional/documentada: dois `KnowledgeEvidence` com mesmo `document_id` dentro de um mesmo `KnowledgeRetrievalResult` não deveriam divergir em `title`/`source` (caso contrário, D12 ao deduplicar por `document_id` teria saída ambígua).

### D6 — Papel `SYSTEM` no `AIProvider`
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** As regras propostas ("no máximo 1 `SYSTEM`", "na primeira posição", "ao menos 1 não-`SYSTEM`", "evidências nunca em `SYSTEM`", "mapeamento explícito em todos os adapters") são **excelentes para compatibilidade multiproveedor**:
  - OpenAI Chat Completions: `{"role": "system", ...}` na posição 0.
  - Anthropic Messages API: extração fácil de `messages[0]` para o parâmetro `system=`.
  - Gemini API: extração fácil de `messages[0]` para `system_instruction=`.
  - Ollama: `{"role": "system", ...}`.
- **Ajustes / verificações necessárias:**
  1. Corrigir o `if/else` em [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100) para mapeamento explícito com falha clara para papel desconhecido (ex.: `ValueError` ou `TypeError`), nunca fallback silencioso para `assistant`.
  2. Garantir em `AIProviderRequest.__post_init__` que `SYSTEM` não seja aceito em `messages[1:]` e que exista ao menos uma mensagem com `role is not AIProviderMessageRole.SYSTEM`.
  3. **Definir claramente a estrutura da mensagem `USER` quando há evidências:** não basta não colocar evidências em `SYSTEM` — é preciso definir se as evidências vão em uma mensagem `USER` separada ou prefixadas à pergunta atual (ex.: bloco delimitado + pergunta original do usuário), e como isso interage com `context.memory_entries` (histórico antes das evidências da consulta atual, para não confundir evidências com turnos antigos).
  4. Manter `MessageRole` e `MemoryEntry` inalterados (`ADR-027`).
  5. Atualizar [11-ai-provider-contracts.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/11-ai-provider-contracts.md) (`ADR-021`) quando aprovada.

### D7 — Estratégia de recuperação (busca textual determinística)
- **Classificação:** **Aprovável**
- **Avaliação:** Adequada, barata, determinística, offline, zero novas dependências, compatível com `ADR-009` e Python 3.10. Limitações de recall lexical em português estão corretamente reconhecidas.

### D8 — Ingestão documental (TXT/MD, fora do Core, sem `IKnowledgeIndexer`)
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Excelente contenção de escopo (evitar `IKnowledgeIndexer` prematura).
- **Ajustes necessários:**
  1. Resolver a ambiguidade *"rejeitar ou registrar explicitamente arquivos vazios"* — escolher **uma** regra determinística (ex.: rejeitar arquivo vazio com erro na inicialização ou ignorar explicitamente com log de aviso — e não deixar em aberto).
  2. Definir comportamento para **falha parcial** (1 arquivo inválido em uma pasta com 10 arquivos: falha toda a inicialização ou ignora o arquivo inválido?). Fail-fast na inicialização é mais seguro e coerente com `compose_tools` ([composition_root.py:113-135](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L113-L135)).
  3. Definir **segurança de caminhos** (ex.: recusar *symlinks* fora do diretório configurado e validar extensões permitidas `.txt`/`.md`, ignorando/recusando subdiretórios ou arquivos binários).
  4. Especificar regra para chunking quando um parágrafo único ultrapassa o tamanho máximo do chunk.

### D9 — Ausência de resultados e falhas (`knowledge.retrieval_failed`)
- **Classificação:** **Reformular**
- **Justificativa resumida:** A parte de falha operacional (`KnowledgeRetrievalError` → `ControlledFailureResult(code="knowledge.retrieval_failed")`, exceções inesperadas propagam) está **excelente**. Porém, a política proposta para **ausência de evidências (`evidences == ()`)** transfere ao LLM uma decisão de fronteira que ele não tem informação para tomar com confiabilidade. **Análise detalhada na seção 5.**

### D10 — Limites de recuperação
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Separar limites de recuperação do orçamento global (`S5-01` / `test_whole_history_is_sent`) resolveu completamente o conflito encontrado na revisão anterior.
- **Pontos que ainda precisam ser fechados (estão em aberto no texto de D10):**
  1. **Onde ficam:** `limit` e `max_content_length` devem ser obrigatórios na composição (`composition_root.py`, sem default ilimitado) e passados na requisição ao `IKnowledgeRetriever`.
  2. **Chunk individual maior que `max_content_length`:** regra recomendada — no Retriever, **descartar o chunk excedente** (evitando truncamento semântico no meio de frase/negação); na ingestão (D8), impor `chunk_size <= max_content_length` (ou alertar/recusar na composição) para que nenhum documento legítimo fique permanentemente invisível.
  3. **Empates na ordenação:** definir tie-breaker determinístico (ex.: `(document_id, position, chunk_id)` após eventual relevância interna do adaptador).
  4. **Esclarecer métrica:** `max_content_length` mede a soma de `len(evidence.content)` (ou inclui `title`/`source`/delimitadores?). Documentar para evitar surpresa com overhead de formatação.

### D11 — Segurança
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Sólida e realista quanto aos limites de `SYSTEM` e à ausência atual de *tool calling*.
- **Ajustes concretos para torná-la verificável em testes:**
  1. **Proteger também `title` e `source`**, não apenas `content` — nomes de arquivos/títulos são strings externas potencialmente manipuláveis que chegam ao prompt!
  2. **Especificar o mecanismo de proteção de delimitadores** (ex.: escape de `<`/`>` ou delimitador com nonce/tag escapada) — caso contrário vira diretriz vaga.
  3. **Validar surrogates/UTF-8 tanto em documentos quanto na `query`** (evitando `UnicodeEncodeError` tardio no `OpenAIProvider`, pendência `S5-09`).

### D12 — Rastreabilidade
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Deduplicar por `document_id`, gerar deterministicamente no código, omitir quando vazio e rotular como *"Fontes consultadas (trechos recuperados):"* resolvem os principais problemas da revisão anterior.
- **Observações:**
  1. **Compactação vs. crescimento do histórico (`S5-01`):** deduplicar por `document_id` reduz muito o volume, mas se um `title` ou `source` for longo, ainda inflará `result.content` gravado por `ConversationMemoryRecorder`. Aplicar teto simples de comprimento ou usar apenas `title` curto (ou `title (source)` limitado).
  2. **Risco remanescente:** mesmo com o rótulo *"Fontes consultadas (trechos recuperados):"*, se o retriever retornar um trecho fraco e o modelo ignorá-lo, o usuário ainda pode perceber relação causal maior do que a real — limitação aceitável e honesta para o MVP, desde que documentada.
  3. **Semântica quando o modelo falha** (`ai_empty_response`, `ai_output_limit_reached`, etc.): a seção de fontes **nunca** deve ser anexada a um `ControlledFailureResult`.

### D13 — Decision Engine e ADR-009
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Corrigiu o ponto de transparência da revisão anterior ao assumir explicitamente que não haverá distinção estrutural em `Result`/`Response` no MVP e que a prioridade da `ADR-009` permanece preservada conceitualmente para evolução futura.
- **Ajuste:** consolidar D13 com D2/D3 na ADR para não multiplicar decisões sobrepostas.

### D14 — Testes
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Cobertura muito boa e offline.
- **Acréscimos objetivos necessários:**
  1. Teste de **não regressão quando `knowledge_retriever=None`** (garantir zero `SYSTEM` e zero fontes).
  2. Teste de **delimitadores/injection dentro de `title` e `source`**, não só em `content`.
  3. Teste de **interação RAG + memória**: (a) `knowledge.retrieval_failed` não grava turno; (b) chunks brutos não entram em `memory_entries`; (c) `test_whole_history_is_sent` permanece verde.
  4. Teste de **base documental vazia (0 documentos)** e **consulta sem correspondência lexical**.
  5. Teste de **falha de logging e nível `DEBUG`** garantindo ausência de conteúdo documental, consulta e caminhos completos.
  6. Teste de **compatibilidade com Python 3.10** (registrado como verificação manual ou futura CI, pendência `S5-12`).
  7. Teste de **chunk individual maior que `max_content_length`** e **tie-breaker determinístico**.

### D15 — Ciclo de vida do índice
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Índice construído na inicialização e somente leitura durante o atendimento é a decisão mais simples e segura para o MVP.
- **Ajustes necessários:**
  1. Definir explicitamente **política de falha na inicialização**: *fail-fast* levantando erro explícito na composição (recomendado e alinhado a `compose_tools` em [composition_root.py:113-135](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L113-L135)) — em vez de iniciar silenciosamente com índice vazio ou parcial.
  2. Confirmar que **construção síncrona na inicialização** é aceitável para o MVP (evitando complexidade de *async factory* antes de existir I/O de rede/banco vetorial na carga).

### D16 — Identidade documental
- **Classificação:** **Reformular**
- **Problema técnico concreto:** A proposta pede *"identidade estável diante de alterações no conteúdo do documento"* — mas **há um trade-off inerente** entre estabilidade de posição e estabilidade de conteúdo:
  - `chunk_id` baseado em **`(document_id, position)`** muda o *conteúdo* apontado pelo mesmo ID se um parágrafo for inserido no início do arquivo.
  - `chunk_id` baseado em **hash de conteúdo** muda o *ID* do chunk ao corrigir uma única vírgula.
- **Reformulação recomendada para o MVP:** como atualização/remoção em runtime está **fora do MVP (D15)**, definir apenas estabilidade **dentro do snapshot/índice atual e entre reinicializações sem alteração do arquivo**:
  - `document_id`: identificador estável derivado da origem canônica (ex.: caminho relativo normalizado ao diretório raiz, em POSIX `/` e sem `..`).
  - `chunk_id`: determinístico por `(document_id, position)` (ex.: `f"{document_id}#{position}"`).
  - Deduplicação por `document_id` (recusar duplicata explicitamente na ingestão).
  - Adiar identidade versionada / hash de conteúdo até que atualização/remoção entrem no escopo.

### D17 — Concorrência
- **Classificação:** **Aprovável**
- **Avaliação:** Estruturas imutáveis (`tuple`, strings, mapeamentos somente leitura) após a inicialização são **naturalmente seguras** para múltiplas corrotinas simultâneas (`asyncio.gather` entre conversas, como em [test_conversation_flow.py:124-137](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/integration/test_conversation_flow.py#L124-L137)) e não exigem locks no caminho de leitura. O fluxo do `Orchestrator` permanece sequencial (`ADR-024`).
- **Ressalva para evolução futura:** quando um adaptador usar disco/SQLite/rede por consulta (ex.: banco vetorial), precisará revisitar bloqueio, pool de conexões e cancelamento (lições `S5-05`, `S5-06`, `S5-13`).

### D18 — Configuração
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Centralizar em `composition_root.py` sem defaults ilimitados segue rigorosamente o padrão de `compose_sqlite_memory` ([composition_root.py:72-86](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L72-L86)).
- **Ajustes necessários:**
  1. Definir os parâmetros/variáveis mínimas obrigatórias (ex.: diretório de documentos, `limit`, `max_content_length` e tamanho/overlap de chunk na ingestão) — sem defaults ilimitados.
  2. Definir se o recurso é **opcional** em `compose_application(..., knowledge=None)` (padrão `memory=None`) e resolver a assinatura de `compose_ai_engine` (que hoje recebe apenas `config: OpenAIProviderConfig`, [composition_root.py:67](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L67)).
  3. Validar que `chunk_size <= max_content_length` (quando aplicável) durante a composição.

### D19 — Validação documental
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Divisão correta entre domínio e infraestrutura:
  - **Core (`core/knowledge/`):** invariantes de contrato (`KnowledgeEvidence`, `KnowledgeRetrievalRequest`, `KnowledgeRetrievalResult`) — tipos explícitos, rejeitar `bool` como `int`, textos não vazios, `position >= 0`, `limit >= 1`, `max_content_length >= 1`, `tuple` imutável, surrogates/UTF-8 se desejar proteção uniforme no Core (ou validar na fronteira de infraestrutura, conforme `infrastructure/memory/validation.py`).
  - **Infraestrutura (`infrastructure/knowledge/`):** leitura de arquivo, extensão `.txt`/`.md`, UTF-8, arquivo vazio, segurança de caminho, chunking, `document_id` duplicado, consistência documento↔chunks.
- **Ajuste:** deixar explícito onde fica a validação de surrogates (`\ud800` — `S5-09`) para que documentos inválidos não passem pela ingestão nem consultas inválidas quebrem no `OpenAIProvider`.

### D20 — Logging e observabilidade
- **Classificação:** **Aprovável com ajustes**
- **Avaliação:** Coerente com [memory/logging.py:10-19](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/logging.py#L10-L19) e [ai_engine.py:139-153](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L139-L153).
- **Ajuste importante:** proibir explicitamente `logger.exception(...)` ou registro de `str(exc)` nas falhas de recuperação/ingestão caso a exceção interna possa conter caminhos absolutos ou trechos do arquivo/consulta — registrar apenas **tipos de exceção** (`type(exc).__name__`, `type(exc.__cause__).__name__`), **código** (`knowledge.retrieval_failed`), **contagem de evidências** e **identificador de interação**, mantendo o conteúdo fora dos logs inclusive em `DEBUG`.

---

## 5. Análise Especial Aprofundada de D9

### 5.1 O problema oculto na proposta revisada

A proposta D9 estabelece que, quando `evidences == ()`:
1. O `AIEngine` ainda chama o `IAIProvider`.
2. O prompt informa que nenhuma evidência relevante foi encontrada.
3. O modelo deve **responder conversas gerais**, mas **não responder como verificadas** perguntas que dependam de conhecimento documental.

**[Interpretação] D9 reintroduz silenciosamente o mesmo problema que D4 eliminou — apenas transferiu a classificação do código Python para o LLM:**

- **Com D4 ("sempre consultar") + D7 (busca textual), `evidences == ()` será frequente em produção**, tanto para saudações (*"Oi!"*) quanto para perguntas documentais com sinônimo/paráfrase (*"quero devolver minha compra"* quando o documento diz *"política de reembolso"*).
- **O LLM não tem visibilidade do escopo do corpus:** quando `evidences == ()`, ele recebe **zero** documentos e **zero** índice temático. Pedir que ele decida se *"Qual o horário de atendimento?"*, *"Preciso de nota fiscal para troca?"* ou *"Como funciona a garantia?"* é "pergunta geral" ou "pergunta que deveria estar nos documentos" é pedir uma decisão sem a informação necessária.
- **Não há garantia determinística nem testabilidade real:** um teste unitário com `StubProvider` consegue verificar apenas que uma frase aparece no prompt `SYSTEM` — **não** consegue provar que o LLM real obedece à distinção.
- **Inconsistência com `ADR-025:44`:** mesmo se o modelo obedecer e recusar, o `AIEngine` devolve `SuccessResult` (não há `NegativeResult` nem sinal estrutural para o chamador).

### 5.2 Comparação das alternativas para `evidences == ()`

| Alternativa | Como funciona | Confiabilidade factual | Experiência em saudações / geral (com D4+D7) | Testabilidade offline | Custo de tokens |
|---|---|---|---|---|---|
| **A. Instrução restritiva única (D9 proposta)** | Envia ao LLM com `SYSTEM` dizendo que não há evidências e pedindo para não afirmar como verificado. | **Baixa/média** (depende integralmente da obediência e da adivinhação do LLM). | **Boa** (continua conversando). | **Baixa** (testa só o texto do prompt, não a resposta). | Cobra chamada LLM. |
| **B. Resposta determinística (sem chamar LLM)** | Se `evidences == ()`, retorna diretamente `SuccessResult` (ou `NegativeResult`) padrão: *"Não encontrei informações na base documental..."*. | **Alta** (zero alucinação paramétrica quando não há evidência). | **Ruim** (quebra *"Oi!"* e perguntas gerais enquanto não houver roteamento no `DecisionEngine`). | **Muito alta** (100% determinístico). | **Zero.** |
| **C. Aviso determinístico + chamada LLM** | Chama o LLM com instrução restritiva **e o código** prefixa/anexa aviso fixo: *"Aviso: nenhuma evidência documental foi encontrada; resposta geral não verificada na base."* | **Média** (o LLM ainda pode falar sobre a empresa, mas o **aviso de não-verificação** é 100% garantido pelo código!). | **Aceitável** (conversacional, embora o aviso possa soar verboso em *"Oi!"*). | **Alta** para o aviso (garantido no `Result.content`); baixa para o corpo do LLM. | Cobra chamada LLM. |
| **D. Política explícita configurável na composição (sem `Policy` ABC prematura)** | Um enum simples de modo de operação na composição (ex.: `STRICT_GROUNDED` = alternativa B; `ALLOW_GENERAL_WITH_NOTICE` = alternativa C ou A). | Configurável conforme o caso de uso real (suporte regulatório vs. assistente geral). | Escolhível pelo produto. | **Alta** no modo `STRICT_GROUNDED` e no aviso de `C`. | Conforme modo. |

### 5.3 Recomendação independente para D9

1. **Separar claramente falha operacional de ausência de evidência** (isso já está ótimo na proposta: `KnowledgeRetrievalError` → `ControlledFailureResult(code="knowledge.retrieval_failed")`; exceções inesperadas propagam).
2. **Rejeitar a ilusão de confiabilidade da alternativa A pura:** se o MVP mantiver **D4 (sempre consultar) + D7 (busca textual)** e quiser continuar respondendo saudações, usar **Alternativa C** (instrução restritiva **+** aviso determinístico gerado pelo código quando `evidences == ()`) — *ou* **Alternativa B** (se o MVP for exclusivamente Q&A documental, evitando gastar LLM e garantindo zero alucinação).
3. **Se houver chance real de ambos os perfis**, um `Enum` de 2 valores na composição (sem criar hierarquia de `Policy`) resolve sem superengenharia. Em todos os casos, **documentar claramente no teste e no README o comportamento exato esperado para `evidences == ()`**.

---

## 6. Confronto com os ADRs Existentes

| ADR | Situação | Observação |
|---|---|---|
| **ADR-002** (Hexagonal) | ✅ Compatível | Porta no Core (`core/knowledge/`), adaptador em `infrastructure/knowledge/`, montagem em `composition_root.py`. |
| **ADR-004** (AI Provider) | ✅ Compatível | `SYSTEM` mapeado no Adapter; `AIEngine` permanece único consumidor de `IAIProvider`. |
| **ADR-007** (Business Agnostic Core) | ✅ Compatível | Core não conhece regras nem domínio específico dos documentos ingeridos. |
| **ADR-008** (Pipeline) | ✅ Compatível | `Pipeline` e `PipelineStep` permanecem intactos e sem acesso a `Request`. |
| **ADR-009** (IA como último recurso) | ⚠️ Tensão documentada | Aceitável no MVP (D13); registrar que busca documental puramente determinística futura poderá residir no `DecisionEngine`. |
| **ADR-011** (Orquestração por contratos) | ✅ Compatível | `Orchestrator` não muda e não conhece RAG. |
| **ADR-012** (Context como contexto de execução) | ✅ Compatível | `Context` não é poluído com documentos nem com estado de ingestão. |
| **ADR-018** (Intenção no Decision Engine) | ✅ Compatível (após D4) | A remoção do classificador em D4 eliminou o conflito da primeira revisão! (Atenção para não reintroduzir classificação implícita em D9.) |
| **ADR-019** (Memory Retrieval Step) | ✅ Compatível | `MemoryRetrievalStep` e `IMemoryProvider` permanecem intocados e separados de Knowledge. |
| **ADR-021** (Propriedade dos contratos do AI Provider) | ⚠️ Atualização obrigatória | Exige atualizar `docs/architecture/11-ai-provider-contracts.md` para incluir `SYSTEM` e suas regras de validação. |
| **ADR-022** (Coordenação Orchestrator/Pipeline) | ✅ Compatível | Fluxo do Orchestrator inalterado. |
| **ADR-023** (Result e ResponseBuilder) | ✅ Compatível | `Result`, `Response` e `ResponseBuilder` não mudam no MVP. |
| **ADR-024** (Execução assíncrona sequencial) | ✅ Compatível | Recuperação (`await`) seguida de geração (`await`), sem paralelismo implícito. |
| **ADR-025** (Interpretação e falhas do AI Engine) | ⚠️ Evolução | Mantém mapeamento e propagação de inesperadas; passa a mapear também `KnowledgeRetrievalError` → `ControlledFailureResult(code="knowledge.retrieval_failed")`. |
| **ADR-026** (Seleção de Executor) | ✅ Compatível | `ExecutorSelection` e `DecisionEngine` inalterados. |
| **ADR-027** (Memória conversacional) | ✅ Compatível (ressalva D10/D12) | `MessageRole`/`MemoryEntry` inalterados; `test_whole_history_is_sent` preservado; apenas registrar impacto de `result.content` com fontes no crescimento de `S5-01`. |

---

## 7. Omissões Adicionais Identificadas

| Omissão | Classificação | Avaliação |
|---|---|---|
| **Interação de follow-ups com memória (`"pode detalhar?"`)** | **Recomendável no MVP (documentar)** | Busca textual sobre `Request.message.content` não vê o assunto em `memory_entries`. Documentar como limitação conhecida do MVP (não resolver com query-rewriting via LLM agora). |
| **Ordem da validação `_UNSUPPORTED_CONTENT` vs. consulta ao Retriever** | **Necessária no MVP** | Rejeitar mensagem não textual *antes* de chamar `IKnowledgeRetriever` (incluir no fluxo de D3). |
| **Comportamento com base documental vazia (0 documentos)** | **Necessária no MVP** | Definir se é configuração inválida na inicialização (*fail-fast*) ou válida retornando sempre `evidences=()`. |
| **Ausência de resultados *com* documentos disponíveis, mas sem match lexical** | **Necessária no MVP** | Caso central de D9 — exige distinção clara de comportamento (e documentação da limitação lexical). |
| **Falha parcial na ingestão (1 arquivo inválido entre N)** | **Necessária no MVP** | Recomenda-se *fail-fast* na inicialização para evitar índice silenciosamente incompleto. |
| **Falha total na inicialização do índice** | **Necessária no MVP** | Propagar exceção explicitamente no bootstrap/composição (não mascarar com índice vazio). |
| **Segurança de caminhos e arquivos (symlink, path traversal, extensões)** | **Necessária no MVP** | Validar extensões permitidas (`.txt`, `.md`), recusar arquivos/symlinks que escapem do diretório raiz configurado e não seguir diretórios não previstos. |
| **Chunk individual maior que `max_content_length` / parágrafo gigante** | **Necessária no MVP** | Definir regra de quebra na ingestão (por caracteres com cuidado de não perder texto) e descarte seguro no retriever se exceder o teto. |
| **Preservação de contexto no chunking (overlap?)** | **Recomendável no MVP** | Um parágrafo/frase pode cortar informação relevante na borda; overlap simples configurável (ou `0` no mínimo) evita perder sentido sem complexidade de chunking semântico. |
| **Ordenação entre documentos diferentes** | **Recomendável no MVP** | Definir se ranking é puramente por relevância + `(document_id, position, chunk_id)` ou se há teto por documento (no MVP, ranking + tie-breaker determinístico costuma bastar). |
| **Preservação de não-regressão quando `knowledge_retriever=None`** | **Necessária no MVP** | Garantir que `test_ai_flow.py` e `test_conversation_flow.py` continuem passando sem `SYSTEM` nem fontes quando Knowledge não está habilitado. |
| **Ciclo de vida de documentos alterados / identidade diante de atualizações** | **Adiável** | Fora do escopo enquanto o índice for estático/somente leitura pós-inicialização (D15). |
| **Duplicidade de conteúdo entre documentos diferentes** | **Adiável** | Deduplicar apenas `document_id` no MVP; *near-duplicate* ou hash de conteúdo ficam para evolução. |
| **Isolamento de testes (temp dirs / `tmp_path`, sem depender de arquivos reais do repo)** | **Recomendável no MVP** | Seguir padrão de `test_conversation_flow.py` e `test_memory_flow.py` usando `tmp_path` e fixtures isoladas. |
| **Impacto de respostas com RAG + citações no histórico futuro (`S5-01` / `R17`)** | **Recomendável no MVP (documentar)** | Registrar limitação já existente de memória por quantidade de entradas. |

---

## 8. Riscos Priorizados

| Prioridade | Risco | Relação | Mitigação mínima |
|---|---|---|---|
| **Alta** | **Confiabilidade ilusória de D9 (`evidences == ()`)** | D4 + D7 + D9 | Não confiar apenas em instrução no prompt para distinguir geral vs. documental; escolher entre resposta determinística ou aviso determinístico no código (ou enum de modo). |
| **Alta** | **Rebaixamento silencioso de `SYSTEM` para `assistant`** | D6 (`openai_provider.py:93-100`) | Mapeamento explícito + teste HTTP simulado verificando `"role": "system"`. |
| **Alta** | **Quebra silenciosa de testes/fluxos sem RAG** | D2 + D3 + D6 (`test_ai_flow.py:52`, `test_conversation_flow.py`) | Quando `knowledge_retriever is None`, manter projeção exata atual (sem `SYSTEM` e sem fontes). |
| **Média** | **Trade-off mal especificado em D16 (`chunk_id` vs. edição)** | D16 + D15 | Redefinir estabilidade apenas dentro do snapshot estático do MVP (`document_id#position`), adiando hash/versionamento. |
| **Média** | **Follow-ups com memória retornando `evidences=()`** | D4 + D7 + Sprint 5 | Documentar limitação conhecida do MVP (não adicionar query-rewriting com IA agora). |
| **Média** | **Injection via `title`/`source` ou quebra de delimitador** | D11 + D12 | Sanitizar/escapar `content`, `title` e `source` antes de montar o prompt; nunca pôr evidências em `SYSTEM`. |
| **Média** | **Vazamento de caminhos ou texto via `logger.exception`/`str(exc)`** | D20 | Registrar somente tipo de exceção, causa, código e contagens seguras, testando em `DEBUG`. |
| **Média** | **Falha silenciosa com base vazia ou arquivo inválido** | D8 + D15 + D19 | *Fail-fast* explícito na composição para arquivo inválido/encoding/duplicata e regra definida para base vazia. |
| **Baixa** | **Surrogates (`S5-09`) na consulta ou em documento** | D11 + D19 | Validar UTF-8 na ingestão e tratar `query` não codificável como falha controlada/erro conhecido. |

---

## 9. Recomendações

1. **Reformular D9** antes de aprovar a ADR: definir de forma determinística e testável o que acontece quando `evidences == ()` (ex.: aviso determinístico prefixado/anexado pelo código quando mantida resposta conversacional, ou recusa determinística sem chamar LLM se o MVP for Q&A estrito).
2. **Reformular D16** para o escopo real de D15 (snapshot estático): `document_id` pela origem canônica + `chunk_id = f"{document_id}#{position}"`, adiando identidade resistente a edição de conteúdo para quando houver atualização em runtime.
3. **Simplificar D5:** remover `KnowledgeDocument` do Core no MVP (manter apenas na infraestrutura de ingestão se útil), adicionar explicitamente `KnowledgeRetrievalRequest` e manter validações de tipo/`bool`/`tuple`/não vazio em `__post_init__`.
4. **Garantir compatibilidade retroativa com `knowledge_retriever=None`** em `AIEngine` (sem `SYSTEM`, sem fontes, zero quebra em `test_ai_flow.py` e `test_conversation_flow.py`) e checar `_UNSUPPORTED_CONTENT` **antes** de chamar o retriever.
5. **Adotar *fail-fast* na inicialização (D8/D15/D19)** e validar segurança de caminhos (`.txt`/`.md`, sem *path traversal*/symlinks externos).
6. **Fechar as regras concretas de D10, D11 e D20:** descarte de chunk maior que `max_content_length`, tie-breaker `(document_id, position, chunk_id)`, escaping de `content` + `title` + `source`, validação UTF-8/surrogates e logging sem `str(exc)`/`logger.exception` com conteúdo.
7. **Manter a suíte compatível com Python 3.10** (usar `Enum`, não `StrEnum`, e manter compatibilidade de anotações).

---

## 10. Matriz Final de Avaliação (D1–D20)

| ID | Decisão | Classificação | Justificativa objetiva |
|---|---|---|---|
| **D1** | Fronteira da capacidade Knowledge | **Aprovável** | Coerente com `ADR-002`, `005`, `007`, `012`, `019` e `027`; mantém estrutura mínima em `core/knowledge/` e `infrastructure/knowledge/`. |
| **D2** | `AIEngine` consome `IKnowledgeRetriever` | **Aprovável com ajustes** | Adequada para o MVP; exige ADR atualizando `09-ai-engine.md` e definir explicitamente a assinatura nos 4 *call sites* de `AIEngine(...)`. |
| **D3** | Coordenação recuperação ↔ geração no `AIEngine` | **Aprovável com ajustes** | Boa modularização e sem classificador; falta ordenar `_UNSUPPORTED_CONTENT` antes da consulta e preservar comportamento exato quando `knowledge_retriever is None`. |
| **D4** | Sempre consultar quando habilitado | **Aprovável com ajustes** | Removeu o conflito com `ADR-018` e falsos negativos heurísticos; precisa documentar o impacto em saudações (depende de D9) e em *follow-ups* com memória. |
| **D5** | Modelos de domínio (`KnowledgeEvidence`, `KnowledgeRetrievalResult`) | **Aprovável com ajustes** | Resolveu a falha grave de D12! Ajustes: incluir `KnowledgeRetrievalRequest`, não criar `KnowledgeDocument` sem consumidor no Core, validar `bool`/tipos/`tuple` e consistência de `title`/`source` por `document_id`. |
| **D6** | Papel `SYSTEM` no `AIProvider` | **Aprovável com ajustes** | Regras de cardinalidade/posição garantem portabilidade multiproveedor. Falta corrigir `openai_provider.py:93-100`, validar `SYSTEM` só no índice 0 e não-`SYSTEM` obrigatória, definir posição das evidências na mensagem `USER` e atualizar `11-ai-provider-contracts.md`. |
| **D7** | Busca textual determinística no MVP | **Aprovável** | Alinhada à `ADR-009`, sem dependências extras, offline, determinística e com limitações de recall em português reconhecidas. |
| **D8** | Ingestão documental separada (TXT/MD) | **Aprovável com ajustes** | Correto não criar `IKnowledgeIndexer` agora; definir regra única para arquivo vazio/falha parcial e segurança de caminhos/extensões. |
| **D9** | Ausência de resultados e falhas | **Reformular** | A parte de falha (`KnowledgeRetrievalError` → `knowledge.retrieval_failed`) é sólida, mas a política para `evidences == ()` transfere ao LLM uma decisão que ele não tem contexto para tomar com confiabilidade (ver seção 5). |
| **D10** | Limites de recuperação vs. orçamento global | **Aprovável com ajustes** | Separar `S5-01` foi acerto crucial; fechar formalmente o descarte de chunk excedente, tie-breaker `(document_id, position, chunk_id)` e escopo da contagem de caracteres. |
| **D11** | Segurança contra conteúdo não confiável | **Aprovável com ajustes** | Consciente dos limites de `SYSTEM` e do estado sem *tool calling*; precisa estender sanitização/delimitadores a `title`/`source`, detalhar escape e cobrir surrogates (`S5-09`). |
| **D12** | Rastreabilidade textual sem alterar `Result`/`Response` | **Aprovável com ajustes** | Melhorou muito com deduplicação e rótulo honesto; falta teto de tamanho para fontes em `memory_entries` e regra de nunca anexar fontes a `ControlledFailureResult`. |
| **D13** | Decision Engine e ADR-009 | **Aprovável com ajustes** | Realista e honesto sobre ausência de distinção estrutural no MVP; recomenda-se consolidar com D2 na ADR. |
| **D14** | Estratégia de testes | **Aprovável com ajustes** | Abrangente e offline; adicionar não-regressão com `retriever=None`, injection em `title`/`source`, base vazia, follow-up com memória, `DEBUG` sem caminhos/conteúdo e chunk > limite. |
| **D15** | Ciclo de vida do índice (somente leitura) | **Aprovável com ajustes** | Ótima simplicidade para MVP; definir explicitamente *fail-fast* na falha de inicialização e confirmar carga síncrona na composição. |
| **D16** | Identidade documental | **Reformular** | Exigir estabilidade "diante de alterações no conteúdo" conflita com `chunk_id` posicional sem hash/versionamento; redefinir para estabilidade determinística do snapshot estático do MVP (`document_id` canônico + `chunk_id = f"{document_id}#{position}"`). |
| **D17** | Concorrência | **Aprovável** | Estruturas imutáveis pós-inicialização são naturalmente seguras para `asyncio.gather` entre conversas sem locks, preservando `ADR-024`. |
| **D18** | Configuração no `composition_root.py` | **Aprovável com ajustes** | Segue padrão da Sprint 5; falta definir assinatura opcional (`knowledge=None`) em `compose_application`/`compose_ai_engine` e validar coerência entre `chunk_size` e `max_content_length`. |
| **D19** | Validação documental | **Aprovável com ajustes** | Boa divisão domínio vs. infraestrutura; explicitar onde ocorre validação de surrogates (`S5-09`) e evitar duplicação desnecessária. |
| **D20** | Logging e observabilidade | **Aprovável com ajustes** | Coerente com Sprint 5; proibir explicitamente `str(exc)`/`logger.exception` com strings que possam conter caminhos sensíveis ou trechos de documento. |

---

## 11. Consolidações, Separações, Dependências e Ordem de Aprovação

### Consolidações recomendadas (reduzir fragmentação de ADRs)
- **D1 + D5 + D7 + D16** → *Contratos e escopo de Knowledge (fronteira, modelos, identidade no snapshot e busca textual).*
- **D2 + D3 + D4 + D13** → *Integração de Knowledge no `AIEngine` (consumo, fluxo sequencial, sempre consultar quando habilitado e relação com `ADR-009`).*
- **D8 + D15 + D17 + D19** → *Ingestão e ciclo de vida do índice somente leitura na infraestrutura.*
- **D10 + D18 + D20** → *Limites, configuração obrigatória e observabilidade segura.*
- **D11 + D12** → *Segurança de prompt e rastreabilidade textual de fontes.*

### Decisões que devem permanecer separadas
- **D6 (`AIProviderMessageRole.SYSTEM`)** → pertence à fronteira `IAIProvider` (`ADR-021` / `11-ai-provider-contracts.md`), não à capacidade Knowledge.
- **D9 (ausência de evidências e falhas)** → exige decisão própria clara de comportamento de produto e contrato de erro.
- **D14 (estratégia de testes)** → critério transversal de aceitação da Sprint 6 (não precisa ser ADR separada).

### Principais dependências entre decisões
- `D12` depende de `D5` (campos `title` e `source` em `KnowledgeEvidence`).
- `D3` e `D11` dependem de `D6` (papel `SYSTEM` e ordem das mensagens).
- `D9` depende de `D4` e `D7` (sem roteador + busca textual tornam `evidences == ()` frequente).
- `D16` depende de `D15` (índice estático permite identidade simples por snapshot).
- `D18` depende de `D10` e `D15` (parâmetros de limite e carga do índice).
- `D14` depende de todas as anteriores para consolidar asserções.

### Ordem recomendada de aprovação
1. **D6** (evolução do contrato `IAIProvider` / correção do bug do `OpenAIProvider`).
2. **D1 → D5 → D7 → D16** (fronteira, modelos incluindo `KnowledgeRetrievalRequest`, estratégia e identidade de snapshot).
3. **D8 → D15 → D17 → D19** (ingestão, *fail-fast*, imutabilidade e validações).
4. **D2 → D3 → D4 → D13** (integração no `AIEngine`, checagem prévia de texto, compatibilidade quando `None`).
5. **D9** (fechar política testável para `evidences == ()` + `KnowledgeRetrievalError`).
6. **D10 → D11 → D12 → D18 → D20** (limites, segurança de `content`/`title`/`source`, fontes, composição e logging).
7. **D14** (plano final de testes e aceitação).

### Novas decisões identificadas nesta revisão
1. **Comportamento retrocompatível quando `knowledge_retriever=None`** (manter projeção exata sem `SYSTEM` nem fontes).
2. **Política para base documental vazia (0 documentos):** *fail-fast* na inicialização ou índice vazio válido?
3. **Política para falha parcial na ingestão:** *fail-fast* (recomendado) ou ignorar arquivo inválido com log?
4. **Regra para `chunk_size` vs. `max_content_length`:** impor `chunk_size <= max_content_length` na composição?
5. **Modo de transparência em `evidences == ()`** (resposta determinística vs. aviso determinístico no código vs. enum de modo).
