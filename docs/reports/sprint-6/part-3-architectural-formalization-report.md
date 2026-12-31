# Relatório de Formalização Arquitetural — Sprint 6, Parte 3

**Escopo:** registro documental das decisões sobre índice e Knowledge Retriever  
**Data:** 2026-12-31  
**Branch:** `feature/rag`, sobre o commit `89c5c3a`  
**Situação:** formalização concluída, após revisão independente favorável; implementação não iniciada

As seções 1 a 10 registram a formalização inicial. A [seção 11](#11-revisão-independente-e-correções) registra a revisão independente e as correções posteriores e prevalece onde houver diferença.

## 1. Objetivo

Registrar as doze decisões aprovadas para a Parte 3 antes de qualquer código, mantendo coerência com as ADRs existentes e com o estado da Sprint.

## 2. Documentos consultados

- Consolidação arquitetural da Sprint 6 e relatórios das Partes 1 e 2.
- ADRs 028 a 032 e o [índice de ADRs](../../adr/README.md).
- `sprint-06-rag.md`, `docs/sprints/README.md`, `project-status.md` e `07-project-structure.md`.
- Contratos em `system/src/core/knowledge/`, somente para leitura.

## 3. Arquivos

| Arquivo | Situação | Alteração |
|---|---|---|
| `docs/adr/ADR-033-textual-retrieval-strategy.md` | Criado | Estratégia de recuperação textual |
| `docs/reports/sprint-6/part-3-architectural-formalization-report.md` | Criado | Este relatório |
| `docs/adr/ADR-028-knowledge-retrieval-contracts.md` | Alterado | Significado do resultado vazio |
| `docs/adr/ADR-030-knowledge-index-lifecycle.md` | Alterado | Validade do índice, seleção por orçamento e responsável pela validação de limites |
| `docs/adr/ADR-032-rag-security-and-traceability.md` | Alterado | Logs do índice e da recuperação |
| `docs/adr/README.md` | Alterado | Inclusão da ADR-033 |
| `docs/sprints/sprint-06-rag.md`, `docs/sprints/README.md` e `docs/project-status.md` | Alterados | Estado das Partes 3 e 4 e referência à ADR-033 |
| `docs/architecture/07-project-structure.md` | Alterado | Referência às ADRs 029 a 033 e estado da Sprint 6 |

## 4. Decisões formalizadas

| # | Decisão | Registro |
|---|---|---|
| 1 | Normalização de maiúsculas e acentos; termos de letras e dígitos; sem stemming | ADR-033 |
| 2 | Lista fixa de palavras comuns, interna ao código | ADR-033 |
| 3 | Correspondência mínima `min(2, n)` | ADR-033 |
| 4 | Ordenação por termos distintos, ocorrências e desempate vigente | ADR-033 |
| 5 | Pesquisa somente no conteúdo | ADR-033 |
| 6 | Evidência que não cabe é ignorada, e a seleção continua | ADR-030 |
| 7 | Nada cabe no orçamento: resultado vazio, sem exceção | ADR-030 |
| 8 | Índice vazio ou inconsistente falha; sem termos é válido | ADR-030 |
| 9 | Composition Root e validação de limites na Parte 4 | ADR-030 (responsabilidade) e `sprint-06-rag.md` (parte) |
| 10 | Conteúdo da lista de palavras comuns, com 280 palavras | ADR-033 |
| 11 | Resultado vazio significa nenhuma evidência selecionável | ADR-028 |
| 12 | Logs somente com quantidades e orçamento | ADR-032 |

Três detalhes foram explicitados na redação:
- **Consulta sem termos:** com `n = 0`, não há correspondência. Aplicada ao pé da letra, a regra `min(2, 0)` aceitaria qualquer trecho.
- **Formas fora da lista:** “estado”, “poder”, “dever” e “ti” não são removidas, por coincidirem com assuntos prováveis.
- **Advérbios:** não constavam das categorias aprovadas. “Não”, “já” e “mais” contam como termos, o que está registrado como limitação.

## 5. Relação entre as ADRs

| ADR | Responde a |
|---|---|
| 028 | O que o contrato garante e o que significa um resultado vazio |
| 030 | Quando o índice é válido e como os limites são aplicados |
| 031 | O que fazer quando não há evidências; não foi alterada |
| 032 | O que pode ser registrado em logs |
| 033 | O que corresponde a uma consulta e em que ordem |

O desempate é definido somente na ADR-030, e a ADR-033 o referencia.

## 6. Verificações de coerência

Revisão feita pelo próprio agente que redigiu os documentos; não substitui uma revisão independente.

| # | Verificação | Resultado |
|---|---|---|
| 1 | Doze decisões formalizadas | Sim; seção 4 |
| 2 | ADR-033 e consolidação | Compatíveis: busca lexical, local, determinística e sem dependências |
| 3 | Resultado vazio | Consistente nas ADRs; duas referências antigas permanecem (seção 7) |
| 4 | Orçamento | Consistente entre ADRs 028, 030 e 032 |
| 5 | Três estados do índice | Diferenciados na ADR-030 |
| 6 | Logs | Compatíveis com as regras anteriores da ADR-032 |
| 7 | Parte 4 | Nada antecipado |
| 8 | Partes 1 e 2 | Regras de ingestão, chunking e campos dos contratos preservados; o significado do resultado vazio mudou por decisão aprovada |
| 9 | Links internos | 641 verificados em `README.md` e `docs/`, nenhum quebrado |
| 10 | Estado da Sprint | Igual nos quatro documentos; critérios de aceitação continuam desmarcados |

A lista de palavras foi conferida por um script temporário, fora do repositório: não há repetições, e todas estão na forma normalizada. Os exemplos da ADR-033 foram conferidos da mesma forma.

## 7. Inconsistências

### Resolvidas

- `07-project-structure.md` dizia que a Sprint 6 estava apenas planejada.
- O relatório da Parte 2 atribui à Parte 3 a ligação ao Composition Root. A mudança para a Parte 4 foi registrada em `sprint-06-rag.md`, sem reescrever aquele relatório.

### Mantidas

- A seção 4.4 da consolidação ainda descreve a tupla vazia como ausência de correspondência. Vale a ADR-028, que registra a decisão permanente.
- As docstrings de `KnowledgeRetrievalResult` e `IKnowledgeRetriever` usam o significado anterior. Ficam em código, que não podia ser alterado nesta etapa.

## 8. Pendências

1. Revisão e aprovação desta formalização.
2. Atualizar as duas docstrings na implementação da Parte 3, sem mudar comportamento.
3. `02-architecture-v1.md` e `06-by-component/08-ai-engine.md` citam as ADRs 028–032. Não estavam entre os documentos autorizados; convém avaliar a inclusão da ADR-033.
4. Implementação da Parte 3, que inclui medir o tempo de consulta.
5. Parte 4: Composition Root, validação de `chunk_size <= max_content_length` e consulta sem representação em UTF-8.
6. Chamada real à OpenAI com o papel SYSTEM ([S5-03](../../sprints/sprint-05-memory-provider.md#s5-03)).

## 9. Confirmação de escopo

Nenhum código, teste, contrato Python ou dependência foi alterado. O AIEngine não foi integrado, o Composition Root não foi modificado e a Parte 4 não foi iniciada. A suíte de testes não foi executada, porque a etapa é exclusivamente documental.

## 10. Estado do Git

Verificado em 2026-12-31, ao final da etapa:

- **Working tree:** contém somente as alterações listadas na seção 3, sem commit.
- **Commits locais:** a branch `feature/rag` está em `89c5c3a4d829308bfdda7d54c87fda2a12052e95`. Nenhum commit foi criado nesta etapa.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, aponta para o mesmo commit. Nenhum push foi feito.

## 11. Revisão independente e correções

A verificação da seção 6 foi feita pelo agente que redigiu os documentos. Depois dela, uma revisão independente foi concluída com parecer favorável, conforme informado pelo responsável pelo projeto, e pediu a solução de três pendências documentais antes da implementação.

### 11.1. Pendências e correções

| Pendência | Correção | Situação |
|---|---|---|
| A seção 4.4 da consolidação usava o significado antigo do resultado vazio | Texto alinhado à ADR-028, com as duas situações possíveis. Os modos `STRICT_GROUNDED` e `CONVERSATIONAL_WITH_NOTICE`, definidos na seção 7, não foram alterados | Resolvida |
| `docs/architecture/02-architecture-v1.md` citava somente as ADRs 028–032 | ADR-033 incluída nas duas referências | Resolvida |
| `06-by-component/08-ai-engine.md`, em `docs/architecture/04-components/12-dependencies/`, citava somente as ADRs 028–032 | ADR-033 incluída, com link | Resolvida |

Com a conclusão da formalização, o estado da Parte 3 também foi atualizado em `project-status.md`, `docs/sprints/README.md`, `sprint-06-rag.md` e `07-project-structure.md`.

### 11.2. Nova verificação

- **Resultado vazio:** nenhum documento normativo conflita com a ADR-028. Restam as duas docstrings da seção 8, item 2, que ficam em código.
- **Links internos:** 645 verificados em `README.md` e `docs/`, nenhum quebrado.
- **Decisões:** nenhuma ADR foi alterada nesta correção, e as doze decisões permanecem como aprovadas.
- **Escopo:** nenhum código, teste ou dependência foi alterado.

### 11.3. Situação final

A formalização arquitetural da Parte 3 está concluída. A implementação não foi iniciada e depende de autorização. A Parte 4 não foi iniciada, e a Sprint 6 continua em andamento.

Dos itens da seção 8, o 1 e o 3 estão resolvidos; os demais permanecem abertos.

### 11.4. Estado do Git

Verificado em 2026-12-31, durante esta correção:

- **Working tree:** contém somente as alterações desta seção, sem commit.
- **Commits locais:** a formalização inicial está no commit `494f8dfdf4be61bc7f4513ce6e605cc4601dc3e1`, feito depois da entrega registrada na seção 10. Nenhum commit foi criado nesta correção.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, aponta para o mesmo commit.
