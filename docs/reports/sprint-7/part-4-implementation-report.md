# Relatório de Implementação — Sprint 7, Parte 4

**Data:** 2026-12-31
**Branch:** `feature/data-provider`
**Decisão:** [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md), seção "Conexão SQLite"

## 1. Motivação

O `SQLiteMemoryProvider` continha o ciclo de vida da conexão, corrigido na Sprint 5 para não deixar conexão nem thread abertas após falha ou cancelamento. O futuro Provider de dados precisa do mesmo comportamento. A ADR-034 rejeitou duplicar esse código ou usar uma conexão mais simples e aprovou a extração para um módulo interno de infraestrutura.

## 2. Responsabilidades

| `SQLiteConnection` (`infrastructure/sqlite_connection.py`) | `SQLiteMemoryProvider` (`infrastructure/memory/sqlite_provider.py`) |
|---|---|
| Abrir e encerrar a conexão e sua thread | SQL da memória |
| Repassar o cancelamento somente após o encerramento | Criação da tabela |
| Aplicar a espera máxima por bloqueio (5 s) | Transações e atomicidade |
| Aplicar a proteção do modo somente leitura | Mapeamento de `MemoryEntry` |
| Oferecer `SQLParameters`, que omite os parâmetros dos logs | Conversão de erros em `MemoryProviderError` |

A conexão importa somente a biblioteca padrão e `aiosqlite`; um teste verifica isso. O SQL, as transações e o mapeamento da memória não mudaram.

## 3. API

`SQLiteConnection(database_path: str, *, read_only: bool)` é usada com `async with` e herda os métodos de `aiosqlite.Connection`.

- `read_only` é obrigatório e só pode ser passado por nome.
- As transações são somente as explícitas.
- Os erros são os do `sqlite3`; convertê-los cabe a cada adapter. Recusas do modo protegido podem ser `DatabaseError`, `OperationalError` ou `ProgrammingError`, todas subclasses de `sqlite3.Error`.
- Caminho com caractere nulo levanta `ValueError`.

| | `read_only=False` | `read_only=True` |
|---|---|---|
| Arquivo ausente | Criado | Falha, sem criar |
| Escrita, DDL, PRAGMA, `ATTACH`, `VACUUM` | Permitidos | Recusados |
| `set_authorizer`, `load_extension` e `enable_load_extension(True)` | Repassados ao `aiosqlite` | Recusados |
| Origem de `backup` | Permitida | Permitida |
| Destino de `backup` de outra `SQLiteConnection` | Permitido | Recusado |

## 4. Proteção do modo somente leitura

A abertura segue esta ordem: `mode=rw`, que não cria o arquivo; `PRAGMA query_only = ON`; instalação do authorizer, por último, porque ele também recusaria o PRAGMA.

- **Authorizer com lista de permissões:** aceita consultas, leitura de colunas, funções, consultas recursivas e transações. O restante é recusado na preparação do comando. A função SQL `load_extension` é recusada pelo nome.
- **`query_only`:** segunda barreira; também recusa `BEGIN IMMEDIATE` e `BEGIN EXCLUSIVE`, que bloqueariam quem grava.
- **Métodos herdados:** a substituição do authorizer, o carregamento de extensões e o `backup` sobre a conexão são recusados, porque não passam pelo authorizer.

### Journal e WAL

`mode=ro` não foi adotado: impediria recuperar o journal de uma gravação interrompida, e a leitura falharia. Com `mode=rw`, o próprio SQLite faz a recuperação na primeira leitura, já com a proteção ativa. Dados confirmados no WAL também são lidos. As alterações físicas decorrentes estão descritas em S7-01.

## 5. Evolução

| Commit | Conteúdo |
|---|---|
| `9010419` | Extração da conexão e adaptação do Memory Provider |
| `44cb087` | Authorizer: o modo inicial dependia só de `query_only`, que o consumidor podia desligar |
| `c9fee14` | Bloqueio de extensões nativas |
| `fb7caf6` | Bloqueio de `backup` com destino protegido |

As três correções responderam a revisões independentes ou à investigação pedida por elas, conforme informado pelo responsável pelo projeto. Os textos das revisões não estão no repositório.

## 6. Auditoria final

Realizada sobre o commit `fb7caf6`, com leitura integral da conexão, do Memory Provider e dos testes.

- **Código:** nenhum defeito encontrado; nenhum comportamento foi alterado.
- **Métodos herdados:** transações, cursores, scripts, `executemany`, níveis de isolamento e funções `pragma_*` foram exercitados contra bancos comuns e WAL, sem escrita. O único caminho encontrado passa pelo objeto `sqlite3` interno, obtido por `cursor.connection` (S7-02 e S7-04). Não foi bloqueado: é acesso deliberado ao objeto interno, fora do objetivo da proteção.
- **Docstring:** corrigida em dois pontos. Dizia que nenhum outro arquivo era criado, sem ressalvar `-wal` e `-shm`, e não citava `cursor.connection` nem `iterdump`.
- **Documentação:** os documentos ainda registravam as Partes 3 e 4 como não iniciadas; foram atualizados. A ADR-034 não precisou de alteração.

## 7. Validação

Linux, SQLite 3.45.1, aiosqlite 0.22.1, openai 3.77.0 e pytest 9.2.0, em ambientes virtuais fora do repositório. Comando executado a partir de `system/`, com `PYTHONPATH=src`:

```bash
python -m pytest -q -rs -p no:cacheprovider <caminhos>
```

| Grupo | Caminhos | Python 3.10.12 | Python 3.12.3 |
|---|---|---|---|
| Conexão | `tests/infrastructure/test_sqlite_connection.py` | 116 (2,85 s) | 116 (2,69 s) |
| Provider SQLite de memória | `tests/infrastructure/memory/test_sqlite_provider.py` | 34 (1,25 s) | 34 (1,22 s) |
| Memória e fluxo integrado | `tests/infrastructure/memory`, `tests/core/memory`, `tests/integration/test_memory_flow.py` | 155 (3,57 s) | 155 (3,55 s) |
| Integração | `tests/integration` | 139 e 1 ignorado (2,35 s) | 139 e 1 ignorado (2,24 s) |
| Isolamento e módulos | `tests/core/test_core_isolation.py`, `tests/modules` | 32 (0,19 s) | 32 (0,25 s) |
| **Suíte completa** | `tests` | **1392 e 1 ignorado (11,88 s)** | **1392 e 1 ignorado (11,05 s)** |

Nenhum teste foi reprovado. O ignorado é a chamada real à OpenAI. Os grupos se sobrepõem e foram executados em paralelo.

Os testes do Memory Provider mudaram somente nos dois pontos que substituíam nomes internos, agora na conexão compartilhada; nenhum cenário foi removido.

Durante a implementação, defeitos foram injetados em cópias externas para confirmar que os testes os detectam, entre eles a remoção de cada barreira. Todos foram detectados. Isso não foi repetido na auditoria, porque o código não mudou.

## 8. Limitações

Estão no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos), com classificação e consequências.

## 9. Fora desta parte

Providers de pedidos, Tool, composição e tabelas de pedidos não foram criados. A Parte 5 não foi iniciada e depende de autorização.
