# Relatório de Implementação — Sprint 7, Parte 5

**Data:** 2026-12-31
**Branch:** `feature/data-provider`
**Estado:** Concluída; aprovada pelo responsável pelo projeto em 2026-12-31
**Decisão:** [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)

## 1. Escopo

Dois Providers para a porta `IOrderRepository`, em `system/src/infrastructure/data/`:

| Arquivo | Conteúdo |
|---|---|
| `sqlite_order_repository.py` | `SQLiteOrderRepository`: consulta um arquivo SQLite existente, pela `SQLiteConnection` em modo somente leitura |
| `in_memory_order_repository.py` | `InMemoryOrderRepository`: pedidos fixos recebidos na construção, para testes |
| `validation.py` | Validação do identificador e dos registros, comum aos dois |

O contrato, a conexão compartilhada, a memória, o Core e a Composition Root não foram alterados. Não há dependência nova. Tool, configuração e composição pertencem à Parte 6.

## 2. Esquema esperado

Definição da implementação SQLite. A ADR-034 determina que o esquema seja preexistente, mas não especifica a tabela.

| Tabela | Coluna | Tipo esperado | Restrições recomendadas |
|---|---|---|---|
| `orders` | `order_id` | TEXT | `NOT NULL PRIMARY KEY` |
| `orders` | `status` | TEXT | `NOT NULL` |

```sql
CREATE TABLE orders (
    order_id TEXT NOT NULL PRIMARY KEY,
    status TEXT NOT NULL
)
```

- O banco existe previamente e é preparado fora do Provider, que não cria o arquivo nem a tabela e não modifica o esquema.
- Arquivo, tabela ou coluna ausente é falha.
- Outras colunas são ignoradas; a consulta lê somente `order_id` e `status`.
- **A comparação de `order_id` é exata**, qualquer que seja a collation da coluna. A consulta usa `COLLATE BINARY`: sem isso, uma coluna `NOCASE` devolveria o pedido `abc` para `ABC`, e uma `RTRIM`, para `abc` seguido de espaço.
- As restrições não são verificadas. Sem elas, registros inválidos ou repetidos são possíveis e tratados como falha. O índice da chave só é usado se a coluna tiver a collation padrão; com outra, a consulta percorre a tabela.

## 3. Comportamento

| Situação | `SQLiteOrderRepository` | `InMemoryOrderRepository` |
|---|---|---|
| Pedido encontrado | `Order`, sem alteração dos valores | Igual |
| Pedido ausente | `None` | Igual |
| Identificador não textual | `TypeError` | Igual |
| Identificador vazio ou só com espaços | `ValueError` | Igual |
| Identificador sem representação em UTF-8 | `OrderRepositoryError` | Igual |
| Registro consultado com texto sem representação em UTF-8 | `OrderRepositoryError` | Igual |
| Identificador consultado repetido nos dados | `OrderRepositoryError` | Igual |
| Pedido válido acompanhado de outro inválido ou repetido | `Order` válido | Igual |
| Registro recusado pelo modelo, como status vazio | `OrderRepositoryError`, com a recusa do modelo como causa | Impossível: `Order` não pode ser construído |
| Arquivo, tabela ou coluna ausente; banco corrompido ou bloqueado | `OrderRepositoryError` | Não se aplica: não há armazenamento |

Exceções inesperadas e cancelamentos se propagam. Não há nova tentativa. As mensagens não contêm o identificador, os dados nem o caminho do banco, e a causa só é mantida quando não carrega dados do pedido.

Os dois Providers validam os registros durante `find_by_id`, e somente o consultado: um registro inválido ou repetido não impede a consulta aos demais. A repetição é verificada antes do conteúdo. A construção do InMemory só recusa, com `TypeError`, um item que não seja `Order`; registros inválidos são guardados e recusados quando consultados, nunca descartados em silêncio.

## 4. Decisões de implementação

- **Regra de UTF-8 na validação compartilhada.** `validation.py` contém a regra única, usada pelos dois Providers na consulta, antes de devolver um pedido. Ela não foi colocada em `Order` porque o contrato aprovado em `IOrderRepository` classifica o texto sem representação em UTF-8 como falha do acesso, e não como argumento inválido. No modelo, a regra mudaria um contrato aprovado e levaria ao domínio uma restrição de armazenamento.
- **Texto armazenado com UTF-8 inválido.** O erro do `sqlite3` inclui o texto da coluna, que chegaria à causa da falha e aos logs do `aiosqlite`; isso foi confirmado por medição. O Provider decodifica o texto por conta própria e recusa o registro sem expor o conteúdo.
- **Identificador repetido é falha.** Escolher um dos registros seria arbitrário.

## 5. Correção da divergência S7-06

A primeira versão da Parte 5, no commit `adaecfb`, validava o texto lido somente no Provider SQLite. O InMemory aceitava um status sem representação em UTF-8 e o devolvia. A revisão do responsável pelo projeto pediu a equivalência antes da aprovação.

- A regra passou a ser uma só, em `validate_stored_order`, aplicada pelos dois.
- A revisão encontrou outra divergência: para identificador repetido, o InMemory levantava `ValueError`, e o SQLite, `OrderRepositoryError`. O InMemory passou a usar a exceção do contrato, e o teste correspondente foi ajustado.
- A suíte comum passou a construir os dois Providers a partir dos mesmos registros, inclusive inválidos.
- Uma segunda revisão alinhou o momento da validação. O InMemory, que recusava o conjunto inteiro na construção, passou a validar somente o registro consultado, como o SQLite.

`Order`, `IOrderRepository` e `OrderRepositoryError` não foram alterados.

## 6. Validação

Mesmos ambientes e comando do [relatório da Parte 4](part-4-implementation-report.md#7-validação).

| Grupo | Caminhos | Python 3.10.12 | Python 3.12.3 | Commit `adaecfb` |
|---|---|---|---|---|
| Equivalência dos Providers | `tests/infrastructure/data/test_order_repositories.py` | 106 (0,92 s) | 106 (1,32 s) | 58 |
| InMemory | `tests/infrastructure/data/test_in_memory_order_repository.py` | 7 (0,05 s) | 7 (0,06 s) | 4 |
| SQLite | `tests/infrastructure/data/test_sqlite_order_repository.py` | 36 (0,97 s) | 36 (1,32 s) | 33 |
| Validação compartilhada | `tests/infrastructure/data/test_validation.py` | 7 (0,03 s) | 7 (0,04 s) | — |
| Pasta de dados completa | `tests/infrastructure/data` | 161 (1,83 s) | 161 (2,06 s) | 100 |
| Isolamento | `tests/core/test_core_isolation.py`, `tests/modules`, `tests/infrastructure/data/test_data_isolation.py` | 37 (0,36 s) | 37 (0,33 s) | 37 |
| Conexão compartilhada | `tests/infrastructure/test_sqlite_connection.py` | 116 (2,80 s) | 116 (3,12 s) | 116 |
| Memória e fluxo integrado | `tests/infrastructure/memory`, `tests/core/memory`, `tests/integration/test_memory_flow.py` | 155 (4,18 s) | 155 (3,97 s) | 155 |
| **Suíte completa** | `tests` | **1553 e 1 ignorado (13,78 s)** | **1553 e 1 ignorado (12,24 s)** | 1492 e 1 |

Nenhum teste foi reprovado. O ignorado é a chamada real à OpenAI. Os grupos se sobrepõem e foram executados em paralelo.

- **Defeitos injetados:** 29, em cópias externas, todos detectados, inclusive validar na construção, descartar registros inválidos e devolver o primeiro dos repetidos.
- **Estabilidade:** 24 execuções dos testes de dados, em processos paralelos, sem falha.

## 7. Limitações

S5-06, S5-13 e S7-01 a S7-05, no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos), valem também para a consulta de pedidos. Autorização de acesso e proteção em repouso continuam fora do escopo da ADR-034 e exigem decisão antes do uso com dados reais.
