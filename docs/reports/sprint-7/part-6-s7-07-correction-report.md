# Relatório de Correção — S7-07 (Sprint 7, Parte 6)

**Data:** 2026-12-31
**Classificação:** Pronta para nova revisão. A Parte 6 permanece aguardando aprovação.

> **Substituída.** Publicada no commit `7529afc`. A revisão apontou que `execute` ainda era chamado com parâmetros inválidos, e a solução foi trocada pela da [correção arquitetural](part-6-s7-07-architectural-correction-report.md). O texto abaixo é o registro histórico.

## 1. Identificação

S7-07: um `order_id` vazio ou só com espaços, recebido pela `ToolInvocationPort`, não produzia falha controlada. A [ADR-013](../../adr/ADR-013-tool-invocation-port.md) determina que parâmetros inválidos retornem `ToolFailureResult` com o código `invocation.invalid_parameters`.

## 2. Commit-base

`e3dd254060ba27c33df466e213c26c4e660a5aa7`, em `feature/data-provider`, com working tree limpo e sem divergência do remoto.

## 3. Diagnóstico reproduzível

Os testes foram escritos antes da correção e executados sobre o código do commit-base.

- **Porta real, com `order_id=""`:** o Repository foi chamado com `''` e levantou `ValueError('Order order_id cannot be empty.')`.
- **Testes novos:** 19 falharam e 12 passaram, com o mesmo resultado em Python 3.10.12 e 3.12.3. Das falhas, 12 são da porta, com os dois Providers, e 7 da Tool isolada. Os que passaram cobrem identificador válido, falha conhecida e exceção inesperada, que já funcionavam.

Para reproduzir, execute `tests/integration/test_order_lookup_invocation.py` com a versão de `order_lookup_tool.py` do commit-base.

## 4. Causa raiz

`ToolInvocationPortAdapter` delega diretamente ao ToolRunner, sem passar pelo `ParameterAdapter`, único ponto que recusava o texto vazio. O ToolRunner verifica nomes, obrigatoriedade e tipo, que é o que `ParameterSpec` declara. O valor chegava ao Repository, cujo `ValueError` a Tool propagava como exceção inesperada.

## 5. Arquivos modificados

| Arquivo em `system/` | Alteração |
|---|---|
| `src/infrastructure/tools/order_lookup_tool.py` | Validação do identificador |
| `src/infrastructure/tools/order_lookup_capability.py` | Somente um comentário, que descrevia o comportamento anterior |
| `tests/infrastructure/tools/test_order_lookup_tool.py` | 7 testes acrescentados |
| `tests/integration/test_order_lookup_invocation.py` | Novo, com 24 testes |

## 6. Solução

Antes de consultar o Repository, `OrderLookupTool` recusa um identificador que não seja texto, seja vazio ou contenha somente espaços em branco. O retorno é `ToolFailureResult` com código `invocation.invalid_parameters`, `retryable=False` e mensagem fixa, sem o valor recebido.

- `strip()` só é usado na verificação; o valor encaminhado é o recebido.
- A verificação de tipo repete a do ToolRunner para proteger também a execução direta da Tool.
- A validação do `ParameterAdapter` foi preservada.
- Um `ValueError` do Repository para um identificador válido continua sendo propagado como inesperado. A Tool não captura essa exceção, o que esconderia defeitos.

## 7. Testes adicionados

| Arquivo | Cobertura |
|---|---|
| `test_order_lookup_tool.py` | `""`, `"   "` e `"\n\t"`; parâmetro ausente ou não textual sem o ToolRunner. Em todos, o Repository não é chamado |
| `test_order_lookup_invocation.py` | Porta e ToolRunner reais, com InMemory e SQLite: os três valores inválidos, sem chamada ao Repository; uma única execução com retry habilitado; `"7"`, `" 7 "` e `"Ação-É"` sem normalização; falha conhecida; exceção inesperada |

Os testes unitários de identificador válido e a recusa pelo adapter já existiam e não foram alterados.

## 8 e 9. Resultados por versão

A partir de `system/`, com o interpretador de cada ambiente:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -rs -p no:cacheprovider tests
```

Os grupos usam o mesmo comando, com seus caminhos.

| Grupo | Caminhos em `tests/` | Python 3.10.12 | Python 3.12.3 |
|---|---|---|---|
| Tool | `infrastructure/tools/test_order_lookup_tool.py` | 26 (0,04 s) | 26 (0,04 s) |
| ParameterAdapter e ToolResultConverter | `infrastructure/tools/test_order_lookup_capability.py` | 23 (0,03 s) | 23 (0,03 s) |
| `ToolInvocationPort` | `integration/test_order_lookup_invocation.py` | 24 (0,56 s) | 24 (0,61 s) |
| Fluxo pelo Tool Engine | `integration/test_order_lookup_flow.py` | 35 (0,58 s) | 35 (0,61 s) |
| Providers | `infrastructure/data` | 161 (1,14 s) | 161 (1,11 s) |
| ToolRunner, porta e Tool Engine | `core/tools`, `integration/test_tool_flow.py` | 351 (0,92 s) | 351 (0,87 s) |
| Isolamento | `test_core_isolation.py`, `test_modules_isolation.py`, `test_data_isolation.py`, `test_tools_isolation.py` | 19 (0,61 s) | 19 (0,65 s) |

## 10. Suíte completa

| | Aprovados | Reprovados | Ignorados | Duração |
|---|---|---|---|---|
| Linha de base, nas duas versões | 1637 | 0 | 1 | — |
| Python 3.10.12 | 1668 | 0 | 1 | 11,82 s |
| Python 3.12.3 | 1668 | 0 | 1 | 11,30 s |

A diferença são os 31 testes novos. O ignorado é a chamada real à OpenAI. Foram injetados 41 defeitos em cópias externas, dez deles na nova validação, e todos foram detectados.

## 11. Revisão arquitetural

- **ADR-013:** a entrada inválida retorna `ToolFailureResult` nos dois caminhos. A ADR também diz que falhas de validação não provocam a execução da Tool. Aqui, `execute` é chamado, mas encerra antes de qualquer I/O, porque `ParameterSpec` não expressa essa restrição.
- **ADR-016:** a falha não é repetida, mesmo com retry habilitado.
- **ADR-034:** a Tool continua conhecendo somente a porta e os contratos.
- **Core:** sem alteração. Também não mudaram o contrato de pedidos, os Providers, a composição e as ADRs.

## 12. Atualizações documentais

- **Relatório da Parte 6 e registro da Sprint 7:** correção registrada; S7-07 passou para as limitações resolvidas, com seu histórico.
- **Estado do projeto:** resultado da suíte e lista de limitações abertas.
- **Tool Result Contract e Tool Engine:** a tabela de códigos passou a incluir a Tool como produtora de `invocation.invalid_parameters`.
- **Estrutura do projeto:** novo arquivo de testes.
- **Sem necessidade de alteração:** README, planejamento das Sprints e matriz de dependências.

A tabela equivalente da ADR-010 cita somente o ParameterAdapter e o ToolRunner e não foi alterada. O Tool Result Contract é a referência atual.

## 13. Estado do Git

Branch `feature/data-provider`, a partir de `e3dd254`. A correção foi entregue para revisão sem commit nem push; a publicação na branch foi autorizada depois pelo responsável pelo projeto, sem aprovação da Parte 6. Não havia alterações anteriores a preservar.

## 14. Limitações remanescentes

S7-08 a S7-10, no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos), fora do escopo desta correção.

## 15. Conclusão

**Pronta para nova revisão.** A correção é restrita à Tool e cobre os dois caminhos de execução. A aprovação da Parte 6 depende dessa revisão, e a Parte 7 não foi iniciada.
