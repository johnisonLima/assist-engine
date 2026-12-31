# Relatório de Implementação — Sprint 6, Parte 2

**Escopo:** ingestão documental e chunking  
**Data:** 2026-12-31  
**Branch:** `feature/rag`; implementação no commit `84e08b5`, sobre `14895bc`  
**Situação:** encerrada e aprovada em 2026-12-31, após revisão técnica independente favorável

## 1. Resumo

`ingest_documents` lê os arquivos TXT e Markdown de uma pasta local, normaliza e divide os textos e retorna uma tupla de `KnowledgeEvidence`. Qualquer documento inválido aborta a operação inteira.

As onze decisões aprovadas foram registradas na [ADR-030](../../adr/ADR-030-knowledge-index-lifecycle.md) antes do código. Nenhum componente consome ainda a ingestão: índice, busca, Retriever e composição pertencem à Parte 3.

A implementação foi publicada na branch `feature/rag`, no commit `84e08b5`, que contém as alterações da Parte 2. A revisão técnica independente foi favorável, sem defeitos bloqueadores identificados, e a Parte 2 foi formalmente encerrada e aprovada em 2026-12-31. As limitações e pendências das seções 7 e 8 permanecem abertas.

## 2. Arquivos

### Criados

| Arquivo | Conteúdo |
|---|---|
| `system/src/infrastructure/knowledge/__init__.py` | Pacote, vazio como os demais. |
| `system/src/infrastructure/knowledge/exceptions.py` | `KnowledgeIngestionError`. |
| `system/src/infrastructure/knowledge/document_loader.py` | `KnowledgeDocument` e `load_documents`: descoberta, abertura segura, validação e normalização. |
| `system/src/infrastructure/knowledge/chunking.py` | `split_spans`, `split_text` e `validate_chunking`, funções puras. |
| `system/src/infrastructure/knowledge/ingestion.py` | `KnowledgeIngestionConfig` e `ingest_documents`. |
| `system/tests/infrastructure/knowledge/` | `test_document_loader.py`, `test_chunking.py` e `test_ingestion.py`. |
| `docs/reports/sprint-6/part-2-implementation-report.md` | Este relatório. |

### Alterados

| Arquivo | Alteração |
|---|---|
| `docs/adr/ADR-030-knowledge-index-lifecycle.md` | Registro das onze decisões. As regras de links e de preservação do texto foram ajustadas; as demais, complementadas. |
| `docs/architecture/07-project-structure.md` | Novo pacote e seus testes. |
| `docs/project-status.md`, `docs/sprints/README.md` e `docs/sprints/sprint-06-rag.md` | Aprovação da Parte 1, estado da Parte 2 e resultado da suíte. Nenhum critério de aceitação foi marcado. |

## 3. Funcionamento

| Aspecto | Comportamento |
|---|---|
| Descoberta | Todas as subpastas reais. Itens iniciados por `.` são ignorados. Outras extensões são ignoradas e contadas. |
| Abertura | Por descritores a partir da raiz, com `O_NOFOLLOW` em cada item. O tipo do arquivo é conferido de novo depois de aberto. |
| Normalização | Remove um BOM inicial e converte `CRLF` e `CR` em `LF`. |
| Rejeições | Link simbólico, arquivo não regular, UTF-8 inválido, NUL, falta de texto, nome sem título ou sem UTF-8, identidade duplicada, falha de acesso e base sem documentos. |
| Divisão | Corte por parágrafo, linha, espaço ou limite, na segunda metade da janela. O overlap começa no início de uma palavra, quando houver. |
| Ordem | Por `document_id` e `position`, sem depender da ordem de listagem. |
| Configuração | `root`, `chunk_size` e `overlap` obrigatórios. Sugestão: 1000 e 100, sem valor padrão no código. |

**Erros e logs:** `KnowledgeIngestionError` traz o motivo e, quando houver, o caminho relativo escapado. Ela não carrega a exceção original como causa nem contexto. O único log é a contagem de documentos lidos e de arquivos ignorados. Erros inesperados se propagam.

**Sistemas operacionais:** somente Linux. Os demais são recusados antes de qualquer acesso a arquivos, sem fallback.

## 4. Testes

Mesmos ambientes da Parte 1, em Linux. Comando executado a partir de `system/`:

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider
```

| Execução | Python 3.10.12 | Python 3.12.3 |
|---|---|---|
| Suíte completa | 974 aprovados, 0 reprovados, 1 ignorado | 974 aprovados, 0 reprovados, 1 ignorado |
| Testes novos de Knowledge (`tests/infrastructure/knowledge`) | 100 aprovados | 100 aprovados |

Há um teste ignorado na suíte completa, nas duas versões: o opcional que realiza chamada real à OpenAI. Ele não foi executado. Os 100 testes são novos; nenhum teste existente foi alterado ou removido.

- **Chunking:** todos os textos de 1 a 8 caracteres formados por letra, espaço e quebra de linha, com todas as configurações válidas até dois caracteres além do texto; 300 textos pseudoaleatórios com semente fixa; e textos de caracteres únicos. Verificam cobertura, ausência de lacunas, limites e término.
- **Trocas concorrentes:** arquivo e pasta trocados por link, e arquivo trocado por FIFO, entre a inspeção e a abertura. A troca é provocada de forma determinística.
- **Privacidade:** marcadores secretos no conteúdo e no caminho da raiz não aparecem em mensagens, `repr`, traceback nem logs.
- **Descritores:** a quantidade aberta é a mesma antes e depois, com sucesso ou falha.

**Defeitos introduzidos:** 33, um por vez, em cópias temporárias. Na primeira execução, dois não foram detectados: usar a primeira quebra da janela em vez da última e informar uma falha que depende da ordem de listagem. Os testes foram reforçados e passaram a detectar os dois.

## 5. Critérios de aceite

| # | Critério | Situação |
|---|---|---|
| 1 | Decisões na ADR-030 antes do código | Atendido |
| 2 a 5 | Cobertura, intervalos, limites e término | Atendidos; `test_chunking.py` |
| 6 e 7 | Determinismo e identidade | Atendidos; `test_document_loader.py` e `test_ingestion.py` |
| 8 e 9 | Fail-fast, descritores e links | Atendidos; `test_document_loader.py` |
| 10 | Recusa em outros sistemas | Atendido com o sistema simulado; não executado em macOS nem Windows |
| 11 | Exceções e logs | Atendido; `test_document_loader.py` |
| 12 | Escopo | Atendido; Core, Composition Root e dependências sem alteração |
| 13 | Suíte em 3.10 e 3.12 | Atendido |
| 14 | Documentação | Atendido |

## 6. Decisões de implementação

Detalhes não previstos na proposta:

1. Um arquivo cujo nome, sem a extensão, só tenha espaços é rejeitado, porque `KnowledgeEvidence` exige título.
2. A configuração inválida levanta `TypeError` ou `ValueError`, como nos demais contratos. `KnowledgeIngestionError` fica reservada a falhas da ingestão.
3. Uma pasta com nome terminado em `.md` ou `.txt` é percorrida como pasta.

## 7. Limitações

- Hard links e pontos de montagem dentro da raiz não são detectados. Quem pode escrever na raiz controla o que é ingerido.
- Sistemas diferentes de Linux são recusados. Não foram realizados testes reais em macOS e Windows.
- Pastas de rede e pastas do Windows acessadas pelo WSL não foram verificadas.
- Não há limite de tamanho por arquivo nem para a base; todo o conteúdo fica em memória.
- A mensagem de `KnowledgeIngestionError` contém o caminho relativo do documento. Pela ADR-032, ela não deve ser registrada em logs.
- A representação textual de `KnowledgeEvidence` inclui o conteúdo e também não deve ser registrada.

## 8. Pendências

- **Parte 3 — Índice e Knowledge Retriever, planejada e não iniciada:** índice, busca, Retriever, ligação ao Composition Root e validação de `chunk_size <= max_content_length`.
- **Parte 4:** tratamento da consulta sem representação em UTF-8.
- Chamada real à OpenAI com o papel `system` (S5-03).

## 9. Confirmação de escopo

- Não foram implementados índice, busca nem Retriever.
- Core, AI Engine, Orchestrator, Decision Engine, Pipeline, Memory e Composition Root não foram alterados.
- Nenhuma dependência foi adicionada.
- A Parte 3 não foi iniciada.

### Estado do Git

Verificado em 2026-12-31, antes das alterações documentais do encerramento:

- Houve commit e push para `feature/rag`, feitos pelo responsável pelo repositório depois da entrega original.
- O commit da implementação é `84e08b5199eb336ba75639be651374caf2b35c1f`, com a mensagem "feat: Implement document ingestion and chunking functionality".
- A correção documental deste relatório está no commit `b23d3de181c9bb9b4f6b1e7f91f54ce94bca4345`, que alterou somente este arquivo.
- A branch remota apontava para `b23d3de` e estava dois commits à frente de `14895bcd16ec5e3dce441879b1e8a5a11b60410b`.
- Este registro não atesta o estado do working tree local.
