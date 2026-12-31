# ADR-032 — Segurança e Rastreabilidade de Evidências RAG

**Status:** Aceita  
**Data:** 2026-12-30  
**Atualização:** 2026-12-31 — logs do índice e da recuperação detalhados antes da Parte 3 da Sprint 6

## Contexto

Documentos externos podem conter instruções maliciosas, títulos manipulados, caminhos sensíveis ou conteúdo que tente encerrar delimitadores de prompt. As evidências também precisam permitir ao usuário identificar quais documentos foram consultados, sem prometer que confirmam a resposta.

## Decisão

Todo conteúdo proveniente de documentos — content, title e source — é dado não confiável. Nunca deve ser inserido em mensagem SYSTEM. Deve ser apresentado em conteúdo USER delimitado por mecanismo de escaping determinístico, aplicado a todos os campos externos, não apenas ao texto do chunk.

O mecanismo de escaping precisa impedir que conteúdo externo feche ou falsifique os delimitadores do bloco de evidências e ser coberto por testes para content, title e source. Validar UTF-8 estrito durante ingestão e consulta; surrogates inválidos não podem alcançar o Adapter de provider.

Quando existirem evidências e geração funcional, AIEngine adiciona seção determinística **“Fontes consultadas (trechos recuperados):”**, deduplicada por document_id, com comprimento máximo configurado. Não usar rótulos como “fontes que comprovam” ou “fontes que confirmam”. Omitir a seção quando não há evidências e nunca anexá-la a ControlledFailureResult.

Logs de recuperação e ingestão não incluem consulta, conteúdo, título, caminho absoluto ou str(exc). Não usar logger.exception em pontos onde traceback ou exceção possam expor esses dados. Registrar apenas código, tipo de exceção, causa tipada, contagens seguras e interaction_id quando disponível, inclusive em DEBUG.

Logs do índice e do Retriever:
- na construção do índice, um registro INFO com a quantidade de trechos e de termos indexados;
- na recuperação, um registro WARNING quando existem correspondências, mas nenhuma evidência cabe no orçamento, somente com quantidades e o valor do orçamento;
- sem correspondências, esse WARNING não é emitido.

Nenhum deles inclui consulta, termos, conteúdo, título, source, identificadores ou caminho.

A ausência atual de tool calling limita a injeção a influência sobre resposta textual. Antes de habilitar tool calling, realizar revisão específica de prompt injection e autorização de ações.

## Consequências

- Evidências permanecem dados, não instruções confiáveis.
- A origem é rastreável sem afirmar validade ou causalidade.
- Logs são úteis para diagnóstico sem incluir conteúdo documental ou dados sensíveis.
- O sistema ainda não oferece garantia de verdade factual; a qualidade depende da recuperação e do modelo.

## Decisões relacionadas

- ADR-021 — Propriedade dos contratos do AI Provider.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
- ADR-033 — Estratégia de recuperação textual.
