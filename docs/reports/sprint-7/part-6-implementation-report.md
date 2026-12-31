# Relatório de Implementação — Sprint 7, Parte 6

**Data:** 2026-12-31
**Branch:** `feature/data-provider`, sobre o commit `68c5998`
**Estado:** Implementada; aguardando aprovação do responsável pelo projeto
**Decisão:** [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)

## 1. Escopo

| Arquivo em `system/src/` | Conteúdo |
|---|---|
| `infrastructure/tools/order_lookup_tool.py` | `OrderLookupTool` e `OrderLookupData` |
| `infrastructure/tools/order_lookup_capability.py` | Chave `ORDER_LOOKUP`, `OrderLookupPayload`, `OrderLookupParameterAdapter` e `OrderLookupResultConverter` |
| `composition_root.py` | `OrderLookup` e `compose_order_lookup` |

O Core, `modules/orders/`, os Providers, a conexão SQLite e as funções de composição já existentes não foram alterados. Não há dependência nova nem ADR alterada.

## 2. Tool

`OrderLookupTool` recebe `IOrderRepository` por injeção. O ToolRunner valida os parâmetros, e a Tool encaminha o identificador sem alterá-lo.

| Metadado | Valor |
|---|---|
| `tool_id` | `orders.lookup` |
| `parameters_spec` | `order_id`: `str`, obrigatório |
| `is_retry_safe` | `True`: a operação é somente de leitura |
| `retry_policy` | Padrão, desabilitada |

## 3. Resultados

| Situação | `ToolResult` | `Result` | Conteúdo da resposta |
|---|---|---|---|
| Pedido encontrado | `ToolSuccessResult(OrderLookupData(order))` | `SuccessResult` | `Pedido <id>: <status>` |
| Pedido inexistente | `ToolSuccessResult(OrderLookupData(order=None))` | `NegativeResult` | `Pedido não encontrado.` |
| `OrderRepositoryError` | `ToolFailureResult`, código `orders.lookup_failed` | `ControlledFailureResult`, mesmo código | `Não foi possível consultar o pedido.` |
| Payload ou parâmetro inválido | `ToolFailureResult`, código `invocation.invalid_parameters` | `ControlledFailureResult`, mesmo código | `Não foi possível consultar o pedido.` |
| Exceção inesperada | Propaga-se | — | — |

- **Pedido inexistente.** `ToolSuccessResult.data` está sempre presente em uma consulta concluída; a ausência fica em `OrderLookupData.order`, que não tem valor padrão. Assim, não se confunde com `data=None`, que significa ausência de dados estruturados.
- **`NegativeResult`.** O [contrato do Core](../../architecture/09-core-execution-contracts.md) o define como resultado negativo válido, distinto de falha técnica. Com memória habilitada, o turno é gravado, ao contrário do que ocorre em uma falha.
- **`retryable=False` em `orders.lookup_failed`.** `OrderRepositoryError` reúne causas transitórias, como banco bloqueado, e permanentes, como tabela ausente, sem distingui-las. A Tool não pode declarar elegível uma falha que desconhece. Portanto, a consulta não é repetida nem quando uma política habilitada é configurada.
- **Exposição de dados.** A mensagem técnica é fixa e não inclui o identificador, os dados nem a exceção original. O conversor não a encaminha ao usuário.

## 4. Adapters

- **`OrderLookupParameterAdapter`** aceita somente `OrderLookupPayload` com identificador textual não vazio e o encaminha sem normalização. O texto vazio é recusado aqui porque o ToolRunner valida apenas o tipo, e o Repository levantaria `ValueError`. A regra é a mesma do Repository.
- **`OrderLookupResultConverter`** recusa com `TypeError` qualquer sucesso sem `OrderLookupData`, pois seria erro de composição.

## 5. Composição

`compose_order_lookup(repository)` recebe qualquer `IOrderRepository` e devolve a Tool e o Binding, usados por `compose_application`:

```python
lookup = compose_order_lookup(SQLiteOrderRepository("/caminho/orders.db"))
application = compose_application(
    fallback_executor=fallback,
    tools=[lookup.tool],
    bindings=[lookup.binding],
    recognizers=[recognizer],
)
```

- Trocar o Provider é trocar o argumento. Um valor que não implemente a porta é recusado com `TypeError`.
- Não foi criada variável de ambiente: não há processo executável que a leia, pois falta canal de entrada. Os dados não usam nenhuma configuração da memória.
- Não há reconhecedor de produção. A arquitetura não define como identificar essa intenção em texto; os testes usam um substituto determinístico.

## 6. Fluxo integrado

`tests/integration/test_order_lookup_flow.py` usa os componentes reais, do Orchestrator ao Provider. São substitutos somente o reconhecedor e o Executor de fallback. Para observar o `Result`, os testes usam uma subclasse do `ResponseBuilder` que o registra e delega à implementação real.

| Cenário | Providers |
|---|---|
| Pedido encontrado | InMemory e SQLite |
| Pedido inexistente | InMemory e SQLite |
| Falha conhecida: registro repetido e identificador sem representação em UTF-8 | InMemory e SQLite |
| Falha conhecida: banco ausente, que não é criado | SQLite |
| Exceção inesperada, provocada por substituição de `find_by_id` | InMemory e SQLite |
| Identificador vazio | InMemory e SQLite |
| Mesmo roteiro com os dois Providers e resultados iguais | InMemory e SQLite |
| Invocação por `ToolInvocationPort` | InMemory e SQLite |
| Memória conversacional habilitada | InMemory e SQLite |

## 7. Validação

Ambientes e comando do [relatório da Parte 4](part-4-implementation-report.md#7-validação).

| Grupo | Caminhos | Python 3.10.12 | Python 3.12.3 |
|---|---|---|---|
| Tool | `tests/infrastructure/tools/test_order_lookup_tool.py` | 19 | 19 |
| ParameterAdapter e ToolResultConverter | `tests/infrastructure/tools/test_order_lookup_capability.py` | 23 | 23 |
| Integração | `tests/integration/test_order_lookup_flow.py` | 35 | 35 |
| — somente composição | mesmo arquivo, `-k "composition or binding"` | 7 | 7 |
| Providers | `tests/infrastructure/data` | 161 | 161 |
| Isolamento | `test_core_isolation.py`, `test_modules_isolation.py`, `test_data_isolation.py`, `test_tools_isolation.py` | 19 | 19 |
| Subsistema de Tools existente | `tests/core/tools`, `tests/integration/test_tool_flow.py` | 351 | 351 |
| **Suíte completa** | `tests` | **1637 e 1 ignorado (15,49 s)** | **1637 e 1 ignorado (14,46 s)** |

Nenhum teste foi reprovado. O ignorado é a chamada real à OpenAI. São 84 testes novos; nenhum existente foi alterado.

- **Isolamento:** a Tool só importa os contratos de Tools e o domínio; somente a Composition Root conhece a Tool; nenhum módulo de `src/` importa os Providers de dados; não há ciclo de importação em `src/`.
- **Defeitos injetados:** 31, em cópias externas, todos detectados.
- **Estabilidade:** 24 execuções dos testes novos, em processos paralelos, sem falha.

## 8. Limitações

S7-07 a S7-10, no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos). As limitações da conexão SQLite continuam válidas. Autorização de acesso e proteção em repouso exigem decisão antes do uso com dados reais.
