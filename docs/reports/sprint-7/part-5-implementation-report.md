# Relatório de Implementação — Sprint 7, Parte 5

**Data:** 2026-12-31
**Branch:** `feature/data-provider`
**Estado:** Implementada, aguardando aprovação
**Decisão:** [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)

## 1. Escopo

Dois Providers para a porta `IOrderRepository`, em `system/src/infrastructure/data/`:

| Arquivo | Conteúdo |
|---|---|
| `sqlite_order_repository.py` | `SQLiteOrderRepository`: consulta um arquivo SQLite existente, pela `SQLiteConnection` em modo somente leitura |
| `in_memory_order_repository.py` | `InMemoryOrderRepository`: pedidos fixos recebidos na construção, para testes |
| `validation.py` | Validação do identificador, comum aos dois |

O contrato, a conexão compartilhada, a memória, o Core e a Composition Root não foram alterados. Não há dependência nova. Tool, configuração e composição pertencem à Parte 6.

## 2. Esquema esperado

O esquema é preexistente e preparado fora do Provider:

```sql
CREATE TABLE orders (
    order_id TEXT NOT NULL PRIMARY KEY,
    status TEXT NOT NULL
)
```

Outras colunas são ignoradas. Arquivo, tabela ou coluna ausente é falha, e nada é criado.

## 3. Comportamento

| Situação | Resultado |
|---|---|
| Pedido encontrado | `Order`, sem alteração dos valores |
| Pedido ausente | `None` |
| Identificador não textual ou vazio | `TypeError` ou `ValueError` |
| Identificador sem representação em UTF-8 | `OrderRepositoryError` |
| Arquivo, tabela ou coluna ausente; banco corrompido ou bloqueado | `OrderRepositoryError` |
| Registro inválido ou identificador repetido no banco | `OrderRepositoryError` |
| Exceção inesperada ou cancelamento | Propagados |

Não há nova tentativa. As mensagens não contêm o identificador, os dados nem o caminho do banco.

## 4. Decisões de implementação

- **Texto armazenado com UTF-8 inválido.** O erro do `sqlite3` inclui o texto da coluna, que chegaria à causa da falha e aos logs do `aiosqlite`; isso foi confirmado por medição. O Provider decodifica o texto por conta própria e recusa o registro sem expor o conteúdo.
- **Comparação exata.** A consulta usa `COLLATE BINARY`. Sem isso, uma coluna `NOCASE` devolveria o pedido `abc` para a consulta `ABC`, contra o contrato.
- **Identificador repetido é falha.** Só ocorre em tabela sem chave única. Escolher um dos registros seria arbitrário.

## 5. Validação

Mesmos ambientes e comando do [relatório da Parte 4](part-4-implementation-report.md#7-validação).

| Grupo | Python 3.10.12 | Python 3.12.3 | Antes |
|---|---|---|---|
| Providers de dados (`tests/infrastructure/data`) | 100 (1,12 s) | 100 (1,12 s) | — |
| Conexão compartilhada | 116 (2,25 s) | 116 (2,18 s) | 116 |
| Memória e fluxo integrado | 155 (3,02 s) | 155 (2,90 s) | 155 |
| Isolamento do Core e de `modules/` | 32 (0,12 s) | 32 (0,16 s) | 32 |
| **Suíte completa** | **1492 e 1 ignorado (11,10 s)** | **1492 e 1 ignorado (10,58 s)** | 1392 e 1 |

Nenhum teste foi reprovado. O ignorado é a chamada real à OpenAI. Nenhum teste existente foi alterado.

- **Contrato:** `test_order_repositories.py` aplica a mesma suíte aos dois Providers.
- **SQLite:** esquema, registro inválido, falhas de acesso, cancelamento, logs e integridade do arquivo.
- **Isolamento:** os Providers importam somente o domínio, a validação comum, a conexão compartilhada e a biblioteca padrão.
- **Defeitos injetados:** 18, em cópias externas, todos detectados.
- **Estabilidade:** 48 execuções dos testes novos, em processos paralelos, sem falha.

## 6. Limitações

A S7-06, sobre o Provider InMemory, está no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos). S5-06 passa a valer também para a consulta de pedidos. Autorização de acesso e proteção em repouso continuam fora do escopo da ADR-034 e exigem decisão antes do uso com dados reais.
