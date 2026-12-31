# ADR-028 — Contrato e Fronteira da Capacidade Knowledge

**Status:** Aceita  
**Data:** 2026-12-30  
**Atualização:** 2026-12-31 — significado do resultado vazio ampliado antes da Parte 3 da Sprint 6

## Contexto

A memória conversacional (ADRs 005, 012, 019 e 027) representa turnos de uma conversa. Recuperação de documentos externos exige uma capacidade separada, sem reutilizar o Provider de memória nem introduzir detalhes de infraestrutura no Core. A Sprint 6 precisa de uma fronteira de leitura para recuperar evidências documentais.

## Decisão

Criar a capacidade Knowledge com contratos mínimos em `core/knowledge/` e implementações em `infrastructure/knowledge/`.

A porta do Core será assíncrona e somente leitura:

```python
async def retrieve(
    request: KnowledgeRetrievalRequest,
) -> KnowledgeRetrievalResult:
    ...
```

Os modelos do Core serão:
- `KnowledgeRetrievalRequest`: consulta textual, limite de evidências e orçamento de conteúdo;
- `KnowledgeEvidence`: chunk_id, document_id, title, source, content e position;
- `KnowledgeRetrievalResult`: tupla imutável de evidências.

Todos os modelos serão imutáveis e validarão tipos e invariantes. Campos inteiros positivos rejeitam bool. Textos obrigatórios devem ser strings não vazias após strip. position é inteiro não negativo. O resultado normaliza evidences para tuple e valida cada item. Evidências do mesmo document_id em um resultado devem concordar em title e source.

Cada chunk_id aparece no máximo uma vez em um mesmo KnowledgeRetrievalResult; um resultado com chunk_id repetido é inválido e rejeitado na construção. A regra evita que a mesma identidade de trecho seja duplicada no conjunto retornado. A ordem das evidências é preservada.

Não haverá KnowledgeDocument no Core no MVP. Um modelo documental usado pela ingestão pertence à infraestrutura.

O contrato não expõe tecnologia de índice, SQL, termos de busca, caminhos de arquivos ou mecanismo de ranking. Falha operacional conhecida é representada por KnowledgeRetrievalError.

Um resultado vazio significa que não há nenhuma evidência selecionável dentro dos limites da requisição, e não é erro. Isso pode ocorrer em duas situações:
- nenhuma correspondência foi encontrada;
- há correspondências, mas nenhuma evidência cabe no orçamento (ADR-030).

O contrato não distingue as duas situações para o consumidor nem tem campo para isso. A validação de limites na composição, definida na ADR-030, impede a segunda na aplicação oficial.

## Alternativas consideradas

1. Reutilizar IMemoryProvider — rejeitada, pois mistura histórico conversacional e documentos externos.
2. Implementar RAG no Tool Engine — rejeitada, pois retrieval de conhecimento para geração não é execução de Tool.
3. Introduzir documentos completos e indexador no Core — rejeitada no MVP, pois não há consumidor ou porta de indexação no Core.
4. Porta mínima de recuperação com evidências tipadas — adotada por manter a abstração pequena e permitir adaptação da infraestrutura.

## Consequências

- Knowledge e Memory evoluem independentemente.
- O Core depende de contrato e modelos, não da tecnologia de indexação.
- A infraestrutura pode alterar o mecanismo de busca sem mudar os consumidores.
- A ausência de evidências fica distinta de falha operacional.

## Decisões relacionadas

- ADR-002 — Arquitetura Hexagonal.
- ADR-005 — Abstração de Provedores de Memória.
- ADR-007 — Core agnóstico a domínios de negócio.
- ADR-012 — Contexto como contexto de execução.
- ADR-019 — Recuperação de memória como PipelineStep.
- ADR-027 — Memória Conversacional.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-033 — Estratégia de recuperação textual.
