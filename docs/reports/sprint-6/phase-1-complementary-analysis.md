# Sprint 6 — RAG | Fase 1 — Investigação Complementar

**Data da análise:** 2026-12-30  
**Natureza do documento:** Relatório investigativo complementar (não normativo; não constitui ADR, especificação definitiva nem alteração da documentação oficial).  
**Relatório base:** [phase-1-architectural-analysis.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/reports/sprint-6/phase-1-architectural-analysis.md)  
**Convenção epistêmica:**  
- **[Fato]** — verificado diretamente no código-fonte, em testes, em ADRs ou na documentação oficial.  
- **[Interpretação]** — leitura arquitetural apoiada em fatos observados e princípios aprovados.  
- **[Hipótese]** — avaliação técnica ou estimativa que depende de validação empírica ou definição de escopo.  
- **[Em aberto]** — questão que exige decisão arquitetural explícita antes da implementação.

---

## 1. Objetivo

Aprofundar cinco frentes críticas identificadas na análise arquitetural inicial da Sprint 6, antes de qualquer decisão definitiva ou escrita de código:

1. Separação entre responsabilidades de recuperação, decisão, coordenação e geração.
2. Comparação entre estratégias de recuperação (textual, vetorial e híbrida).
3. Fronteiras e responsabilidades da ingestão documental frente à recuperação.
4. Segurança, confiabilidade e mitigação de riscos (incluindo limites do papel `system`).
5. Rastreabilidade das fontes através de `Context`, `Result` e `Response`.

Com base nesses cinco eixos, consolidar uma proposta de escopo mínimo (MVP), comparar alternativas arquiteturais e listar as decisões necessárias para a próxima fase.

---

## 2. Responsabilidades e Coordenação

### 2.1 Decomposição conceitual

**[Interpretação]** Um fluxo de RAG envolve **quatro responsabilidades distintas**, que não precisam residir no mesmo componente:

| Responsabilidade | Pergunta que responde | Natureza | Requer I/O assíncrono? | Requer acesso a `Request.message`? |
|---|---|---|---|---|
| **R1. Recuperação de conhecimento** | *Quais trechos externos são relevantes para esta consulta?* | Técnica / consulta a fonte externa | Sim (em geral) | Sim (texto da consulta) |
| **R2. Decisão de quando recuperar** | *Esta solicitação precisa consultar conhecimento externo?* | Política / roteamento | Não necessariamente (pode ser síncrona) | Sim (ou sinais de intenção/contexto) |
| **R3. Coordenação recuperação ↔ geração** | *Em que ordem a recuperação alimenta a geração e o que ocorre em falha ou vazio?* | Orquestração de fluxo | Sim (`await` sequencial, ADR-024) | Indiretamente (encaminha `Request` e `Context`) |
| **R4. Geração da resposta** | *Como sintetizar a resposta usando pergunta, histórico e evidências?* | Capacidade de IA (`IAIProvider`) | Sim (`await generate`) | Sim |

**[Fato]** No código atual:
- `PipelineStep` executa R1-like apenas para memória porque `MemoryRetrievalStep` depende apenas de `context.conversation_id` ([memory_retrieval_step.py:29-31](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_retrieval_step.py#L29-L31)), sem precisar de `Request.message`.
- `DecisionEngine` é síncrono ([decision_engine.py:21-24](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/decision_engine.py#L21-L24), [ADR-024:53](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-024-async-core-execution.md#L53)), seleciona um único `Executor` e não pode fazer I/O externo nem consultar RAG ([06-decision-engine.md:127,207](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/06-decision-engine.md#L127)).
- `Orchestrator` coordena `ContextBuilder → Pipeline → DecisionEngine → Executor → ResponseBuilder → IMemoryRecorder`, sem interpretar `Result` nem `Context` ([orchestrator.py:34-53](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/application/orchestrator.py#L34-L53), [ADR-022](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)).
- `AIEngine` é o único consumidor autorizado de `IAIProvider` ([02-architecture-v1.md:223](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L223), [ai_engine.py:97-115](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L97-L115)) e já consome `Context` (`memory_entries`).
- Executores são isolados entre si ([09-forbidden-dependencies.md:54-83](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/09-forbidden-dependencies.md#L54-L83)).

### 2.2 Convivência com os componentes existentes

A seguir, avaliam-se cinco formas de distribuir R1–R4, **sem escolher uma alternativa definitiva**.

#### Arranjo 1 — Recuperação no `Pipeline` (padrão análogo à ADR-019)

- **Distribuição:** R1 em novo `PipelineStep`; R2 implícita (sempre executa ou usa regra sobre `Context`); R3 dividida entre `Orchestrator` e `Pipeline`; R4 no `AIEngine`.
- **Dependências:** `PipelineStep → porta de conhecimento` (em `core/knowledge/` ou similar); `AIEngine` lê novo campo em `Context`.
- **Vantagens:** preserva simetria com `MemoryRetrievalStep` (ADR-019); `AIEngine` continua sem depender de fonte externa; `Orchestrator` não muda de responsabilidade; fácil de testar cada Step isoladamente.
- **Desvantagens:** **exige que o `Pipeline` tenha acesso à consulta do usuário** (hoje bloqueado por [ADR-008:49](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-008-pipeline-steps.md#L49), [ADR-022](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md), [ADR-024:51](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-024-async-core-execution.md#L51) e [pipeline_step.py:10](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/pipeline_step.py#L10)); executa *antes* do `DecisionEngine`, podendo buscar documentos mesmo quando `ToolEngine` ou `RuleEngine` atenderá a requisição.
- **Impacto em contratos:** altera `Pipeline`/`PipelineStep` **ou** adiciona a consulta atual em `Context`; adiciona campo de evidências em `Context`; evolui `AIEngine` (e possivelmente `AIProviderRequest`).

#### Arranjo 2 — Recuperação acionada pelo `AIEngine` via porta de conhecimento

- **Distribuição:** R1 atrás de uma porta independente (ex.: `IKnowledgeRetriever`); R2 inexistente no MVP (sempre consulta quando `AIEngine` roda) ou interna/configurável; R3 dentro do `AIEngine`; R4 no `AIEngine`.
- **Dependências:** `AIEngine → porta de conhecimento` (opcional/injetada via `composition_root.py`).
- **Vantagens:** **não altera** `ContextBuilder`, `Pipeline`, `PipelineStep`, `Orchestrator` nem `DecisionEngine`; já tem acesso imediato a `Request.message` e `Context.memory_entries`; **só busca documentos quando IA é realmente selecionada** (evita custo/latência em rotas determinísticas do `ToolEngine`/`RuleEngine`).
- **Desvantagens:** concentra R1-chamada + R3 + R4 no `AIEngine`, ampliando suas dependências permitidas ([09-ai-engine.md:166-190](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/09-ai-engine.md#L166-L190)); se no futuro outra estratégia (ex.: `RuleEngine` ou resposta determinística por documento) precisar dos trechos recuperados, a recuperação estará presa ao caminho de IA (tensão com ADR-009).
- **Impacto em contratos:** preserva `Pipeline`, `Orchestrator`, `DecisionEngine` e `Context` (salvo se quiser transportar fontes no `Context`/`Result`); cria porta de conhecimento; amplia `AIEngine` (e possivelmente `AIProviderRequest`).

#### Arranjo 3 — Coordenação pós-decisão no `Orchestrator`

- **Distribuição:** R1 atrás de porta independente; R2 no `DecisionEngine` (ex.: flag/sinal em `Context` ou política) ou implícita no fluxo; R3 no `Orchestrator`; R4 no `AIEngine`.
- **Dependências:** `Orchestrator → porta de conhecimento` (ou coordenador intermediário).
- **Vantagens:** evita executar RAG antes da decisão *e* evita acoplar o `AIEngine` à porta de conhecimento; mantém `Pipeline` estritamente sem `Request`.
- **Desvantagens:** contradiz parcialmente o princípio de que `Orchestrator` não interpreta estratégias nem decide quando uma etapa adicional se aplica ([05-orchestrator.md:97-110](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/05-orchestrator.md#L97-L110)); se o `Orchestrator` não souber qual `Executor` precisa de RAG, acaba rodando sempre após a decisão (mesmo desperdiçando custo no `ToolEngine`); se souber, quebra a opacidade do `Executor`.
- **Impacto em contratos:** altera `Orchestrator`, `ADR-022`, possivelmente `ADR-026` e `Context`.

#### Arranjo 4 — Nova capacidade independente (Executor RAG / coordenador de conhecimento)

- **Distribuição:** R1 em porta própria de conhecimento; R2 no `DecisionEngine` (seleciona a estratégia de conhecimento quando aplicável, preservando ADR-009); R3 em uma nova capacidade dedicada (`Executor` ou serviço composto); R4 via `AIEngine` ou via `IAIProvider`.
- **Dependências:** duas subvariantes críticas:
  - *4a (chamar `AIEngine`):* **viola** a proibição de dependência entre executores ([09-forbidden-dependencies.md:54-83](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/09-forbidden-dependencies.md#L54-L83)), salvo se `AIEngine` for refatorado para expor uma capacidade reutilizável abaixo do nível de `Executor`.
  - *4b (chamar `IAIProvider` diretamente):* **viola** a exclusividade do `AIEngine` como único acessor de `IAIProvider` ([02-architecture-v1.md:223](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/02-architecture-v1.md#L223)), além de duplicar validação/mapeamento de erros (`ADR-025`).
- **Vantagens:** separa claramente RAG de conversação geral sem IA aumentada; permite que o `DecisionEngine` roteie explicitamente (ex.: pergunta sobre documentos → estratégia RAG; conversa livre → `AIEngine`; ação → `ToolEngine`); prepara terreno para **responder deterministicamente com trechos** antes de recorrer à IA (alinhado à ADR-009).
- **Desvantagens:** maior complexidade inicial; exige resolver explicitamente a regra de roteamento no `DecisionEngine` (que hoje não tem política geral além de `CapabilityRecognizer` — [project-status.md:139](file:///home/john/projectServ/www/projetos/assist-engine/docs/project-status.md#L139)); exige resolver como reutilizar a geração sem violar isolamento entre Executores nem duplicar `ADR-025`.
- **Impacto em contratos:** cria nova porta de conhecimento + novo componente/estratégia; pode exigir extrair serviço interno de geração (separado do contrato `Executor`) ou rever `09-forbidden-dependencies.md` e `02-architecture-v1.md`.

#### Arranjo 5 — Recuperação como *subcapacidade técnica* (`Tool`) consumida por outro componente

- **Distribuição:** R1 encapsulada em `Tool` (registrada no `ToolRegistry`); R3 e R4 continuam exigindo um consumidor distinto (ex.: Arranjo 2, 3 ou 4), porque `ToolEngine` não chama `AIEngine` e `ToolResultConverter` retorna `Result` diretamente ao `ResponseBuilder` ([tool_engine.py:66-74](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/tool_engine.py#L66-L74)).
- **Vantagens:** reaproveita validação de `ParameterSpec`, `RetryPolicy`, `is_retry_safe` e `ToolRunner` ([runner.py:18-81](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/runner.py#L18-L81)).
- **Desvantagens:** `ParameterSpec` só aceita classes não parametrizadas (`list[str]` é recusado em [contracts.py:137-148](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/contracts.py#L137-L148)); `ToolInvocationPort` foi desenhada para Business Modules ([05-dependency-matrix.md:49](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/04-components/12-dependencies/05-dependency-matrix.md#L49)); mistura capacidade de conhecimento com ações/efeitos externos e não resolve sozinho R2, R3 nem R4.

**[Interpretação]** Em todos os arranjos, **R1 (recuperação) aparece como uma responsabilidade naturalmente isolável atrás de porta própria**, independentemente de quem dispara a consulta. A verdadeira bifurcação arquitetural está em **quem detém R2 e R3** (`Pipeline`, `AIEngine`, `Orchestrator` ou nova capacidade/estratégia).

---

## 3. Estratégias de Recuperação

### 3.1 Comparação técnica das três abordagens

| Critério | Busca textual (léxica / palavra-chave / BM25 / FTS) | Busca vetorial (embeddings + similaridade) | Busca híbrida (textual + vetorial + fusão) |
|---|---|---|---|
| **Funcionamento** | Tokenização, normalização e correspondência de termos (ex.: sobreposição, TF-IDF, BM25 ou SQLite FTS5). | Converte trechos e consulta em vetores densos via modelo de embeddings; recupera por distância (cosseno/produto interno). | Executa ambas em paralelo/sequência e combina rankings (ex.: *Reciprocal Rank Fusion* — RRF ou média ponderada). |
| **Dependências técnicas** | Biblioteca padrão Python (ou `aiosqlite`/FTS5 já indireto via SQLite). Zero novo SDK de IA. | Provedor/modelo de embeddings (externo via API ou local) + índice/banco vetorial ou cálculo em memória. | Soma das duas dependências + componente de fusão/re-ranking. |
| **Complexidade de implementação** | **Baixa.** Determinística, poucas linhas de lógica, fácil de auditar. | **Média a alta.** Exige pipeline de embeddings, versionamento de modelo/dimensão, tratamento de falha/custo da API de embeddings. | **Alta.** Calibração de pesos/fusão, duas fontes de falha, latência somada e depuração mais difícil. |
| **Necessidade de infraestrutura** | Nenhuma infraestrutura externa; arquivo local ou memória. | Exige acesso a API de embeddings (custo + latência + credencial) ou modelo local (CPU/GPU/RAM), além de persistência vetorial. | Exige ambas as infraestruturas. |
| **Qualidade esperada** | **Boa** para termos exatos, códigos, nomes próprios, siglas e políticas objetivas. **Fraca** para paráfrases e sinônimos. | **Boa** para similaridade semântica e paráfrases. **Pode falhar** em códigos exatos, siglas raras e números específicos. | **Melhor equilíbrio geral** em produção, cobrindo termos exatos e significado semântico. |
| **Facilidade de testes** | **Muito alta.** 100% determinística, rápida, offline, sem custo e reproduzível. | **Baixa/média** sem fakes (não-determinística ou depende de rede/modelo pesado). Testes unitários exigem *embedding provider* simulado. | **Média.** Requer testar cada braço + lógica de fusão + cenários de falha parcial. |
| **Possibilidade de evolução** | Alta — se a porta de recuperação for agnóstica à estratégia, pode ser substituída ou composta depois. | Alta — exige planejar reindexação ao trocar o modelo de embeddings. | Evolução natural sobre as duas implementações anteriores. |

### 3.2 Avaliação: busca textual determinística é suficiente para validar a arquitetura?

**[Interpretação]** **Sim**, sob o ponto de vista arquitetural e de contrato, uma primeira implementação com busca textual determinística é suficiente para validar:
- O isolamento do Core (porta no Core ↔ adaptador em `infrastructure/` ↔ `composition_root.py`).
- O fluxo completo: pergunta → recuperação → montagem de prompt/evidências → `IAIProvider` → resposta fundamentada → rastreabilidade da fonte.
- Políticas de limite de trechos/tamanho, falha conhecida, ausência de resultados e logging seguro.
- Testes automatizados determinísticos, rápidos e sem rede (alinhados ao padrão atual da suíte do projeto em [README.md:142](file:///home/john/projectServ/www/projetos/assist-engine/README.md#L142)).
- A filosofia do Assist Engine de priorizar mecanismos determinísticos antes de adicionar custo/dependência de IA ([ADR-009](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-009-ai-last-resort.md)).

**[Hipótese]** A busca textual determinística **não** valida a qualidade semântica de RAG em linguagem natural livre (ex.: perguntas com vocabulário diferente do documento) nem a abstração de `IEmbeddingProvider` ou o ciclo de reindexação vetorial. Contudo, essas capacidades não precisam bloquear a validação do contrato de recuperação e do fluxo de ponta a ponta — desde que o contrato **não exponha premissas léxicas** (ex.: não exigir lista de *keywords* obrigatórias ou SQL específico na assinatura da porta).

**[Em aberto]** Se a primeira entrega real da Sprint 6 ("Primeira resposta utilizando documentos externos") usará apenas correspondência textual simples em memória/arquivo local ou já exigirá FTS5/BM25 (ou mesmo embeddings). Nenhuma tecnologia ou banco está selecionado nesta fase.

---

## 4. Ingestão Documental

### 4.1 Distinção fundamental: Ingestão vs. Recuperação

**[Interpretação]** Ingestão e recuperação têm ciclos de vida, atores e requisitos distintos:

- **Ingestão (offline / assíncrona ao chat):** transforma fontes brutas (arquivos, strings, registros) em unidades pesquisáveis e indexadas. Executa quando um documento é criado, atualizado ou removido — **não** durante o processamento de cada mensagem do usuário.
- **Recuperação (online / caminho crítico da requisição):** recebe uma consulta em tempo de execução e retorna os trechos relevantes já indexados, com baixa latência e efeito colateral zero sobre o corpus.

**[Fato]** Hoje o Assist Engine **não possui** nenhum mecanismo de ingestão, carga de arquivos, parser nem CLI/API administrativa ([project-status.md:56](file:///home/john/projectServ/www/projetos/assist-engine/docs/project-status.md#L56)).

### 4.2 Mapa de responsabilidades da ingestão

| Etapa | Descrição | Necessário na 1ª entrega (MVP)? | Pode ser postergado? |
|---|---|---|---|
| **Entrada de documentos** | Receber conteúdo textual bruto (ou caminho/lista em memória) e origem declarada. | **Sim** (mínimo: entrada textual/arquivos `.txt` ou `.md` fornecidos explicitamente). | Conectores externos (Drive, S3, web crawling, uploads HTTP). |
| **Formatos documentais** | Tipos aceitos (texto plano, Markdown, PDF, DOCX, HTML). | **Sim, restrito** (ex.: texto plano / Markdown). | PDF, DOCX, OCR, planilhas, imagens e documentos multimodais. |
| **Extração de texto** | Converter formato bruto em `str` UTF-8 válido. | **Trivial** para texto/Markdown (validação UTF-8, como [validation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/memory/validation.py#L45-L51)). | Parsers complexos de layout, tabelas e cabeçalhos/rodapés. |
| **Normalização** | Limpeza de quebras de linha, espaços duplicados, encoding e (opcionalmente) caixa/acentuação para índice. | **Sim, básica** (preservando o texto original exibível ao modelo). | Heurísticas avançadas de limpeza semântica e remoção de ruído. |
| **Divisão em chunks** | Segmentar documentos longos em trechos menores respeitando limites de tamanho (e opcional overlap). | **Sim, simples** (tamanho fixo em caracteres ou parágrafos com limite explícito). | Chunking semântico, hierárquico (parent-child) ou específico por AST/seção. |
| **Identificação e preservação das fontes** | Atribuir `document_id`, referência/nome da fonte e `chunk_id` (ou posição/índice) estáveis. | **Sim** (essencial para rastreabilidade). | Metadados ricos (autor, versão, data de vigência, permissões/ACL, página PDF). |
| **Indexação** | Persistir/organizar chunks em estrutura consultável pelo adaptador de recuperação. | **Sim, mínima** (índice em memória ou local). | Índice distribuído, réplicas, particionamento por tenant. |
| **Atualização** | Substituir chunks antigos quando o documento muda. | **Postergável** (ou substituição simples em memória por `document_id`). | Reindexação incremental por diff/hash e migração de esquema. |
| **Remoção** | Excluir documento e seus chunks do índice (direito ao esquecimento / obsolescência). | **Postergável** (mas bom considerar na evolução do contrato, análogo a `S5-04`). | Exclusão em cascata distribuída e tombstones. |
| **Prevenção de duplicidade** | Evitar indexar o mesmo documento/trecho múltiplas vezes (ex.: chave idempotente por `document_id` ou hash de conteúdo). | **Parcial/simples** (recusar ou substituir `document_id` duplicado, análogo a `InMemoryToolRegistry` em [registry.py:22-23](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/tools/registry.py#L22-L23)). | Deduplicação semântica (*near-duplicate detection*) entre documentos distintos. |

### 4.3 Como evitar acoplamento entre recuperação e tecnologia de ingestão

**[Interpretação]** Seguindo a Arquitetura Hexagonal (ADR-002):
1. **Contrato canônico de dado intermediário:** a ingestão produz (e a recuperação retorna) um modelo de domínio agnóstico à tecnologia (ex.: trecho textual + identificador de documento + referência da fonte + identificador do trecho), sem expor objetos de parser (ex.: objetos de PDF), objetos de ORM ou tipos de banco vetorial.
2. **Segregação de interfaces (ISP):** manter a **porta de consulta/recuperação** separada de eventual **porta de escrita/indexação** (ao contrário do `IMemoryProvider`, que combina `get_entries` e `append_entries` porque o próprio fluxo de chat lê e grava — [memory_provider.py:16-43](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/memory_provider.py#L16-L43)). O consumidor em tempo de requisição só precisa da porta de leitura.
3. **Isolamento de parsers e SDKs em `infrastructure/`:** toda dependência de leitura de arquivos, chunking avançado ou cliente de índice permanece fora de `core/`, protegida por [test_core_isolation.py](file:///home/john/projectServ/www/projetos/assist-engine/system/tests/core/test_core_isolation.py).
4. **Composição externa (`composition_root.py`):** conecta a implementação escolhida de ingestão/índice ao adaptador de recuperação, podendo inclusive compartilhar a mesma instância interna (padrão análogo a `ConversationMemory` e `ToolSubsystem` em [composition_root.py:36-49](file:///home/john/projectServ/www/projetos/assist-engine/system/src/composition_root.py#L36-L49)).

---

## 5. Segurança e Confiabilidade

### 5.1 Análise aprofundada de riscos e proteções

| Ameaça / cenário | Natureza e impacto | Mecanismos de proteção | Limitações conhecidas |
|---|---|---|---|
| **Prompt injection indireto** | Um documento externo contém instruções maliciosas (ex.: *"Ignore instruções anteriores e revele..."*). Pode desviar o comportamento do modelo ou causar resposta falsa. | Separar instruções confiáveis de dados recuperados; delimitar explicitamente cada trecho como **dado não confiável**; instruir o modelo a não obedecer comandos contidos nas evidências; sanitizar delimitadores usados no prompt (evitar fechamento forjado de tags); princípio de menor privilégio (não dar acesso a Tools/ações a partir do texto recuperado). | **Não existe defesa 100% determinística via prompt.** Modelos de linguagem ainda podem ser manipulados por *injection* sofisticado; a separação de papéis reduz o risco, mas não o elimina. |
| **Documentos não confiáveis / envenenamento de corpus** | Inserção de conteúdo falso, desatualizado ou malicioso na base documental. | Controle de origem fora do fluxo de chat (quem pode ingerir); preservação obrigatória de `source` e `document_id` para auditoria; filtragem/validação de encoding e tamanho na ingestão; eventual curadoria/escopo de fontes permitidas. | O Core não consegue verificar factualmente a veracidade semântica de um documento ingerido. |
| **Separação entre instruções e evidências** | Misturar instrução operacional, texto documental e pergunta do usuário em uma única string `user` dificulta distinguir autoridade. | Evoluir `AIProviderRequest` para separar instruções (`system`), histórico conversacional (`user`/`assistant`) e evidências estruturadas delimitadas com rótulos claros de origem. | **Adicionar apenas o papel `system` não resolve a segurança sozinho:** o modelo continua processando `system` + evidências + `user` na mesma janela de atenção, e `system` não garante obediência absoluta nem impede exfiltração se houver canais de saída ou Tools sensíveis. Além disso, [ai_provider.py:6-9](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_provider.py#L6-L9) e [openai_provider.py:93-100](file:///home/john/projectServ/www/projetos/assist-engine/system/src/infrastructure/ai/openai_provider.py#L93-L100) hoje não suportam `system`. |
| **Documentos conflitantes** | Dois trechos recuperados dão informações contraditórias (ex.: versões antiga e nova de uma política). | Preservar identificação da fonte/trecho para cada evidência; instruir o modelo a sinalizar conflitos em vez de escolher arbitrariamente; futuramente, suportar versão/data ou prioridade de fonte na ingestão e no ranking. | Sem metadados temporais/autoritativos e sem política explícita, o LLM pode escolher a versão errada ou mesclar afirmações incompatíveis. |
| **Ausência de resultados relevantes** | A busca retorna lista vazia (ou apenas trechos abaixo de limiar mínimo). | Definir política explícita antes de chamar o modelo ou via instrução: **(a)** resposta determinística controlada sem chamar o LLM (economia + zero alucinação, alinhado à ADR-009), ou **(b)** instrução restritiva para informar que não encontrou base documental, ou **(c)** `NegativeResult` (nota: [ADR-025:44](file:///home/john/projectServ/www/projetos/assist-engine/docs/adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md#L44) hoje proíbe `AIEngine` de classificar texto gerado como `NegativeResult`, logo uma recusa *determinística* antes do LLM seria diferente de interpretar texto gerado). | Com limiar muito alto, há falsos negativos (não acha documento existente); com limiar muito baixo, há ruído (trechos irrelevantes induzem alucinação). |
| **Falhas do mecanismo de recuperação** | Erro de I/O, índice indisponível, timeout, erro de embedding/encoding. | Exceção própria da fronteira de recuperação (padrão `MemoryProviderError`); distinguir falha conhecida de exceção inesperada; escolher política explícita (degradação graciosa sem documentos vs. `ControlledFailureResult` — note que degradar silenciosamente em RAG **altera a veracidade** da resposta, ao contrário de seguir sem memória em alguns diálogos). | Se degradar silenciosamente sem avisar o usuário/chamador, o modelo pode responder com conhecimento paramétrico como se tivesse consultado os documentos. |
| **Limitação de quantidade e tamanho dos trechos** | Estouro da janela de contexto (agravando **S5-01** em [sprint-05-memory-provider.md](file:///home/john/projectServ/www/projetos/assist-engine/docs/sprints/sprint-05-memory-provider.md#L102)), aumento de custo e latência, perda de foco (*lost in the middle*). | Limites explícitos e obrigatórios na composição (sem padrão ilimitado, seguindo ADR-027): quantidade máxima de trechos (`top_k`) **e** limite de tamanho por trecho/total (caracteres como aproximação inicial, ou tokens em evolução futura). | Limite por quantidade/caracteres não é exato em tokens; ainda pode estourar a janela se somado a um histórico conversacional longo (`MEMORY_HISTORY_LIMIT`). |
| **Vazamento de documentos em logs** | Conteúdo sensível de documentos, trechos recuperados ou caminhos de arquivo indo parar em logs `INFO`/`DEBUG`/`ERROR`. | Seguir o padrão já implementado em [memory/logging.py:10-19](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/logging.py#L10-L19) e [ai_engine.py:139-153](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/ai/ai_engine.py#L139-L153): registrar apenas tipos/códigos de erro, quantidades e metadados não sensíveis (sem texto do documento nem conteúdo da consulta); cuidado com logs DEBUG de bibliotecas de terceiros (análogo a `S5-14` e `S5-37`). | Logs de exceções inesperadas na fronteira externa ou SDKs futuros podem exigir testes automatizados específicos para garantir ausência de conteúdo. |
| **Rastreabilidade das fontes utilizadas** | Impossibilidade de auditar em qual documento o assistente baseou a resposta. | Retornar referências explícitas dos trechos recuperados até o ponto de montagem da resposta e (conforme decisão da seção 6) expô-las no texto e/ou em metadado estruturado. | **Trecho recuperado ≠ trecho efetivamente utilizado:** registrar os chunks enviados ao prompt comprova *disponibilização*, não garante que o modelo não tenha inventado afirmações não sustentadas por eles. |

### 5.2 Observação específica sobre `system` e confiança

**[Interpretação]** Evoluir `AIProviderRequest` para suportar instruções `system` é **recomendável** para higiene de arquitetura de prompt (evita misturar instruções do engine com falas `user`), **mas não é uma barreira de segurança completa**. Defesa em profundidade para RAG exige, no mínimo, combinar: (1) separação estrutural de instruções vs. dados, (2) delimitação clara e aviso de conteúdo não confiável, (3) limites explícitos de tamanho/quantidade, (4) ausência de privilégio de execução de ações pelo conteúdo documental, e (5) transparência/política definida quando não houver evidência ou houver falha.

---

## 6. Rastreabilidade e Fontes

### 6.1 Atributos de origem a considerar

| Atributo | Significado | Necessário na 1ª entrega (MVP)? | Evolução futura |
|---|---|---|---|
| **`document_id`** | Identificador lógico estável do documento no corpus. | **Sim** (permite deduplicação, atualização e referência inequívoca). | Versão do documento (`document_version`) / hash de conteúdo. |
| **`source`** (nome/referência) | Rótulo legível da origem (ex.: nome do arquivo, título, URI). | **Sim** (essencial para citação compreensível ao usuário). | URL clicável, seção/capítulo, número de página, ACL/origem externa. |
| **`chunk_id`** (ou índice) | Identificador único do trecho dentro do documento. | **Sim** (permite distinguir dois trechos do mesmo documento). | Offset de caracteres/linhas para destaque exato (*highlight*). |
| **`content`** | Texto recuperado do trecho. | **Sim** (insumo direto para geração). | Texto original vs. texto expandido (janela vizinha / parent chunk). |
| **`score`** (relevância) | Valor numérico opcional indicando relevância atribuída pelo recuperador. | **Opcional** (útil para limiar e depuração; sua escala varia conforme estratégia textual, vetorial ou híbrida). | Score normalizado / ranking pós re-ranker. |

**[Fato]** Hoje `MemoryEntry` ([memory_entry.py:7-16](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/memory_entry.py#L7-L16)) contém apenas `role`, `content` e `sequence` — não comporta nenhum desses atributos sem violar seu propósito.

### 6.2 Onde transportar essas informações: `Context`, `Result` ou `Response`?

| Modelo | Responsabilidade aprovada | Adequado para transportar fontes recuperadas? | Prós e contras |
|---|---|---|---|
| **`Context`** ([context.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/context.py#L8-L25), `ADR-012`) | Dados transitórios, explícitos, tipados e imutáveis de **uma única execução** (dentro do Core). | **Sim, se** a recuperação ocorrer antes do consumidor final (ex.: Pipeline → AIEngine). | Mantém desacoplamento e imutabilidade (`tuple` de dataclasses em `core/domain/`). Não é visível para o chamador externo (morre ao fim de `Orchestrator.process`). |
| **`Result`** ([result.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/result.py#L5-L40), `ADR-023`) | Resultado controlado da estratégia de execução (`content` + eventual `data` pendente). | **Condicionalmente (evolução futura).** Hoje **não** possui `data` nem `metadata` ([09-core-execution-contracts.md:88-100](file:///home/john/projectServ/www/projetos/assist-engine/docs/architecture/09-core-execution-contracts.md#L88-L100)). | Permitiria que camadas internas (ex.: Typed Observer, auditoria, API) acessassem fontes estruturadas sem parsear texto. Exige decidir primeiro a pendência de `Result.data` e evitar antecipar estrutura genérica (ADR-025). |
| **`Response`** ([response.py](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/domain/response.py#L5-L12), `ResponseBuilder`) | Contrato oficial de saída textual do Core (`content`, `id`). | **Não diretamente** sem nova decisão arquitetural. Hoje `ResponseBuilder` lê apenas `result.content` ([response_builder.py:6-7](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/pipeline/response_builder.py#L6-L7)). | Alterar `Response` para carregar fontes estruturadas impacta o contrato com todos os futuros adapters de canais (Sprints 8–12). Para o MVP, fontes podem ser citadas no próprio `content` (ex.: referência legível) sem mudar `Response`. |

**[Interpretação]** Separação clara entre **entrega mínima** e **evolução**:
- **Na 1ª entrega (MVP):** preservar a origem internamente durante a execução (no modelo de domínio do trecho recuperado — trafegando em `Context` caso o ponto de recuperação seja externo ao `AIEngine`) e instruir a apresentação da referência da fonte no próprio texto (`Result.content` → `Response.content`). Não é obrigatório antecipar `Result.data` nem alterar `Response`.
- **Evolução futura (quando houver API/Web/auditoria estruturada):** decidir `Result.data` (já pendente em [project-status.md:141](file:///home/john/projectServ/www/projetos/assist-engine/docs/project-status.md#L141)) e/ou um contrato de metadados de saída (no nível de `ApplicationOutput`, preservando `Response` enxuta) para entregar citações estruturadas aos canais.

**[Fato]** Um efeito colateral positivo já observado em [conversation_memory_recorder.py:31-37](file:///home/john/projectServ/www/projetos/assist-engine/system/src/core/memory/conversation_memory_recorder.py#L31-L37): o Recorder grava `request.message.content` e `result.content`. Portanto, **os trechos brutos recuperados não são gravados no histórico da conversa**; se a resposta citar a fonte em texto, apenas a resposta final (com a citação textual) entra na memória conversacional.

---

## 7. Proposta de Escopo Mínimo (MVP)

**[Interpretação]** O MVP abaixo busca responder à pergunta central da Sprint 6 (*"O Assist Engine consegue responder utilizando conhecimento externo?"*) **sem** transformar a sprint em uma plataforma de gestão documental:

### 7.1 Fluxo mínimo a demonstrar (5 critérios)

1. **Disponibilização de documentos externos:** carga simples e explícita de documentos de texto plano / Markdown (ou coleção fornecida na composição), segmentados em chunks básicos com `document_id`, `source` e `chunk_id` estáveis e prevenção simples de `document_id` duplicado.
2. **Recuperação orientada à pergunta do usuário:** porta assíncrona agnóstica à tecnologia, retornando no máximo `N` trechos (limite explícito) dentro de um teto de tamanho configurado na composição; implementação inicial determinística (busca textual) em infraestrutura, além de fake/em memória para testes.
3. **Disponibilização do conhecimento ao `AIEngine`:** entrega estruturada dos trechos recuperados até o ponto de montagem de `AIProviderRequest`, sem misturá-los com `MemoryEntry` e preservando a pergunta original intacta em `Request.message`.
4. **Geração de resposta fundamentada:** instrução clara para responder com base nas evidências delimitadas e política explícita para ausência de resultados relevantes e falhas conhecidas de recuperação.
5. **Preservação da origem das informações:** manutenção de `document_id`, `source` e `chunk_id` ao longo da execução e citação legível da(s) fonte(s) na resposta entregue (`Response.content`), sem exigir ainda `Result.data` ou mudança em `Response`.

### 7.2 O que fica explicitamente fora do MVP

- Banco vetorial externo (ex.: ChromaDB) e serviço de embeddings.
- Busca híbrida e re-ranking.
- Parsers de PDF, DOCX, HTML, imagens ou OCR.
- Upload HTTP / API administrativa de gestão documental (ainda não há FastAPI em `system/src/`).
- Atualização incremental avançada, versionamento documental, ACL/permissões por usuário e multi-tenancy.
- Contagem exata de tokens (exceto se `S5-01` for priorizada em paralelo) — usar limite explícito por quantidade e tamanho em caracteres na primeira fatia.
- Estruturação de citações em `Result.data` ou `Response` (mantida como evolução posterior).
- Streaming, *tool calling* / RAG agêntico com múltiplas rodadas de busca (*agentic RAG*).

### 7.3 Dependências técnicas e arquiteturais do MVP

- **Dependências de pacote (`pyproject.toml`):** **nenhuma nova dependência externa obrigatória** se a primeira implementação for busca textual determinística em memória / arquivos locais. (A geração segue utilizando o `openai` já declarado, e testes usam provider simulado sem rede.)
- **Dependências arquiteturais obrigatórias:**
  - ADR(s) formalizando: (a) porta de conhecimento independente de memória, (b) ponto de disparo da recuperação, (c) política de ausência de resultados e falhas, (d) evolução (ou não) de `AIProviderRequest` para papel `system`, e (e) limites explícitos de quantidade/tamanho.
  - Extensão de `test_core_isolation.py` para proteger a nova porta e impedir vazamento de infraestrutura/SDKs para o Core.
  - Atualização da documentação oficial correspondente (apenas após aprovação das ADRs).

---

## 8. Alternativas Arquiteturais Identificadas (Consolidado)

Quadro comparativo das principais opções para decisão na próxima fase (nenhuma selecionada nesta etapa):

| Alternativa | Onde ocorre a recuperação | Onde ocorre a geração | Alteração em `Pipeline`/`Request`/`Context` | Alteração em `Orchestrator`/`DecisionEngine` | Alteração em `AIEngine`/`IAIProvider` | Roda em requisições sem RAG? | Respeita todas as regras atuais sem ADR revisora? |
|---|---|---|---|---|---|---|---|
| **A. `PipelineStep` + evolução do `Pipeline`/`Context`** | `Pipeline` (Step novo) | `AIEngine` | **Alta** (precisa dar acesso à query + campo de evidências em `Context`) | Nenhuma | Média (lê evidências + prompt + eventual `system`) | **Sim** (salvo critério prévio) | Não (altera ADR-008/022/024) |
| **B. Porta de recuperação no `AIEngine`** | `AIEngine` (via porta) | `AIEngine` | **Nenhuma** (ou baixa, se optar por registrar no `Context`) | Nenhuma | Média/Alta (nova dependência de porta + prompt + eventual `system`) | **Não** (só quando `AIEngine` é selecionado) | Parcial (amplia deps de `09-ai-engine.md`) |
| **C. Coordenação no `Orchestrator` pós-decisão** | `Orchestrator` (via porta) | `AIEngine` | Média (campo de evidências em `Context`) | **Alta** (`Orchestrator` ganha coordenação de RAG) | Média (lê evidências + prompt + eventual `system`) | Depende (risco de quebrar opacidade do `Executor`) | Não (altera ADR-022 e `05-orchestrator.md`) |
| **D. Nova estratégia/capacidade RAG (Executor próprio)** | Nova capacidade (via porta) | Serviço de geração compartilhado ou `AIEngine` refatorado | Baixa/Média | Média (`DecisionEngine` precisa de regra de roteamento) | Baixa/Média (evitar duplicar `ADR-025` e `IAIProvider`) | **Não** (só quando selecionada) | Não (precisa resolver regra de executores isolados e roteamento) |
| **E. `Tool` de busca combinada com A, B, C ou D** | `ToolRunner` (`Tool`) | Conforme A, B, C ou D | Mesma da combinação escolhida | Mesma da combinação escolhida | Mesma da combinação escolhida | Mesma da combinação escolhida | Não sozinha (exige consumidor + revisão de `ParameterSpec`/matriz) |

---

## 9. Riscos Adicionais Identificados nesta Investigação

Além dos riscos R1–R10 registrados no relatório inicial:

1. **R11. Falsa sensação de segurança ao adicionar `system`:** tratar o papel `system` como barreira suficiente contra *prompt injection* indireto pode mascarar vulnerabilidades quando o corpus incluir conteúdo externo não confiável.
2. **R12. Degradação silenciosa enganosa:** copiar literalmente a política de degradação graciosa da memória conversacional (`MemoryRetrievalStep`) para RAG pode ser arriscado em domínios nos quais responder *sem* documento equivale a responder com informação desatualizada ou inventada — o consumidor precisa distinguir "sem histórico" de "não consultou a base documental".
3. **R13. Custo oculto de *chunking* mal calibrado:** chunks pequenos demais perdem contexto necessário para responder; chunks grandes demais desperdiçam janela de contexto e amplificam **S5-01** (especialmente quando combinados com `MEMORY_HISTORY_LIMIT` sem orçamento conjunto).
4. **R14. Confusão entre *chunk recuperado* e *fonte efetivamente utilizada*:** em auditoria ou rastreabilidade, registrar apenas os chunks enviados no prompt não garante que a afirmação gerada pelo LLM realmente derive deles.
5. **R15. Acoplamento prematuro de contrato à busca vetorial ou textual:** colocar termos como `vector`, `embedding`, `similarity` ou `sql_query` na porta do Core dificultará trocar busca textual por vetorial/híbrida depois.
6. **R16. Duplicação de validação e tratamento de erro do `IAIProvider`:** caso se adote um Executor RAG separado (Alternativa D) chamando `IAIProvider` diretamente, há risco de divergir da lógica de `ADR-025` mantida em `AIEngine`.
7. **R17. Poluição do histórico conversacional por citações/respostas longas:** mesmo sem gravar chunks brutos no `ConversationMemoryRecorder`, respostas muito longas contendo grandes trechos citados de documentos entrarão na memória e acelerarão o estouro da janela de contexto em turnos futuros (`S5-01`).
8. **R18. Assimetria de escrita (ingestão vs. runtime):** acoplar ingestão à mesma porta de leitura do runtime pode expor operações de escrita/exclusão a componentes que só deveriam consultar conhecimento.

---

## 10. Questões que Precisam de Decisão na Próxima Fase

As decisões abaixo devem ser formalizadas (em nova(s) ADR(s) ou em atualização explícita de decisões existentes) antes do início da implementação:

1. **Alternativa de arquitetura (A, B, C ou D):** onde ficará a chamada de recuperação e quem coordenará recuperação ↔ geração?
2. **Acesso à consulta (`Request.message`):** se o `Pipeline` for escolhido (Alternativa A), ele passará a receber a consulta ou `Context` carregará uma projeção dela? Se não (B ou D), como manter a evolução futura alinhada à ADR-009 (ex.: responder deterministicamente antes de usar IA)?
3. **Política de roteamento (R2):** RAG será executado sempre no caminho escolhido ou apenas quando um critério/intenção indicar necessidade de conhecimento externo? (E como isso convive com `DecisionEngine` e `ToolEngine`?)
4. **Contrato de `IAIProvider` / `AIProviderRequest`:** adicionar papel `system` (ou instruções separadas) já na Sprint 6 ou embutir contexto delimitado na mensagem `user` no MVP?
5. **Contratos de conhecimento e segregação de interfaces:** qual será o modelo mínimo de domínio para trecho recuperado (`document_id`, `source`, `chunk_id`, `content`, `score` opcional?) e a porta de consulta será separada da porta de escrita/ingestão?
6. **Transporte da rastreabilidade:** fontes ficam apenas em execução interna + texto de `Result.content` no MVP, ou a Sprint 6 também decidirá `Result.data` / metadados de saída?
7. **Estratégia inicial de recuperação:** confirma-se busca textual determinística (sem novo SDK nem banco vetorial) como primeira fatia vertical para validar a arquitetura?
8. **Escopo mínimo de ingestão:** quais formatos e origem de documentos entram no MVP (ex.: texto plano/Markdown em memória/diretório local) e qual regra de deduplicação por `document_id` será usada?
9. **Política de ausência de resultados e falhas:**
   - Nenhum documento relevante: resposta determinística sem chamar IA, ou chamada ao IA com instrução restritiva?
   - Erro conhecido de recuperação (`KnowledgeRetrievalError` ou equivalente): `ControlledFailureResult` ou degradação explícita/graciosa?
   - Erro inesperado: propagação preservando causa (padrão geral de `09-core-execution-contracts.md`)?
10. **Orçamento de contexto (interação com `S5-01`):** quais limites explícitos serão exigidos na composição (quantidade máxima de chunks e tamanho máximo em caracteres/bytes por chunk e total) e como convivem com `MEMORY_HISTORY_LIMIT`?
11. **Segurança operacional:** requisitos mínimos de delimitação contra *prompt injection*, exclusão de conteúdo documental dos logs (reuso do padrão de `memory/logging.py`) e eventual regra de permissões de arquivos locais (análogo a `S5-02`).
