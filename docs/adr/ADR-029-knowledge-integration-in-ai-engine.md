# ADR-029 — Integração de Knowledge no AIEngine

**Status:** Aceita  
**Data:** 2026-12-30

## Contexto

O RAG do MVP precisa recuperar evidências antes de gerar uma resposta. As alternativas que alteram Orchestrator, Pipeline ou Decision Engine aumentam o impacto e confundem recuperação documental com seleção de estratégia. O AIEngine já prepara a requisição ao provider e pode coordenar a sequência no MVP.

## Decisão

O AIEngine recebe `IKnowledgeRetriever | None`, com default `None`, além do provider de IA. Quando None, mantém exatamente a projeção atual: histórico conversacional seguido da mensagem atual, sem SYSTEM e sem seção de fontes.

Quando habilitado, AIEngine:
1. rejeita conteúdo não textual antes de consultar Knowledge;
2. consulta IKnowledgeRetriever usando somente o conteúdo textual da mensagem atual;
3. trata ausência de evidências conforme ADR-031;
4. prepara instruções e evidências para o provider;
5. aguarda a geração;
6. anexa fontes somente a resultado funcional válido.

A recuperação e a geração são assíncronas e sequenciais. AIEngine não chama Memory Provider, não altera Context, não corta memory_entries e não depende de implementação concreta. Orchestrator, Pipeline, Decision Engine, Result e Response permanecem inalterados.

A escolha de consultar Knowledge quando habilitado não cria classificador heurístico no AIEngine. Follow-ups que dependem exclusivamente do histórico podem não recuperar documentos no MVP; query rewriting por LLM está fora do escopo.

KnowledgeRetrievalError é capturada especificamente e convertida em ControlledFailureResult com code `knowledge.retrieval_failed`. Exceções inesperadas do Retriever ou provider propagam-se.

## Relação com ADR-009

A decisão é pragmática para o MVP. Knowledge é uma capacidade de recuperação consumida pelo AIEngine, não um Executor separado nem uma estratégia nova selecionada pelo Decision Engine. A arquitetura reconhece que uma futura busca documental capaz de responder deterministicamente sem IA poderá exigir revisão da seleção de estratégias e alinhamento mais forte com ADR-009.

## Alternativas consideradas

- Orchestrator coordenar retrieval: rejeitada por aumentar o conhecimento do fluxo central.
- PipelineStep dedicado: rejeitada porque Pipeline não recebe Request e Context não deve transportar documentos.
- Tool Engine: rejeitada por representar semântica de execução de capacidade, não enriquecimento documental para geração.
- AIEngine consumir porta de recuperação: adotada para o MVP, com consciência de que sua responsabilidade passa a incluir recuperação.

## Consequências

- A integração é local e testável.
- O AIEngine passa a depender de duas portas do Core: IKnowledgeRetriever e IAIProvider.
- A Composition Root injeta explicitamente a implementação ou None.
- A separação entre Knowledge e Memory permanece.
- Uma futura mudança para busca determinística anterior ao AIEngine exigirá ADR própria.

## Decisões relacionadas

- ADR-009 — IA como último recurso.
- ADR-018 — Identificação de intenção no Decision Engine.
- ADR-021 — Propriedade dos contratos do AI Provider.
- ADR-024 — Execução assíncrona do Core.
- ADR-025 — Interpretação de respostas e falhas do AI Provider.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
