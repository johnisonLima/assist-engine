# Consolidação Arquitetural — Sprint 6 (RAG)

**Status:** Aprovada para documentação e implementação incremental  
**Data:** 2026-12-30  
**Escopo:** decisões arquiteturais D1–D20 e ajustes incorporados após duas revisões independentes.

## 1. Objetivo

Definir a primeira capacidade de Retrieval-Augmented Generation (RAG) do Assist Engine: recuperar evidências de documentos externos e disponibilizá-las ao AI Engine para fundamentar uma resposta, preservando as fronteiras do Core, a independência de provedores e a separação entre Knowledge e memória conversacional.

Este documento registra a consolidação inicial das decisões aprovadas. Para regras normativas atuais, prevalecem as ADRs 028–033 e os contratos/documentos arquiteturais por elas referenciados; este relatório não substitui nem duplica integralmente essas especificações. Quando houver divergência de detalhe, consulte as ADRs vigentes.

## 2. Escopo do MVP

Incluído:
- documentos locais TXT e Markdown, decodificados como UTF-8;
- ingestão realizada na infraestrutura, fora do Core;
- chunking determinístico;
- índice construído no bootstrap e imutável durante o atendimento;
- recuperação textual determinística, sem embeddings ou dependência externa;
- contrato assíncrono de leitura no Core;
- integração sequencial da recuperação com geração no AI Engine;
- evidências com origem rastreável;
- política explícita para ausência de evidências;
- composição, validação, segurança e logging seguro;
- testes unitários, integração, isolamento e não regressão.

Fora do MVP:
- embeddings, banco vetorial, busca semântica ou reranking;
- PDF, OCR, imagens ou documentos binários;
- ingestão e atualização de documentos em runtime;
- API administrativa, ACL multi-tenant e gerenciamento remoto;
- query rewriting por LLM;
- corte ou sumarização do histórico conversacional;
- alteração de Result/Response para transportar metadados estruturados de fontes;
- tool calling pelo AI Engine.

## 3. Fronteiras e responsabilidades

### 3.1 Knowledge e Memory

Knowledge representa conteúdo externo recuperável por consulta. Memory representa o histórico de turnos de uma conversa, recuperado pelo Memory Provider e transportado em Context.

Knowledge não reutiliza IMemoryProvider, MemoryRetrievalStep, ConversationMemoryRecorder, MemoryEntry ou armazenamento de memória. Memory não passa a armazenar documentos ou chunks.

### 3.2 Organização

- `core/knowledge/`: contratos e modelos mínimos da capacidade.
- `infrastructure/knowledge/`: leitura de arquivos, ingestão, chunking, índice e implementação do Retriever.
- Composition Root: valida configuração, constrói o índice e injeta a implementação.
- AIEngine: consome a porta de recuperação e coordena retrieval e geração no MVP.
- IAIProvider: continua sendo a fronteira exclusiva para geração textual.

Não criar KnowledgeDocument no Core no MVP. Caso seja útil para ingestão, esse modelo pertence à infraestrutura.

## 4. Contratos de Knowledge

### 4.1 IKnowledgeRetriever

Porta assíncrona e somente leitura:

```python
async def retrieve(
    request: KnowledgeRetrievalRequest,
) -> KnowledgeRetrievalResult:
    ...
```

A porta não expõe caminhos, SQL, mecanismo de índice, keywords ou detalhes do algoritmo de busca.

### 4.2 KnowledgeEvidence

Modelo imutável por evidência, contendo:
- `chunk_id`;
- `document_id`;
- `title`;
- `source`;
- `content`;
- `position`.

Textos devem ser strings não vazias após strip. position deve ser inteiro não negativo; bool não é aceito como int. Evidências de um mesmo document_id dentro de um resultado devem concordar em title e source.

### 4.3 KnowledgeRetrievalRequest

Modelo imutável com consulta textual, limite de resultados e limite total de caracteres de conteúdo. Consulta deve ser texto não vazio e codificável em UTF-8. limit e max_content_length devem ser inteiros positivos; bool deve ser rejeitado.

### 4.4 KnowledgeRetrievalResult

Contém `evidences: tuple[KnowledgeEvidence, ...]`. Deve normalizar a coleção para tuple e validar cada elemento.

Resultado vazio significa nenhuma evidência selecionável dentro dos limites da requisição, não falha operacional. Pode ocorrer em duas situações:
- nenhuma correspondência encontrada;
- correspondências encontradas, mas nenhuma evidência cabe no orçamento.

A referência normativa é a [ADR-028](../../adr/ADR-028-knowledge-retrieval-contracts.md), atualizada em 2026-12-31. As políticas da seção 7 não mudam e valem para as duas situações.

## 5. Estratégia de recuperação

O MVP utiliza busca textual determinística local. Não introduz dependências de embeddings, serviços externos ou banco vetorial. A ordenação precisa ser estável: relevância lexical definida pelo adaptador e desempate por `(document_id, position, chunk_id)`.

Quando Knowledge está habilitado, a consulta é realizada em toda execução textual suportada, sem classificador heurístico dentro do AIEngine. A validação de conteúdo não textual (`_UNSUPPORTED_CONTENT`) ocorre antes de chamar o Retriever.

A consulta usa somente `Request.message.content`. Perguntas de acompanhamento como “pode detalhar?” podem não recuperar o assunto mencionado apenas em memory_entries. Essa limitação é aceita e documentada; não haverá reescrita de consulta por LLM no MVP.

## 6. Integração no AIEngine

AIEngine recebe `IKnowledgeRetriever | None` e `KnowledgePolicy | None` como dependências opcionais, com default None para manter compatibilidade de instanciações existentes. Retriever e política são fornecidos juntos ou ambos ausentes. `KnowledgePolicy` contém `KnowledgeMode`, `limit`, `max_content_length` e `max_sources_length`; a composição oficial decide explicitamente se Knowledge está habilitado.

Quando `knowledge_retriever is None`, AIEngine preserva exatamente o comportamento atual: sem consulta, sem SYSTEM e sem seção de fontes.

Quando habilitado:
1. rejeitar conteúdo não textual e texto que não possa ser codificado em UTF-8 estrito antes da recuperação;
2. consultar IKnowledgeRetriever assincronamente;
3. tratar ausência de evidências conforme a política D9;
4. preparar instruções SYSTEM confiáveis; com Knowledge habilitado, sempre que o `IAIProvider` for invocado, a requisição contém exatamente uma mensagem SYSTEM na posição zero (no modo `STRICT_GROUNDED` sem evidências, o provider não é invocado);
5. projetar histórico, evidências e mensagem atual em mensagens USER/ASSISTANT;
6. chamar IAIProvider assincronamente;
7. anexar fontes consultadas somente a resultados funcionais válidos;
8. converter a resposta para Result segundo ADR-025.

Recuperação e geração são sequenciais. Não introduzir paralelismo implícito. Exceções inesperadas do Retriever e do provider propagam-se; somente a exceção conhecida KnowledgeRetrievalError é convertida em falha controlada.

## 7. Política de ausência de evidências (D9)

A aplicação escolhe explicitamente, na composição, um dos modos de um Enum simples:

### STRICT_GROUNDED
Quando a recuperação retorna evidências vazias:
- não chamar o LLM;
- retornar resposta determinística informando que não foram encontradas informações na base documental;
- não produzir resposta factual baseada no conhecimento paramétrico do modelo.

### CONVERSATIONAL_WITH_NOTICE
Quando a recuperação retorna evidências vazias:
- continuar a conversa chamando o LLM;
- incluir instrução restritiva de ausência de evidências;
- acrescentar ao conteúdo final um aviso determinístico gerado pelo código, informando que a resposta não foi fundamentada na base documental.

O aviso será aplicado também a saudações e conversas gerais sem evidências. Não haverá classificador heurístico para suprimi-lo. O modo conversacional não garante correção factual; garante apenas transparência determinística sobre a ausência de fundamentação documental.

A ausência de evidências não é erro. Falha operacional conhecida gera `ControlledFailureResult(code="knowledge.retrieval_failed")`. O AIEngine captura somente KnowledgeRetrievalError; exceções inesperadas propagam-se.

## 8. SYSTEM e contrato AI Provider (D6)

`AIProviderMessageRole.SYSTEM` será acrescentado somente à fronteira do AI Provider. Não alterar MessageRole nem MemoryEntry.

Regras:
- no máximo uma mensagem SYSTEM;
- SYSTEM, quando presente, deve ser a primeira mensagem;
- deve existir ao menos uma mensagem não-SYSTEM;
- conteúdo SYSTEM é reservado a instruções confiáveis;
- evidências externas nunca são colocadas em SYSTEM;
- adapters mapeiam explicitamente todos os roles; role desconhecido produz falha clara, nunca fallback silencioso para assistant.

A projeção, quando RAG está habilitado, preserva os turnos anteriores, insere as evidências da consulta atual como conteúdo USER não confiável e acrescenta a pergunta atual do usuário como USER. A ordenação exata deve manter distinção entre histórico anterior, evidências atuais e pergunta atual. O contrato de provider continua independente de Request, Context e Result.

## 9. Ingestão e ciclo de vida

A infraestrutura:
- percorre somente as extensões permitidas TXT e MD;
- lê UTF-8 estrito;
- valida caminhos canônicos e rejeita qualquer link simbólico visível abaixo da raiz configurada, além de impedir path traversal;
- não percorre diretórios não previstos;
- rejeita arquivos vazios, duplicidade de document_id, conteúdo inválido e chunks órfãos;
- constrói o índice sincronamente no bootstrap;
- falha por completo (fail-fast) se a ingestão de qualquer arquivo falhar;
- rejeita base com zero documentos quando Knowledge estiver habilitado;
- publica índice imutável para leitura concorrente.

Atualização e remoção em runtime ficam fora do MVP.

## 10. Identidade dos documentos e chunks

`document_id` deriva da origem canônica relativa à raiz documental, normalizada em POSIX, sem segmentos `..`. `chunk_id` é determinístico por posição: `f"{document_id}#{position}"`.

A estabilidade é garantida dentro do snapshot e entre reinicializações sem alteração dos arquivos. Identidade resistente a edições, hash/versionamento de conteúdo e migrações são adiados até existir atualização em runtime. Duplicidade de document_id é rejeitada.

## 11. Chunking e limites

A configuração exige valores positivos para:
- tamanho de chunk;
- overlap (inteiro não negativo; zero permitido);
- limit de evidências;
- max_content_length.

A composição valida `chunk_size <= max_content_length`. Parágrafos maiores que o tamanho máximo devem ser divididos deterministicamente, sem perda ou duplicação de caracteres; overlap configurado pode preservar contexto nas bordas. O Retriever descarta chunks inteiros que excedam o orçamento restante, sem truncamento semântico.

`max_content_length` contabiliza a soma de `len(evidence.content)`; títulos, origem e delimitadores não entram nessa métrica. Empates são resolvidos por `(document_id, position, chunk_id)`. Não alterar ou truncar Context.memory_entries: S5-01 permanece fora desta Sprint.

## 12. Segurança e prompt

Conteúdo, título e origem são dados externos não confiáveis. Não os inserir em SYSTEM. Delimitadores devem ser protegidos por escaping definido e testável, incluindo caracteres capazes de fechar o bloco de evidências. Validar UTF-8/surrogates na ingestão e a consulta na fronteira do Retriever.

A ausência atual de tool calling limita o impacto de instruções maliciosas a respostas textuais; reavaliar a ameaça antes de introduzir tool calling.

## 13. Fontes e rastreabilidade

Quando houver evidências e uma resposta funcional válida, AIEngine acrescenta seção determinística intitulada **“Fontes consultadas (trechos recuperados):”**, com documentos deduplicados por document_id. Não afirmar que as fontes “confirmam” a resposta.

A seção:
- é omitida quando não há evidências;
- possui limite de comprimento para não inflar excessivamente a memória;
- nunca é anexada a ControlledFailureResult;
- não inclui chunks brutos no histórico como mensagens separadas.

ConversationMemoryRecorder continuará gravando result.content conforme a política da ADR-027. O efeito de fontes no crescimento do histórico é uma limitação conhecida; não alterar a política de memória nem S5-01 nesta Sprint.

## 14. Erros e logging

`KnowledgeRetrievalError` representa falha operacional conhecida da recuperação e gera `knowledge.retrieval_failed`. Exceções inesperadas propagam-se. Falhas de ingestão são explícitas no bootstrap e abortam a composição.

Logs não podem conter conteúdo documental, consultas, caminhos absolutos ou `str(exc)`; evitar `logger.exception` quando a exceção puder incorporar esses dados. Registrar somente códigos, tipos de exceção, contagens seguras e interaction_id quando disponível, inclusive em DEBUG.

## 15. Concorrência

O índice fica imutável após o bootstrap. Leitura concorrente não exige locks para estruturas imutáveis em memória. Isso não altera a execução sequencial dentro de uma interação (ADR-024). Adaptadores futuros com disco, SQLite ou rede por consulta deverão reavaliar sincronização, pool, cancelamento e isolamento.

## 16. Compatibilidade e não regressão

- Python mínimo 3.10; usar Enum, não StrEnum.
- AIEngine sem Retriever preserva exatamente o request atual, sem SYSTEM nem fontes.
- Atualizar os call sites existentes se a assinatura exigir nomeação explícita; não mudar comportamento dos testes sem RAG.
- Não cortar Context.memory_entries; manter test_whole_history_is_sent.
- MessageRole, MemoryEntry, Request, Context, Result e Response permanecem inalterados no MVP, exceto os contratos expressamente previstos.

## 17. Testes de aceitação

Cobrir:
- contratos e validações dos modelos, inclusive bool em campos inteiros;
- busca textual, ranking e desempate determinísticos;
- ingestão TXT/MD, UTF-8, arquivos vazios, base vazia, duplicatas, path traversal, symlinks externos e falha parcial;
- chunking de parágrafos grandes, overlap, limite individual e orçamento agregado;
- índice imutável e leitura concorrente;
- Retriever vazio, KnowledgeRetrievalError e exceção inesperada;
- ambos os modos D9, com e sem evidências;
- SYSTEM na posição zero, cardinalidade, mensagem não-SYSTEM e mapping explícito do OpenAIProvider;
- escaping de content, title e source;
- seção de fontes deduplicada, limitada e ausente em falhas;
- fontes e comportamento em memória;
- conteúdo não textual rejeitado antes da recuperação;
- não regressão com knowledge_retriever=None;
- isolamento AST do Core;
- Python 3.10;
- logging DEBUG sem dados sensíveis;
- test_whole_history_is_sent sem alteração.

## 18. ADRs e documentação normativa

A consolidação será registrada pelas seguintes ADRs:
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
- ADR-032 — Segurança e rastreabilidade de evidências RAG.
- ADR-033 — Estratégia de recuperação textual.

A evolução de SYSTEM será incorporada à ADR-021 e ao documento AI Provider Contracts, pois pertence à propriedade daquele contrato, não à capacidade Knowledge.

## 19. Revisões independentes

A arquitetura foi submetida a duas revisões independentes documentadas nos relatórios da Fase 1 e da segunda revisão. As recomendações foram avaliadas e incorporadas, com destaque para D9, identidade de chunks, SYSTEM, compatibilidade retroativa, ciclo de vida fail-fast, logging e segurança.

## 20. Limites desta consolidação

Este documento não afirma que RAG já esteja implementado. As decisões aqui descritas orientam a documentação normativa e o planejamento da implementação. A Sprint só será concluída após implementação, testes, revisão independente e checklist final.

O parágrafo anterior descreve o momento da consolidação. A implementação posterior e a conclusão da Sprint, em 2026-12-31, estão no [registro da Sprint 6](../../sprints/sprint-06-rag.md#encerramento).
