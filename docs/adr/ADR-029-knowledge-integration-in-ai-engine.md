# ADR-029 — Integração de Knowledge no AIEngine

**Status:** Aceita  
**Data:** 2026-12-30  
**Atualização:** 2026-12-31 — política, validação da mensagem e composição detalhadas antes da Parte 4 da Sprint 6

## Contexto

O RAG do MVP precisa recuperar evidências antes de gerar uma resposta. As alternativas que alteram Orchestrator, Pipeline ou Decision Engine aumentam o impacto e confundem recuperação documental com seleção de estratégia. O AIEngine já prepara a requisição ao provider e pode coordenar a sequência no MVP.

## Decisão

Além do provider de IA, o AIEngine recebe duas dependências opcionais:
- `IKnowledgeRetriever | None`, com default `None`;
- `KnowledgePolicy | None`, com default `None`.

As duas são fornecidas juntas ou permanecem ambas ausentes; a combinação incompleta é rejeitada com `ValueError`. O default pertence ao parâmetro do AIEngine: as propriedades internas de `KnowledgePolicy` continuam obrigatórias e sem valor padrão.

Quando ambas são None, Knowledge está desabilitado, e o AIEngine mantém exatamente a projeção atual: histórico conversacional seguido da mensagem atual, sem SYSTEM e sem seção de fontes.

Quando habilitado, AIEngine:
1. rejeita conteúdo não textual, ou texto sem representação em UTF-8 estrito, antes de consultar Knowledge;
2. consulta IKnowledgeRetriever usando somente o conteúdo textual da mensagem atual;
3. trata ausência de evidências conforme ADR-031;
4. prepara instruções e evidências para o provider;
5. aguarda a geração;
6. anexa fontes somente a resultado funcional válido.

A recuperação e a geração são assíncronas e sequenciais. AIEngine não chama Memory Provider, não altera Context, não corta memory_entries e não depende de implementação concreta. Orchestrator, Pipeline, Decision Engine, Result e Response permanecem inalterados.

A escolha de consultar Knowledge quando habilitado não cria classificador heurístico no AIEngine. Follow-ups que dependem exclusivamente do histórico podem não recuperar documentos no MVP; query rewriting por LLM está fora do escopo.

### Política de uso

O modo e os limites chegam ao AIEngine em `KnowledgePolicy`, objeto imutável de `core/ai/`:

| Propriedade | Conteúdo |
|---|---|
| `mode` | `KnowledgeMode`, Enum com `STRICT_GROUNDED` e `CONVERSATIONAL_WITH_NOTICE` (ADR-031) |
| `limit` | Quantidade máxima de evidências recuperadas |
| `max_content_length` | Orçamento de conteúdo das evidências, em caracteres (ADR-030) |
| `max_sources_length` | Orçamento dos itens da seção de fontes, em caracteres (ADR-031) |

A construção valida todas as propriedades: `mode` deve ser instância de `KnowledgeMode`; `limit`, `max_content_length` e `max_sources_length` devem ser inteiros positivos, rejeitando `bool`. Tipo inválido (inclusive `bool`) gera `TypeError`; valor inteiro menor que 1 gera `ValueError`. Nenhuma propriedade tem valor padrão.

Retriever e política são fornecidos juntos ou permanecem ambos ausentes; a construção do AIEngine rejeita a combinação incompleta com `ValueError`. `limit` e `max_content_length` são repassados em `KnowledgeRetrievalRequest`. A validação de `limit` e `max_content_length` também permanece em `KnowledgeRetrievalRequest`, pois protege o contrato de invocação independentemente da validação prévia da política.

### Mensagem sem representação em UTF-8

Com Knowledge habilitado, o AIEngine verifica a mensagem atual antes de criar a consulta. Se ela não puder ser codificada em UTF-8 estrito, retorna `ControlledFailureResult(code="ai_unsupported_content")`, sem chamar o Retriever nem o provider. O código e o conteúdo são os já usados para mensagem não textual (ADR-025).

A verificação é explícita e não captura `ValueError`. Uma evidência que não possa ser representada em UTF-8 estrito viola a fronteira do Retriever: o AIEngine levanta `ValueError`, sem dados externos na mensagem nem na causa, e o erro propaga-se. Um `ValueError` levantado pelo Retriever também é inesperado e propaga-se.

Sem Knowledge, essa verificação não existe, e o comportamento atual é preservado.

### Composição

`compose_knowledge(environ)`, no Composition Root, compõe Knowledge a partir destas variáveis, todas obrigatórias:

| Variável | Finalidade |
|---|---|
| `KNOWLEDGE_ROOT` | Diretório da base documental |
| `KNOWLEDGE_CHUNK_SIZE` | Tamanho dos chunks |
| `KNOWLEDGE_CHUNK_OVERLAP` | Sobreposição entre chunks |
| `KNOWLEDGE_RETRIEVAL_LIMIT` | `limit` |
| `KNOWLEDGE_MAX_CONTENT_LENGTH` | `max_content_length` |
| `KNOWLEDGE_MAX_SOURCES_LENGTH` | `max_sources_length` |
| `KNOWLEDGE_MODE` | Nome de um dos dois modos: `STRICT_GROUNDED` ou `CONVERSATIONAL_WITH_NOTICE` |

Não há valores padrão. Variável ausente ou inválida e `chunk_size > max_content_length` interrompem a composição. A ingestão e a construção do índice ocorrem nessa composição, durante o bootstrap, nunca por requisição (ADR-030).

A ativação é explícita: Knowledge fica desabilitado quando sua composição não é solicitada, e o AIEngine recebe None para Retriever e política.

### Falhas

KnowledgeRetrievalError é capturada especificamente e convertida em ControlledFailureResult com code `knowledge.retrieval_failed`. Exceções inesperadas do Retriever ou provider propagam-se.

## Relação com ADR-009

A decisão é pragmática para o MVP. Knowledge é uma capacidade de recuperação consumida pelo AIEngine, não um Executor separado nem uma estratégia nova selecionada pelo Decision Engine. A arquitetura reconhece que uma futura busca documental capaz de responder deterministicamente sem IA poderá exigir revisão da seleção de estratégias e alinhamento mais forte com ADR-009.

## Alternativas consideradas

- Orchestrator coordenar retrieval: rejeitada por aumentar o conhecimento do fluxo central.
- PipelineStep dedicado: rejeitada porque Pipeline não recebe Request e Context não deve transportar documentos.
- Tool Engine: rejeitada por representar semântica de execução de capacidade, não enriquecimento documental para geração.
- Modo e limites como parâmetros separados do AIEngine: rejeitada por permitir combinações incompletas.
- Código de falha próprio para mensagem sem representação em UTF-8: rejeitada; `ai_unsupported_content` já representa conteúdo que o AIEngine não processa.
- Variável de ambiente para ativar Knowledge: rejeitada por divergir da composição explícita já usada pela memória.
- AIEngine consumir porta de recuperação: adotada para o MVP, com consciência de que sua responsabilidade passa a incluir recuperação.

## Consequências

- A integração é local e testável.
- O AIEngine passa a depender de duas portas do Core: IKnowledgeRetriever e IAIProvider.
- A Composition Root injeta explicitamente a implementação e a política, ou None para ambas.
- Sem Knowledge, texto sem representação em UTF-8 continua causando exceção no Adapter OpenAI ([S5-09](../sprints/sprint-05-memory-provider.md#s5-09)).
- A separação entre Knowledge e Memory permanece.
- Uma futura mudança para busca determinística anterior ao AIEngine exigirá ADR própria.

## Decisões relacionadas

- ADR-009 — IA como último recurso.
- ADR-018 — Identificação de intenção no Decision Engine.
- ADR-021 — Propriedade dos contratos do AI Provider.
- ADR-024 — Execução assíncrona do Core.
- ADR-025 — Interpretação de respostas e falhas do AI Provider.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
- ADR-032 — Segurança e rastreabilidade de evidências RAG.
- ADR-033 — Estratégia de recuperação textual.
