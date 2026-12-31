# ADR-031 — Política de Evidências e Ausência de Resultados

**Status:** Aceita  
**Data:** 2026-12-30

## Contexto

Uma busca vazia pode representar uma saudação, uma conversa geral, uma pergunta documental fora do vocabulário lexical do documento ou informação ausente da base. O LLM não conhece o escopo do corpus quando recebe zero evidências e não pode decidir essa fronteira de forma confiável apenas por instrução.

É necessário distinguir ausência legítima de evidências de falha operacional.

## Decisão

A composição seleciona explicitamente um dos dois modos definidos por Enum simples:

### STRICT_GROUNDED

Quando `KnowledgeRetrievalResult.evidences` está vazio:
- não chamar IAIProvider;
- retornar SuccessResult com mensagem determinística informando que não foram encontradas informações na base documental;
- não produzir resposta factual a partir do conhecimento paramétrico do modelo.

### CONVERSATIONAL_WITH_NOTICE

Quando evidências estão vazias:
- chamar IAIProvider normalmente;
- incluir instrução SYSTEM restritiva informando que nenhuma evidência documental foi recuperada;
- acrescentar ao conteúdo funcional final um aviso determinístico gerado pelo código: a resposta não foi fundamentada na base documental.

O aviso é aplicado inclusive a saudações e conversas gerais. Não há classificador heurístico para removê-lo. O modo conversacional permite continuidade, mas não garante a correção factual do texto gerado.

Quando há evidências, o AIEngine inclui-as como conteúdo não confiável em mensagens USER, nunca em SYSTEM. A pergunta original permanece identificável e separada do histórico anterior.

Falha operacional conhecida de recuperação gera `ControlledFailureResult(code="knowledge.retrieval_failed")`. Somente KnowledgeRetrievalError é capturada. Exceções inesperadas propagam-se. Ausência de resultados não é convertida em falha.

A seção determinística **“Fontes consultadas (trechos recuperados):”** é adicionada somente quando há evidências e o resultado da geração é funcional. Fontes são deduplicadas por document_id, limitadas em tamanho e não afirmam que os documentos confirmam a resposta. Nunca anexar fontes a ControlledFailureResult.

## Consequências

- A decisão de produto é explícita e testável offline.
- STRICT_GROUNDED sacrifica conversação geral quando a base não encontra correspondência.
- CONVERSATIONAL_WITH_NOTICE preserva conversação, mas exibe aviso mesmo em interações gerais sem match lexical.
- A busca textual possui recall lexical limitado; sinônimos e follow-ups podem retornar vazio.
- Não há garantia de que o modelo respeite instruções sobre evidências; o aviso determinístico apenas deixa explícita a ausência de fundamentação documental.

## Decisões relacionadas

- ADR-025 — Interpretação de respostas e falhas do AI Provider.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
