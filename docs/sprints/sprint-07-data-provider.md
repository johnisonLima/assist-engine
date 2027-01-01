# Sprint 7 — Data Provider

- **Fase:** 5 — Providers
- **Estado:** Concluída; Partes 1 a 7 concluídas e aprovadas
- **Conclusão registrada em:** 2027-01-01
- **Pergunta orientadora:** O domínio consegue acessar dados sem depender da tecnologia?
- **Decisão:** [ADR-034](../adr/ADR-034-data-access-boundary-and-provider-architecture.md), que define escopo, papéis, localização e itens fora do escopo.

O objetivo e as missões estão no [planejamento](README.md#sprint-7--data-provider). Este documento registra a execução.

## Registro de execução

| Parte | Objetivo | Estado | Registro |
|---|---|---|---|
| 1 | Análise arquitetural e levantamento de necessidades | Concluída | Contexto e alternativas da ADR-034 |
| 2 | Formalização das decisões | Concluída e aprovada | ADR-034; commit `7030005` |
| 3 | Contrato: modelo, Repository e exceção da fronteira | Concluída e aprovada | `system/src/modules/orders/`; commit `d84074e` |
| 4 | Extração da conexão SQLite, sem mudança de comportamento da memória | Concluída e aprovada | [Relatório da Parte 4](../reports/sprint-7/part-4-implementation-report.md) |
| 5 | Providers SQLite e InMemory | Concluída e aprovada | [Relatório da Parte 5](../reports/sprint-7/part-5-implementation-report.md) |
| 6 | Tool concreta, composição e fluxo integrado | Concluída e aprovada | [Relatório da Parte 6](../reports/sprint-7/part-6-implementation-report.md); [encerramento](#encerramento-da-parte-6) |
| 7 | Validação final e documentação | Concluída e aprovada | [Relatório da Parte 7](../reports/sprint-7/part-7-final-validation-report.md) |

A Parte 3 criou `Order`, `IOrderRepository` e `OrderRepositoryError`, sem implementação da porta. O caso de pedidos é somente uma referência para validar a arquitetura.

A Parte 4 extraiu do `SQLiteMemoryProvider` a conexão compartilhada `SQLiteConnection` e acrescentou o modo `read_only=True`, usado pelos Providers de dados.

A Parte 5 implementou a porta em `infrastructure/data/`, com `SQLiteOrderRepository` e `InMemoryOrderRepository`, verificados pela mesma suíte de contrato, inclusive com dados inválidos. Ambos validam o registro durante `find_by_id`, e um registro inválido ou repetido não afeta a consulta aos demais.

A Parte 6 criou `OrderLookupTool`, seus adapters e `compose_order_lookup`. A consulta de pedido percorre o fluxo real, da mensagem à resposta, com os mesmos resultados nos dois Providers e sem alteração no fluxo do Core. A correção do S7-07 acrescentou a `ParameterSpec` restrições de valor, declaradas pela Tool e verificadas pelo ToolRunner.

A Parte 7 auditou a Sprint inteira, sem encontrar defeito de código. A pergunta orientadora foi respondida positivamente para o caso de referência. A classificação é B, pronta com ressalvas: a limitação S7-11, identificada na auditoria, foi aceita na [aprovação](#encerramento-da-sprint).

## Testes

| Etapa | Aprovados | Reprovados | Ignorados |
|---|---|---|---|
| Antes da Sprint | 1249 | 0 | 1 |
| Parte 3 | 1276 | 0 | 1 |
| Parte 4 | 1392 | 0 | 1 |
| Parte 5, primeira versão | 1492 | 0 | 1 |
| Parte 5, após os ajustes de equivalência | 1553 | 0 | 1 |
| Parte 6, primeira versão | 1637 | 0 | 1 |
| Parte 6, após a primeira correção do S7-07 | 1668 | 0 | 1 |
| Parte 6, após a correção arquitetural do S7-07 | 1705 | 0 | 1 |
| Parte 7, validação final | 1705 | 0 | 1 |

Os resultados são iguais em Python 3.10.12 e em 3.12.3. O teste ignorado é a chamada real à OpenAI ([S5-03](sprint-05-memory-provider.md#s5-03)).

## Limitações e riscos

S5-06, S5-13 e S7-01 a S7-05 se referem à `SQLiteConnection`; S7-08 a S7-11, à consulta de pedido. Todas foram revistas na [Parte 7](../reports/sprint-7/part-7-final-validation-report.md#11-auditoria-das-limitações).

| ID | Limitação | Classificação | Consequência ou ação |
|---|---|---|---|
| [S5-06](sprint-05-memory-provider.md#s5-06) | Espera de até cerca de 5 s por comando com o banco bloqueado; o cancelamento só é entregue ao fim da chamada em andamento. | Risco técnico | Aberta. Vale também para a consulta de pedidos. |
| [S5-13](sprint-05-memory-provider.md#s5-13) | Uso do atributo privado `_tx` do `aiosqlite`. | Dependência de implementação | Aberta. Versão limitada a `<0.23`; revalidar antes de ampliar. |
| S7-01 | O arquivo pode mudar fisicamente em uma leitura protegida, por recuperação do journal ou checkpoint do WAL. Em WAL, a leitura cria `-wal` e `-shm`, se ausentes. | Limitação conhecida | Os dados confirmados não mudam. O processo precisa de permissão de escrita no arquivo. |
| S7-02 | O objeto `sqlite3` interno não é protegido. Ele é alcançável por atributos privados e pela propriedade pública `connection` dos cursores do `aiosqlite`. | Limitação conhecida | Adapters não devem usar esse objeto. A proteção evita escrita acidental; não é barreira contra código deliberado. |
| S7-03 | Uma extensão nativa carregada fora da API da conexão não é barrada. | Limitação conhecida | Exige acesso ao objeto interno (S7-02). |
| S7-04 | O `backup` iniciado por uma conexão que não seja `SQLiteConnection`, ou que receba o objeto interno como destino, pode sobrescrever o banco protegido. | Limitação conhecida | As duas formas foram reproduzidas em auditoria. Nenhum código do projeto usa `backup`. |
| S7-05 | No modo protegido, todo PRAGMA é recusado, inclusive os de consulta. `iterdump` e tabelas virtuais que usam PRAGMA, como as do FTS5, não funcionam. | Restrição intencional de segurança | Se um consumidor precisar de um PRAGMA de consulta, avaliar sua inclusão na lista de permissões. |
| S7-08 | A causa de `orders.lookup_failed` não é registrada em log, e o código não aparece na resposta. | Limitação conhecida | O subsistema de Tools não registra falhas controladas. Avaliar junto com a observabilidade. |
| S7-09 | A falha da consulta nunca é repetida, mesmo a transitória, porque `OrderRepositoryError` não distingue as causas. | Decisão de implementação | Permitir retry exigiria essa distinção no contrato da porta. |
| S7-10 | Os dados da Tool são um objeto tipado, e não um `Mapping`; por isso, uma etapa seguinte de ToolFlow não pode lê-los por `FromStep`. | Limitação conhecida | Nenhum ToolFlow usa a Tool. |
| S7-11 | Nenhum código de `src/` constrói um Provider de dados nem lê sua configuração, responsabilidade que a ADR-034 atribui à Composition Root. `compose_order_lookup` recebe o Provider pronto. | Limitação conhecida | Não há processo executável que leia a configuração. Definir quando houver canal de entrada. Aceita pelo responsável pelo projeto em 2027-01-01; permanece aberta. |

### Resolvidas

| ID | Limitação | Resolução |
|---|---|---|
| S7-06 | `InMemoryOrderRepository` aceitava pedido com texto sem representação em UTF-8, que o SQLite não poderia fornecer. | Resolvida na Parte 5: os dois Providers aplicam a mesma validação, no mesmo momento, durante a consulta ([detalhes](../reports/sprint-7/part-5-implementation-report.md#5-correção-da-divergência-s7-06)). |
| S7-07 | Pela `ToolInvocationPort`, um `order_id` vazio ou só com espaços chegava ao Repository e levantava `ValueError`, em vez de retornar `invocation.invalid_parameters`, contrariando a ADR-013. Registrada como limitação na primeira versão da Parte 6, no commit `e3dd254`. | Corrigida na Parte 6, em duas etapas. A [primeira](../reports/sprint-7/part-6-s7-07-correction-report.md), no commit `7529afc`, recusava o valor dentro de `execute`; a revisão apontou que a ADR-013 não permite executar a Tool. Na [correção arquitetural](../reports/sprint-7/part-6-s7-07-architectural-correction-report.md), a Tool declara a restrição, e o ToolRunner a verifica antes da execução, nos dois caminhos. Essa é a solução definitiva, publicada no commit `bf041d9` e aprovada em 2027-01-01. |

## Encerramento da Parte 6

Aprovada pelo responsável pelo projeto em 2027-01-01, após revisão arquitetural independente.

- **Objetivo:** validar o acesso a dados de ponta a ponta, com uma Tool concreta, sua composição e o fluxo integrado.
- **Tool concreta:** `OrderLookupTool`, com `OrderLookupParameterAdapter` e `OrderLookupResultConverter`, em `infrastructure/tools/`.
- **Integração com o Repository:** a Tool recebe `IOrderRepository` por injeção e não conhece o Provider.
- **Composição:** `compose_order_lookup`, no Composition Root, aceita qualquer implementação da porta.
- **Fluxo integrado:** verificado pelo Tool Engine e pela `ToolInvocationPort`, com os Providers InMemory e SQLite.
- **Correção arquitetural do S7-07:** a primeira correção (`7529afc`) foi substituída pela definitiva, publicada no commit `bf041d91a32a6ad8c95ca4ca2560ca9a7018b196`. O histórico está em [Resolvidas](#resolvidas).
- **Resultado da revisão independente:** confirmou a aderência à ADR-013, a validação compartilhada pelos dois caminhos, a não execução da Tool com parâmetros inválidos, a ausência de validação duplicada e de dependências indevidas entre Core e domínio, e a preservação dos contratos existentes.

### Checklist

**Arquitetura**

- [x] ADR-034 respeitada.
- [x] ADR-013 respeitada.
- [x] Tool depende da interface Repository.
- [x] Provider concreto isolado na infraestrutura.
- [x] Composition Root responsável pela composição.
- [x] Core independente do domínio de pedidos.
- [x] Validação anterior à execução da Tool.
- [x] Tool Engine e `ToolInvocationPort` compartilham o ToolRunner.
- [x] S7-07 resolvido.

**Implementação**

- [x] Tool concreta implementada.
- [x] Adapter e conversor implementados.
- [x] Composition Root integrado.
- [x] Fluxo integrado validado.
- [x] Providers InMemory e SQLite utilizados nos testes.

**Testes** — execução local pelo agente, não em CI

- [x] Python 3.10.12: 1705 aprovados, 0 reprovados, 1 ignorado.
- [x] Python 3.12.3: 1705 aprovados, 0 reprovados, 1 ignorado.
- [x] 31 defeitos injetados, todos detectados na rodada final.
- [x] `git diff --check` aprovado.

**Git** — branch `feature/data-provider`

- [x] Commit da correção arquitetural identificado: `bf041d91a32a6ad8c95ca4ca2560ca9a7018b196`.
- [x] Correção arquitetural publicada.
- [x] Registro formal de aprovação commitado, no commit que introduz este checklist.
- [x] Registro formal de aprovação publicado, com o push desse mesmo commit.

## Encerramento da Sprint

A Parte 7 e a Sprint 7 foram aprovadas pelo responsável pelo projeto em 2027-01-01, com aceitação explícita da S7-11. A validação foi publicada no commit `92f4878eff0f6d91d9bcf0d66d4b4a4c507ae540`.

- **Resposta à pergunta orientadora:** sim. O domínio acessa dados sem depender da tecnologia, no caso de referência: consulta por identificador, somente de leitura.
- **Entrega:** camada de dados desacoplada do Core, com porta do domínio, dois Providers equivalentes, Tool consumidora e composição.
- **Evidências e checklist:** [relatório da Parte 7](../reports/sprint-7/part-7-final-validation-report.md#16-checklist-de-encerramento).
- **Limitações:** as registradas em [Limitações e riscos](#limitações-e-riscos) permanecem abertas, exceto as resolvidas.
