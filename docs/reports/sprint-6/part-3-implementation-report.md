# Relatório de Implementação — Sprint 6, Parte 3

**Escopo:** índice textual em memória e Knowledge Retriever  
**Data:** 2026-12-31  
**Branch:** `feature/rag`, sobre o commit `fd6c7e3`; alterações sem commit  
**Situação:** implementada e corrigida após a revisão independente; aprovada tecnicamente, conforme informado pelo responsável pelo projeto

As seções 1 a 11 registram a implementação inicial, publicada depois no commit `187297b`. A [seção 12](#12-correção-após-a-revisão-independente) registra a correção posterior e prevalece onde houver diferença.

## 1. Objetivo e escopo

Tornar pesquisáveis os documentos ingeridos na Parte 2 e disponibilizar a recuperação pela porta `IKnowledgeRetriever`. A busca é lexical, local e determinística, sem embeddings, serviços externos ou dependências novas.

Ficaram fora a integração ao AI Engine, a ligação ao Composition Root e a validação de `chunk_size <= max_content_length`, que pertencem à Parte 4.

## 2. Arquivos

### Criados

| Arquivo | Conteúdo |
|---|---|
| `system/src/infrastructure/knowledge/text_terms.py` | Normalização, palavras comuns e `extract_terms` |
| `system/src/infrastructure/knowledge/knowledge_index.py` | `KnowledgeIndex`: validação, construção, correspondência e ordenação |
| `system/src/infrastructure/knowledge/in_memory_retriever.py` | `InMemoryKnowledgeRetriever`: limites e aviso de orçamento |
| `system/tests/infrastructure/knowledge/` | `test_text_terms.py`, `test_knowledge_index.py` e `test_in_memory_retriever.py` |
| `system/tests/integration/test_knowledge_flow.py` | Ingestão de arquivos reais, índice e recuperação |
| `docs/reports/sprint-6/part-3-implementation-report.md` | Este relatório |

### Modificados

| Arquivo | Alteração |
|---|---|
| `system/src/core/knowledge/knowledge_retriever.py` | Somente as docstrings de `KnowledgeRetrievalResult` e de `IKnowledgeRetriever.retrieve`, com o significado de resultado vazio da ADR-028 |
| `docs/architecture/07-project-structure.md` | Novos módulos e testes, e estado da Sprint |
| `docs/architecture/09-core-execution-contracts.md`, `04-components/09-ai-engine.md` e, em `04-components/12-dependencies/`, `05-dependency-matrix.md`, `09-forbidden-dependencies.md` e `06-by-component/08-ai-engine.md` | Frases que diziam não haver Retriever concreto |
| `docs/project-status.md`, `docs/sprints/README.md` e `docs/sprints/sprint-06-rag.md` | Estado da Parte 3 e resultado da suíte. Nenhum critério de aceitação foi marcado |

## 3. Decisões aplicadas

| Tema | ADR | Onde |
|---|---|---|
| Significado do resultado vazio | 028 | Docstrings do contrato e Retriever |
| Validade do índice, seleção por orçamento e desempate | 030 | Índice e Retriever |
| Logs somente com quantidades e orçamento | 032 | Índice e Retriever |
| Normalização, palavras comuns, correspondência mínima, ordenação e campo pesquisado | 033 | Termos e índice |

Nenhuma ADR foi alterada, e não foi encontrada incompatibilidade com os contratos.

## 4. Normalização e indexação

- **Normalização:** Unicode NFKD, remoção das marcas de combinação e `casefold`. Os termos são sequências de letras e dígitos.
- **Palavras comuns:** as 280 palavras estão no código, agrupadas como na ADR-033. Uma comparação direta confirmou que os dois conjuntos são iguais.
- **Índice:** mapa de cada termo para pares de posição da evidência e ocorrências. As evidências são ordenadas por `(document_id, position, chunk_id)`, e a posição nessa ordem já resolve o desempate.
- **Imutabilidade:** dataclass `frozen`, tuplas e `MappingProxyType` sobre um dicionário que não é exposto.
- **Validação:** reutiliza `KnowledgeRetrievalResult`, que rejeita tipos inválidos, `chunk_id` repetido e origem divergente. O índice acrescenta a rejeição de coleção vazia. Evidências sem termos pesquisáveis são aceitas.

## 5. Correspondência e ordenação

Uma evidência corresponde quando contém ao menos `min(2, n)` termos distintos da consulta. `n` inclui os termos ausentes da base; com `n = 0`, não há correspondência.

A ordem é: mais termos distintos, mais ocorrências e desempate da ADR-030. Todos os critérios são inteiros.

## 6. Limites

O Retriever percorre as correspondências em ordem de relevância até atingir `limit`. A evidência que não cabe no orçamento restante é ignorada inteira, e a avaliação continua. Se nenhuma couber, o resultado é vazio, sem exceção.

## 7. Falhas e logging

- O Retriever em memória não tem falha operacional conhecida e, por isso, não levanta `KnowledgeRetrievalError`. Um teste confirma que essa exceção e as inesperadas se propagam sem conversão.
- Índice vazio levanta `ValueError`; índice inconsistente, `TypeError` ou `ValueError`. As mensagens não contêm dados das evidências.

| Evento | Nível | Mensagem |
|---|---|---|
| Índice construído | INFO | `Knowledge index built: chunks=%d terms=%d` |
| Há correspondências, mas nenhuma cabe | WARNING | `Knowledge matches exceed the content budget: matches=%d max_content_length=%d` |

Não há outros logs nos novos módulos. Uma falha de logging não interrompe a execução.

## 8. Testes

Mesmos ambientes das partes anteriores, em Linux. Comando executado a partir de `system/`:

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider
```

| Execução | Python 3.10.12 | Python 3.12.3 |
|---|---|---|
| Suíte completa | 1064 aprovados, 0 reprovados, 1 ignorado | 1064 aprovados, 0 reprovados, 1 ignorado |
| Testes novos da Parte 3 | 90 aprovados | 90 aprovados |
| Contratos Knowledge, isolamento do Core e `test_ingestion.py` | 102 aprovados | 102 aprovados |

O teste ignorado é o opcional com chamada real à OpenAI, que não foi executado. Nenhum teste existente foi alterado ou removido; o total passou de 974 para 1064.

**Defeitos injetados:** 42, um por vez, em cópias temporárias. Na primeira execução, três não foram detectados: termo repetido na consulta contado para o mínimo, empate entre evidências com termos diferentes e aviso emitido em seleção parcial. Os testes foram reforçados, e os 42 passaram a ser detectados.

**Desempenho**, com textos sintéticos de cerca de 800 caracteres por evidência:

| Evidências | Construção | Consulta com termos raros | Consulta com os 5 termos mais frequentes |
|---|---|---|---|
| 1.000 | 0,08 a 0,17 s | até 0,3 ms | 1,6 a 2,4 ms |
| 10.000 | 0,8 a 1,1 s | até 0,2 ms | 19 a 20 ms |

São medidas de uma única máquina, somente para referência.

## 9. Isolamento arquitetural

- O Core continua sem importar infraestrutura; os testes existentes de isolamento passam.
- Os novos módulos importam somente a biblioteca padrão, `core.knowledge` e o próprio pacote. O teste de isolamento criado na Parte 2 já os inclui.
- `pyproject.toml` não foi alterado.
- AI Engine, Composition Root, Orchestrator, Decision Engine, Pipeline e Memory não foram alterados. `test_whole_history_is_sent` permanece igual e passa.

## 10. Limitações

- As limitações da busca lexical estão na [ADR-033](../../adr/ADR-033-textual-retrieval-strategy.md#limitações-conhecidas).
- A busca roda no event loop e o bloqueia enquanto executa. Com 10.000 evidências e termos muito frequentes, isso levou cerca de 20 ms.
- Uma palavra muito longa, cortada pelo chunking no limite do trecho, pode não ser encontrada inteira.
- Uma requisição com orçamento menor que os trechos pode retornar vazio mesmo havendo correspondência. A composição deverá impedir isso na Parte 4.
- O índice e todo o conteúdo ficam em memória, sem limite de tamanho.

## 11. Estado do Git

Verificado em 2026-12-31, ao final da implementação:

- **Working tree:** contém somente as alterações da seção 2, sem commit.
- **Commits locais:** `feature/rag` está em `fd6c7e3071b27ee7a26bc60f892e8dd585a6c49c`. Nenhum commit foi criado nesta etapa.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, aponta para o mesmo commit. Nenhum push foi feito.

A Parte 4 não foi iniciada.

## 12. Correção após a revisão independente

Conforme informado pelo responsável pelo projeto, a revisão independente aprovou tecnicamente a implementação e apontou uma inconsistência, corrigida em 2026-12-31. Esta seção não constitui nova revisão independente.

### 12.1. Inconsistência

A ADR-030 define `chunk_id` como `f"{document_id}#{position}"`. O `KnowledgeIndex` verificava somente se o `chunk_id` era único, e não se correspondia ao documento e à posição. O teste `test_ties_and_construction_do_not_depend_on_the_input_order` dependia dessa lacuna: usava uma evidência com identidade `b.md#0b`, que a ingestão nunca produziria, para exercitar o desempate por `chunk_id`.

### 12.2. Correção

- **Validação:** a construção do `KnowledgeIndex` rejeita, com `ValueError`, qualquer evidência cujo `chunk_id` não seja o canônico. A verificação ocorre antes de o índice ser montado e publicado, e a mensagem não contém dados das evidências.
- **Local:** a regra fica no índice, porque a ADR-030 trata do ciclo de vida do índice. Os contratos do Core não foram alterados.
- **Desempate:** `chunk_id` permanece como terceiro critério, conforme a ADR-030, mas é redundante: entre evidências válidas, os dois primeiros nunca empatam.

### 12.3. Testes

| Teste | Situação | Verificação |
|---|---|---|
| `test_ties_and_construction_do_not_depend_on_the_input_order` | Reescrito | Somente identidades canônicas; todas as ordens de entrada produzem o mesmo índice, a mesma ordem de inserção dos termos e os mesmos resultados |
| `test_canonical_identity_is_accepted` | Novo, 4 casos | Identidades válidas, inclusive com `#` no nome do documento |
| `test_divergent_identity_is_rejected_without_exposing_data` | Novo, 8 casos | Posição, documento e formato incorretos; mensagem sem dados das evidências e nenhum log de construção |

A imutabilidade continua coberta por `test_index_is_immutable`, sem alteração. Nenhum teste foi removido.

| Execução, em Linux | Python 3.10.12 | Python 3.12.3 |
|---|---|---|
| `test_knowledge_index.py` | 48 aprovados, 0 reprovados, 0 ignorados | 48 aprovados, 0 reprovados, 0 ignorados |
| Todos os testes de Knowledge | 286 aprovados, 0 reprovados, 0 ignorados | 286 aprovados, 0 reprovados, 0 ignorados |
| Suíte completa | 1076 aprovados, 0 reprovados, 1 ignorado | 1076 aprovados, 0 reprovados, 1 ignorado |

O teste ignorado é o opcional com chamada real à OpenAI, que não foi executado. O total passou de 1064 para 1076 pelos 12 casos novos.

**Defeitos injetados:** sete novos, em cópias temporárias, sobre a validação e a construção; todos foram detectados. Os 42 da seção 8 foram repetidos: 41 foram detectados. O restante, que remove `chunk_id` da ordenação, não muda nenhum resultado, pela redundância descrita acima.

### 12.4. Escopo

- Nenhuma ADR, contrato do Core, dependência ou regra de busca, ordenação e orçamento foi alterada.
- O Core continua sem importar infraestrutura, e `test_whole_history_is_sent` está intacto e aprovado.
- `project-status.md` recebeu somente o novo resultado da suíte.
- A Parte 4 não foi iniciada.

### 12.5. Estado do Git

Verificado em 2026-12-31, após a publicação da correção:

- **Working tree no momento do push:** continha as quatro alterações descritas nesta seção: `knowledge_index.py`, `test_knowledge_index.py`, este relatório e `project-status.md`.
- **Commit da correção:** `737244a7f17409a62ed5d9f2b8d03421181c2c19`, com a mensagem `feat: enforce canonical chunk_id validation in KnowledgeIndex and update related tests`.
- **Branch remota:** `origin/feature/rag` aponta para `737244a7f17409a62ed5d9f2b8d03421181c2c19`, confirmado diretamente no GitHub. A correção foi publicada por push.
- **Relação com a implementação inicial:** o commit `187297bc081fd940ec5174ffc11836b5eb233d2f` permanece como ancestral e contém a implementação inicial da Parte 3.

A Parte 4 não foi iniciada.
