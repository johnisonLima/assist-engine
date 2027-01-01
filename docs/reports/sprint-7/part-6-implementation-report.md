# Relatório de Implementação — Sprint 7, Parte 6

**Data:** 2026-12-31
**Branch:** `feature/data-provider`; primeira versão no commit `e3dd254`; versão aprovada no commit `bf041d9`
**Estado:** Concluída, com a correção arquitetural do S7-07; aprovada pelo responsável pelo projeto em 2027-01-01 ([encerramento](../../sprints/sprint-07-data-provider.md#encerramento-da-parte-6))
**Decisão:** [ADR-034](../../adr/ADR-034-data-access-boundary-and-provider-architecture.md)

## 1. Escopo

| Arquivo em `system/src/` | Conteúdo |
|---|---|
| `infrastructure/tools/order_lookup_tool.py` | `OrderLookupTool` e `OrderLookupData` |
| `infrastructure/tools/order_lookup_capability.py` | Chave `ORDER_LOOKUP`, `OrderLookupPayload`, `OrderLookupParameterAdapter` e `OrderLookupResultConverter` |
| `composition_root.py` | `OrderLookup` e `compose_order_lookup` |
| `core/tools/contracts.py` e `core/tools/runner.py` | Restrições de valor em `ParameterSpec`, acrescentadas pela correção do S7-07 (seção 7) |

O restante do Core, `modules/orders/`, os Providers, a conexão SQLite e as funções de composição já existentes não foram alterados. Não há dependência nova nem ADR alterada.

## 2. Tool

`OrderLookupTool` recebe `IOrderRepository` por injeção. O ToolRunner valida os parâmetros conforme `parameters_spec`, antes de executar a Tool, que encaminha o identificador sem alterá-lo.

| Metadado | Valor |
|---|---|
| `tool_id` | `orders.lookup` |
| `parameters_spec` | `order_id`: `str`, obrigatório, com a restrição `NON_BLANK_TEXT` |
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

- **`OrderLookupParameterAdapter`** aceita somente `OrderLookupPayload` e encaminha o identificador sem normalização. A validação do identificador pertence ao contrato da Tool e é feita pelo ToolRunner.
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

## 7. Correção S7-07

A revisão independente do commit `e3dd254` apontou como inconsistência contratual o que a primeira versão havia registrado como limitação.

- **Problema:** pela `ToolInvocationPort`, um `order_id` vazio ou só com espaços levantava `ValueError`. A ADR-013 exige uma falha `invocation.invalid_parameters`.
- **Causa:** `ParameterSpec` não permitia declarar restrições de valor. Somente o `ParameterAdapter` recusava o texto vazio, e a porta não passa por ele.
- **Primeira correção, no commit `7529afc`:** a Tool passou a validar o identificador dentro de `execute`. O Repository deixou de ser chamado, mas a Tool ainda era executada, o que a ADR-013 não permite ([relatório](part-6-s7-07-correction-report.md)).
- **Correção arquitetural, no commit `bf041d91a32a6ad8c95ca4ca2560ca9a7018b196`:** `ParameterSpec` passou a aceitar restrições declaradas pela Tool, verificadas pelo ToolRunner antes de `execute`. As validações da Tool e do adapter foram removidas ([relatório](part-6-s7-07-architectural-correction-report.md)).
- **Situação:** resolvida. A correção arquitetural é a solução definitiva, confirmada pela revisão independente.

Nos dois caminhos, o ToolRunner recusa o identificador inválido com `invocation.invalid_parameters`, sem executar a Tool nem repetir a tentativa. Pelo Tool Engine, o conversor produz um `ControlledFailureResult` com o mesmo código.

## 8. Validação

Ambientes e comando do [relatório da Parte 4](part-4-implementation-report.md#7-validação).

Resultados após a correção arquitetural do S7-07, em execução local pelo agente, não em CI. A suíte completa tinha 1637 aprovados na primeira versão da Parte 6 e 1668 após a primeira correção, sempre com 1 ignorado.

| Grupo | Caminhos | Python 3.10.12 | Python 3.12.3 |
|---|---|---|---|
| Tool | `tests/infrastructure/tools/test_order_lookup_tool.py` | 27 | 27 |
| ParameterAdapter e ToolResultConverter | `tests/infrastructure/tools/test_order_lookup_capability.py` | 23 | 23 |
| Integração pelo Tool Engine | `tests/integration/test_order_lookup_flow.py` | 41 | 41 |
| — somente composição | mesmo arquivo, `-k "composition or binding"` | 7 | 7 |
| Integração pela `ToolInvocationPort` | `tests/integration/test_order_lookup_invocation.py` | 24 | 24 |
| Providers | `tests/infrastructure/data` | 161 | 161 |
| Isolamento | `test_core_isolation.py`, `test_modules_isolation.py`, `test_data_isolation.py`, `test_tools_isolation.py` | 19 | 19 |
| Subsistema de Tools | `tests/core/tools`, `tests/integration/test_tool_flow.py` | 381 | 381 |
| **Suíte completa** | `tests` | **1705 e 1 ignorado (14,14 s)** | **1705 e 1 ignorado (13,63 s)** |

Nenhum teste foi reprovado. O ignorado é a chamada real à OpenAI. São 152 testes novos na Parte 6; nenhum anterior a ela foi alterado.

Em 2027-01-01, antes do registro da aprovação, a suíte completa foi reexecutada localmente sobre o commit publicado `bf041d9`, com os mesmos totais nas duas versões.

- **Isolamento:** a Tool só importa os contratos de Tools e o domínio; somente a Composition Root conhece a Tool; nenhum módulo de `src/` importa os Providers de dados; não há ciclo de importação em `src/`.
- **Defeitos injetados:** 31 na correção arquitetural e, antes dela, 41 na versão do commit `7529afc`, em cópias externas, todos detectados.
- **Estabilidade:** 24 execuções dos 84 testes da primeira versão, em processos paralelos, sem falha.

## 9. Limitações

S7-08 a S7-10, no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos). As limitações da conexão SQLite continuam válidas. Autorização de acesso e proteção em repouso exigem decisão antes do uso com dados reais.
