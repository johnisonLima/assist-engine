# Sprint 6 — RAG

- **Fase:** 4 — Conhecimento
- **Estado:** Concluída
- **Conclusão registrada em:** 2026-12-31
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

A evidência de cada critério está no [checklist de encerramento](#checklist-de-encerramento).

- [x] Knowledge permanece independente de Memory e da infraestrutura.
- [x] Core depende somente de contratos; infraestrutura implementa o Retriever.
- [x] Ingestão TXT/MD UTF-8 estrita, segura e fail-fast.
- [x] Base vazia, arquivo vazio, duplicidade, path traversal e symlink externo têm comportamento definido e testado.
- [x] Índice e evidências são imutáveis no caminho de leitura.
- [x] Busca, limites e tie-breaker são determinísticos.
- [x] Conteúdo não textual é rejeitado antes da consulta.
- [x] Ausência de evidências segue exatamente o modo configurado.
- [x] Falha operacional conhecida gera knowledge.retrieval_failed; inesperadas propagam.
- [x] SYSTEM obedece cardinalidade e posição; adapters mapeiam explicitamente.
- [x] Evidências, título e origem são tratados como dados não confiáveis.
- [x] Fontes aparecem somente para resultados funcionais com evidências.
- [x] Nenhum conteúdo documental ou consulta é registrado nos logs.
- [x] knowledge_retriever=None mantém projeção atual sem SYSTEM nem fontes.
- [x] test_whole_history_is_sent permanece válido, sem corte de memory_entries.
- [x] Testes passam em Python 3.10.
- [x] Revisão independente e checklist final concluídos.

## Decisões arquiteturais

- [ADR-021](../adr/ADR-021-ai-provider-contract-ownership.md) — atualizar com SYSTEM.
- [ADR-028](../adr/ADR-028-knowledge-retrieval-contracts.md) — contrato e fronteira Knowledge.
- [ADR-029](../adr/ADR-029-knowledge-integration-in-ai-engine.md) — integração no AIEngine.
- [ADR-030](../adr/ADR-030-knowledge-index-lifecycle.md) — ingestão e ciclo de vida.
- [ADR-031](../adr/ADR-031-rag-evidence-policy.md) — política de evidências.
- [ADR-032](../adr/ADR-032-rag-security-and-traceability.md) — segurança e rastreabilidade.
- [ADR-033](../adr/ADR-033-textual-retrieval-strategy.md) — estratégia de recuperação textual.

## Registro de execução

Esta seção registra as etapas na ordem em que ocorreram. O resultado final está em [Encerramento](#encerramento).

| Parte | Missões | Estado | Registro |
|---|---|---|---|
| 1 — Contratos Knowledge e papel SYSTEM | 1 e 2 | Encerrada e aprovada | [Relatório da Parte 1](../reports/sprint-6/part-1-implementation-report.md) |
| 2 — Ingestão documental e chunking | 3, exceto a construção do índice | Encerrada e aprovada | [Relatório da Parte 2](../reports/sprint-6/part-2-implementation-report.md) |
| 3 — Índice e Knowledge Retriever | 3, construção do índice, e 4 | Encerrada; aprovada tecnicamente | [Relatório da formalização](../reports/sprint-6/part-3-architectural-formalization-report.md) e [relatório da implementação](../reports/sprint-6/part-3-implementation-report.md) |
| 4 — Integração ao AIEngine | 5, 6 e 7, e as validações da 8 relativas à integração | Encerrada e aprovada | [Relatório da formalização](../reports/sprint-6/part-4-architectural-formalization-report.md) e [relatório da implementação](../reports/sprint-6/part-4-implementation-report.md) |

As nove missões estão concluídas. A missão 9, de revisão e checklist, está registrada em [Encerramento](#encerramento).

A revisão da Parte 1 tornou `chunk_id` único em cada `KnowledgeRetrievalResult` (ADR-028) e adiou para a Parte 4, de integração ao AIEngine, a decisão sobre como tratar uma consulta sem representação em UTF-8.

A preparação da Parte 2 consolidou onze decisões de ingestão e chunking, registradas na ADR-030 antes do código. Entre elas, a ingestão é suportada somente em Linux e rejeita qualquer link simbólico visível abaixo da raiz, não apenas os externos.

A Parte 2 foi encerrada em 2026-12-31, após revisão técnica independente favorável, sem defeitos bloqueadores identificados. Em Python 3.10.12 e em 3.12.3, a suíte completa teve 974 testes aprovados, nenhum reprovado e 1 ignorado, o opcional com chamada real à OpenAI, que não foi executado. Os 100 testes novos de Knowledge foram aprovados nas duas versões.

Permanecem abertas as [limitações](../reports/sprint-6/part-2-implementation-report.md#7-limitações) e [pendências](../reports/sprint-6/part-2-implementation-report.md#8-pendências) da Parte 2, inclusive a chamada real à OpenAI com o papel SYSTEM ([S5-03](sprint-05-memory-provider.md#s5-03)).

A preparação da Parte 3 aprovou doze decisões, registradas antes do código na ADR-033, com ajustes nas ADRs 028, 030 e 032. Uma delas trata da divisão do trabalho: a ligação ao Composition Root e a validação de `chunk_size <= max_content_length`, antes previstas para a Parte 3 no relatório da Parte 2, passam para a Parte 4, quando a composição conhecerá os dois valores.

A preparação da Parte 4 aprovou sete decisões, registradas antes do código nas ADRs 029, 031 e 032: mensagem sem representação em UTF-8, `KnowledgePolicy`, configuração, ordem das mensagens e escaping, formato das fontes, fontes na memória e textos fixos. As regras complementares de separação por linha em branco e contagem da linha renderizada completa foram incorporadas à ADR-031 no commit `6549598`. A revisão independente confirmou a consistência arquitetural e recomendou ajustes documentais pontuais, agora registrados no [relatório da formalização](../reports/sprint-6/part-4-architectural-formalization-report.md#8-revisão-independente-e-pontos-resolvidos).

Uma revisão final da formalização, sobre o commit `1484b80`, resultou no parecer APROVADA COM AJUSTES, sem bloqueadores. Os cinco ajustes documentais identificados foram aplicados ([registro](../reports/sprint-6/part-4-architectural-formalization-report.md#10-revisão-final-e-ajustes)).

Em 2026-12-31, o responsável pelo projeto autorizou a implementação da Parte 4. O AI Engine passou a consultar o Retriever antes da geração, com os dois modos de ausência de evidências, escaping, fontes e tratamento de falhas, e `compose_knowledge` passou a construir a base no bootstrap. Em Python 3.10.12 e em 3.12.3, a suíte completa teve 1249 testes aprovados, nenhum reprovado e 1 ignorado, o opcional com chamada real à OpenAI. A implementação foi publicada no commit `cb46681`.

## Encerramento

### Resultado alcançado

O Assist Engine responde utilizando conhecimento externo: lê documentos TXT e Markdown, constrói um índice em memória, recupera trechos de forma determinística e os entrega ao AI Engine, que acrescenta as fontes consultadas à resposta. Sem evidências, aplica o modo configurado. Sem Knowledge, o comportamento anterior é preservado.

O fluxo foi validado com documentos reais e provider de IA simulado. A resposta de um modelo real não foi verificada ([S5-03](sprint-05-memory-provider.md#s5-03)).

### Testes

| Etapa | Aprovados | Reprovados | Ignorados |
|---|---|---|---|
| Antes da Sprint | 775 | 0 | 1 |
| Parte 1 | 874 | 0 | 1 |
| Parte 2 | 974 | 0 | 1 |
| Parte 3 | 1076 | 0 | 1 |
| Parte 4 | 1249 | 0 | 1 |

Os resultados são iguais em Python 3.10.12 e em 3.12.3. O teste ignorado é a chamada real à OpenAI. Os testes também foram verificados com defeitos injetados em cada parte; os números estão nos relatórios.

Na auditoria final, a suíte completa não foi repetida. Os registros da última execução são posteriores a todos os arquivos de código e teste do commit `cb46681`, e a coleta atual encontra os mesmos 1250 testes nas duas versões.

### Revisões

- **Arquitetura:** duas revisões independentes, registradas na [consolidação](../reports/sprint-6/architectural-consolidation.md#19-revisões-independentes).
- **Partes 1 a 3:** revisões independentes, registradas nos respectivos relatórios; os ajustes pedidos foram aplicados.
- **Parte 4:** parecer técnico independente favorável, conforme informado pelo responsável pelo projeto. O texto do parecer não está no repositório.
- **Auditoria final:** feita em 2026-12-31 sobre o commit `cb46681`, pelo mesmo agente que implementou a Sprint. Por isso, complementa a revisão independente, mas não a substitui. Não encontrou defeito de código nem divergência entre a implementação e as ADRs 021 e 028 a 033; os achados foram somente registros documentais desatualizados, já corrigidos.

### Checklist de encerramento

Todos os critérios foram avaliados sobre o commit `cb46681`. Os caminhos de teste são relativos a `system/tests/`.

| # | Critério | Estado | Evidência |
|---|---|---|---|
| 1 | Knowledge independente de Memory e da infraestrutura | Aprovado | `core/knowledge/` importa somente a biblioteca padrão; `test_knowledge_contracts_do_not_import_other_core_layers` e `test_ingestion_depends_only_on_the_knowledge_contracts` (ADR-028) |
| 2 | Core depende somente de contratos | Aprovado | `core/test_core_isolation.py`; `InMemoryKnowledgeRetriever` implementa a porta (ADRs 028 e 029) |
| 3 | Ingestão TXT/MD em UTF-8 estrito, segura e fail-fast | Aprovado | `document_loader.py`; `infrastructure/knowledge/test_document_loader.py` e `test_ingestion.py` (ADR-030) |
| 4 | Base vazia, arquivo vazio, duplicidade, path traversal e link simbólico | Aprovado | `test_base_without_documents_is_rejected`, `test_one_invalid_document_rejects_the_whole_base`, `test_document_id_is_normalized_and_must_be_unique`, `test_every_visible_link_is_rejected` e os testes de troca por link. A leitura percorre somente itens listados abaixo da raiz, sem receber caminhos externos |
| 5 | Índice e evidências imutáveis | Aprovado | `test_index_is_immutable`, `test_models_are_immutable` e `test_concurrent_reads_return_the_same_results` |
| 6 | Busca, limites e desempate determinísticos | Aprovado | `test_knowledge_index.py`, `test_in_memory_retriever.py` e `test_chunking.py`; as 280 palavras comuns do código são iguais às da ADR-033 |
| 7 | Conteúdo não textual rejeitado antes da consulta | Aprovado | `test_unsupported_message_reaches_neither_retriever_nor_provider`, também para texto sem representação em UTF-8 (ADR-029) |
| 8 | Ausência de evidências segue o modo configurado | Aprovado | `test_strict_mode_without_evidences_does_not_call_the_provider`, `test_conversational_mode_without_evidences_adds_the_notice` e `test_modes_without_evidences` (ADR-031) |
| 9 | `knowledge.retrieval_failed` para falha conhecida; inesperadas se propagam | Aprovado | `test_known_retrieval_failure_is_controlled` e `test_unexpected_retrieval_errors_propagate` |
| 10 | SYSTEM: cardinalidade, posição e mapeamento | Aprovado | `test_request_rejects_invalid_system_messages`, `test_every_contract_role_is_mapped_explicitly` e `test_unknown_role_fails_before_the_external_call` (ADR-021) |
| 11 | Evidências, título e origem como dados não confiáveis | Aprovado | `test_external_text_cannot_forge_the_delimiters`, `test_escaping_is_applied_in_a_single_pass` e `test_messages_with_evidences` (ADR-032) |
| 12 | Fontes somente em resultados funcionais com evidências | Aprovado | `test_failed_generation_receives_neither_notice_nor_sources`, `test_sources_follow_the_answer_once_per_document_in_order` e os testes de orçamento |
| 13 | Nenhum conteúdo ou consulta nos logs | Aprovado | `test_nothing_sensitive_reaches_the_logs`, `test_representation_and_log_expose_only_quantities` e `test_nothing_fits_is_an_empty_result_with_a_safe_warning`. Os logs do SDK da OpenAI 3.77.0 foram verificados manualmente em `DEBUG`, com transporte simulado |
| 14 | Sem Retriever, projeção sem SYSTEM nem fontes | Aprovado | `test_without_knowledge_the_projection_and_the_answer_are_unchanged` e `test_without_knowledge_the_flow_is_unchanged` |
| 15 | `test_whole_history_is_sent` válido, sem corte do histórico | Aprovado | Arquivo do teste idêntico ao da branch `main`; executado novamente na auditoria |
| 16 | Testes passam em Python 3.10 | Aprovado | 1249 aprovados em 3.10.12; `requires-python` continua `>=3.10` |
| 17 | Revisão independente e checklist final | Aprovado | Revisões descritas acima e este checklist. A revisão independente da Parte 4 é atestada pelo responsável pelo projeto |

Domínio, Memory, Orchestrator, Decision Engine, Pipeline, Tools, `Result`, `Response` e `pyproject.toml` são idênticos aos da branch `main`, anterior à Sprint. Não há execução concorrente em `system/src/`: consulta e geração são sequenciais.

### Limitações e pendências

Nenhuma bloqueia o encerramento.

| Item | Classificação | Motivo |
|---|---|---|
| Chamada real à OpenAI com SYSTEM e evidências ([S5-03](sprint-05-memory-provider.md#s5-03)) | Pendente fora do escopo | Nenhum critério da Sprint a exige; é prioridade alta antes de produção |
| Histórico integral, sem controle da capacidade do modelo ([S5-01](sprint-05-memory-provider.md#s5-01)) | Pendente fora do escopo | Exige decisão arquitetural; as evidências e as fontes aumentam a requisição |
| Texto sem representação em UTF-8 fora da integração ([S5-09](sprint-05-memory-provider.md#s5-09)) | Pendente fora do escopo | Anterior à Sprint; alcance definido na ADR-032 |
| Verificação automatizada dos logs do SDK da OpenAI ([S5-14](sprint-05-memory-provider.md#s5-14)) | Pendente fora do escopo | Verificação manual refeita nesta auditoria |
| Ausência de canal de entrada ([S5-10](sprint-05-memory-provider.md#s5-10)) | Pendente fora do escopo | O fluxo só é executado em testes; canais pertencem a Sprints futuras |
| Fontes gravadas no histórico: crescimento e retorno ao modelo sem escaping | Limitação aceita | ADR-032, com risco residual registrado |
| Consulta somente com a mensagem atual | Limitação aceita | ADR-029; perguntas de acompanhamento podem não encontrar evidências |
| Busca lexical, sem sinônimos nem flexões | Limitação aceita | ADR-033 |
| Ingestão somente em Linux e sem atualização durante a execução | Limitação aceita | ADR-030 |
| Base inteira em memória, sem limite de tamanho, e busca no event loop | Limitação aceita | Relatórios das [Partes 2](../reports/sprint-6/part-2-implementation-report.md#7-limitações) e [3](../reports/sprint-6/part-3-implementation-report.md#10-limitações) |
| Instruções maliciosas em documentos ainda podem influenciar o texto gerado | Limitação aceita | ADR-032; exige nova revisão antes de habilitar tool calling |
| Tratamento da consulta sem representação em UTF-8, adiado na Parte 1 | Resolvido | ADR-029, na Parte 4 |
| Validação de `chunk_size <= max_content_length`, adiada na Parte 3 | Resolvido | `compose_knowledge`, na Parte 4 |

### Parecer

**Aprovada com pendências não bloqueadoras.** Os 17 critérios de aceitação estão atendidos, e a Sprint 6 está concluída.
