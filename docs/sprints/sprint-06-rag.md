# Sprint 6 — RAG

- **Fase:** 4 — Conhecimento
- **Estado:** Em andamento
- **Pergunta orientadora:** O Assist Engine consegue responder utilizando conhecimento externo?
- **Objetivo:** Introduzir recuperação determinística de documentos externos e disponibilizar evidências rastreáveis ao AI Engine para fundamentar respostas, sem misturar Knowledge à memória conversacional nem acoplar o Core à infraestrutura documental.

## Escopo

### Incluído
- Contratos Knowledge no Core e fronteiras de dependência.
- Ingestão local TXT/MD com UTF-8 estrito.
- Chunking e índice textual determinístico em memória.
- Índice construído no bootstrap, imutável durante atendimento.
- Retriever assíncrono somente leitura.
- Integração sequencial retrieval → generation no AIEngine.
- SYSTEM no contrato AI Provider, sem alterar MessageRole/MemoryEntry.
- Política explícita de ausência de evidências em dois modos.
- Fontes rastreáveis na resposta.
- Validação, segurança, logging e configuração explícita.
- Testes de contrato, infraestrutura, integração, isolamento e regressão.

### Fora do escopo
Embeddings, vetores, busca semântica, PDF/OCR, imagens, ingestão em runtime, administração remota, ACL, query rewriting com LLM, sumarização/corte de histórico, tool calling e alteração de Result/Response para dados estruturados de fontes.

## Missões

1. Consolidar contratos e fronteira Knowledge: IKnowledgeRetriever, KnowledgeRetrievalRequest, KnowledgeEvidence e KnowledgeRetrievalResult.
2. Evoluir AI Provider Contracts com SYSTEM e corrigir mapeamento explícito nos adapters.
3. Implementar ingestão documental, validação de caminhos, chunking, identidade determinística e construção fail-fast do índice.
4. Implementar busca textual determinística e limites de recuperação.
5. Integrar Knowledge ao AIEngine sem regressão quando o Retriever for None.
6. Implementar os modos STRICT_GROUNDED e CONVERSATIONAL_WITH_NOTICE e o tratamento de KnowledgeRetrievalError.
7. Implementar escaping, fontes consultadas e logging seguro.
8. Validar isolamento, concorrência do índice, integração com memória e compatibilidade Python 3.10.
9. Realizar revisão independente da implementação, corrigir achados e executar checklist de encerramento.

## Entrega esperada

Primeira resposta funcional que utiliza evidências recuperadas de documentos TXT/MD, preservando a origem consultada e o comportamento explícito para ausência de evidências.

## Critérios de aceitação

- [ ] Knowledge permanece independente de Memory e da infraestrutura.
- [ ] Core depende somente de contratos; infraestrutura implementa o Retriever.
- [ ] Ingestão TXT/MD UTF-8 estrita, segura e fail-fast.
- [ ] Base vazia, arquivo vazio, duplicidade, path traversal e symlink externo têm comportamento definido e testado.
- [ ] Índice e evidências são imutáveis no caminho de leitura.
- [ ] Busca, limites e tie-breaker são determinísticos.
- [ ] Conteúdo não textual é rejeitado antes da consulta.
- [ ] Ausência de evidências segue exatamente o modo configurado.
- [ ] Falha operacional conhecida gera knowledge.retrieval_failed; inesperadas propagam.
- [ ] SYSTEM obedece cardinalidade e posição; adapters mapeiam explicitamente.
- [ ] Evidências, título e origem são tratados como dados não confiáveis.
- [ ] Fontes aparecem somente para resultados funcionais com evidências.
- [ ] Nenhum conteúdo documental ou consulta é registrado nos logs.
- [ ] knowledge_retriever=None mantém projeção atual sem SYSTEM nem fontes.
- [ ] test_whole_history_is_sent permanece válido, sem corte de memory_entries.
- [ ] Testes passam em Python 3.10.
- [ ] Revisão independente e checklist final concluídos.

## Decisões arquiteturais

- [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md) — atualizar com SYSTEM.
- [ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md) — contrato e fronteira Knowledge.
- [ADR-029](../adr/ADR-029-knowledge-integration-in-ai-engine.md) — integração no AIEngine.
- [ADR-030](../adr/ADR-030-knowledge-index-lifecycle.md) — ingestão e ciclo de vida.
- [ADR-031](../adr/ADR-031-rag-evidence-policy.md) — política de evidências.
- [ADR-032](../adr/ADR-032-rag-security-and-traceability.md) — segurança e rastreabilidade.
- [ADR-033](../adr/ADR-033-textual-retrieval-strategy.md) — estratégia de recuperação textual.

## Registro de execução

As etapas, resultados reais, testes, revisões, pendências e checklist de encerramento serão registrados aqui durante a implementação. O estado Em andamento não significa que RAG esteja implementado.

| Parte | Missões | Estado | Registro |
|---|---|---|---|
| 1 — Contratos Knowledge e papel SYSTEM | 1 e 2 | Encerrada e aprovada | [Relatório da Parte 1](../reports/sprint-6/part-1-implementation-report.md) |
| 2 — Ingestão documental e chunking | 3, exceto a construção do índice | Encerrada e aprovada | [Relatório da Parte 2](../reports/sprint-6/part-2-implementation-report.md) |
| 3 — Índice e Knowledge Retriever | 3, construção do índice, e 4 | Implementada e aprovada tecnicamente | [Relatório da formalização](../reports/sprint-6/part-3-architectural-formalization-report.md) e [relatório da implementação](../reports/sprint-6/part-3-implementation-report.md) |
| 4 — Integração ao AIEngine | 5, 6 e 7, e as validações da 8 relativas à integração | Implementada; aguardando revisão independente e aprovação formal | [Relatório da formalização](../reports/sprint-6/part-4-architectural-formalization-report.md) e [relatório da implementação](../reports/sprint-6/part-4-implementation-report.md) |

As missões 1 a 8 estão implementadas. A missão 9, de revisão independente da implementação, está pendente. A Sprint continua aberta, e seus critérios de aceitação permanecem desmarcados até a revisão.

A revisão da Parte 1 tornou `chunk_id` único em cada `KnowledgeRetrievalResult` (ADR-028) e adiou para a Parte 4, de integração ao AIEngine, a decisão sobre como tratar uma consulta sem representação em UTF-8.

A preparação da Parte 2 consolidou onze decisões de ingestão e chunking, registradas na ADR-030 antes do código. Entre elas, a ingestão é suportada somente em Linux e rejeita qualquer link simbólico visível abaixo da raiz, não apenas os externos.

A Parte 2 foi encerrada em 2026-12-31, após revisão técnica independente favorável, sem defeitos bloqueadores identificados. Em Python 3.10.12 e em 3.12.3, a suíte completa teve 974 testes aprovados, nenhum reprovado e 1 ignorado, o opcional com chamada real à OpenAI, que não foi executado. Os 100 testes novos de Knowledge foram aprovados nas duas versões.

Permanecem abertas as [limitações](../reports/sprint-6/part-2-implementation-report.md#7-limitações) e [pendências](../reports/sprint-6/part-2-implementation-report.md#8-pendências) da Parte 2, inclusive a chamada real à OpenAI com o papel SYSTEM ([S5-03](sprint-05-memory-provider.md#s5-03)).

A preparação da Parte 3 aprovou doze decisões, registradas antes do código na ADR-033, com ajustes nas ADRs 028, 030 e 032. Uma delas trata da divisão do trabalho: a ligação ao Composition Root e a validação de `chunk_size <= max_content_length`, antes previstas para a Parte 3 no relatório da Parte 2, passam para a Parte 4, quando a composição conhecerá os dois valores.

A preparação da Parte 4 aprovou sete decisões, registradas antes do código nas ADRs 029, 031 e 032: mensagem sem representação em UTF-8, `KnowledgePolicy`, configuração, ordem das mensagens e escaping, formato das fontes, fontes na memória e textos fixos. As regras complementares de separação por linha em branco e contagem da linha renderizada completa foram incorporadas à ADR-031 no commit `6549598`. A revisão independente confirmou a consistência arquitetural e recomendou ajustes documentais pontuais, agora registrados no [relatório da formalização](../reports/sprint-6/part-4-architectural-formalization-report.md#8-revisão-independente-e-pontos-resolvidos).

Uma revisão final da formalização, sobre o commit `1484b80`, resultou no parecer APROVADA COM AJUSTES, sem bloqueadores. Os cinco ajustes documentais identificados foram aplicados ([registro](../reports/sprint-6/part-4-architectural-formalization-report.md#10-revisão-final-e-ajustes)).

Em 2026-12-31, o responsável pelo projeto autorizou a implementação da Parte 4. O AI Engine passou a consultar o Retriever antes da geração, com os dois modos de ausência de evidências, escaping, fontes e tratamento de falhas, e `compose_knowledge` passou a construir a base no bootstrap. Em Python 3.10.12 e em 3.12.3, a suíte completa teve 1249 testes aprovados, nenhum reprovado e 1 ignorado, o opcional com chamada real à OpenAI. A aprovação técnica da Parte 4 e o encerramento da Sprint são etapas distintas, e nenhuma delas ocorreu.
