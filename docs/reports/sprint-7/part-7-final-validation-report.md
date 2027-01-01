# Relatório de Validação Final — Sprint 7, Parte 7

**Data:** 2027-01-01
**Branch:** `feature/data-provider`
**Commit auditado:** `5b11f97353f9adcf44f4392b2fefc696b34cb1fd`
**Classificação:** B — Pronta com ressalvas
**Estado:** Aprovada pelo responsável pelo projeto em 2027-01-01, com a S7-11 aceita

## 1. Objetivo

Verificar, com evidências, se a Sprint 7 responde à sua pergunta orientadora: **o domínio consegue acessar dados sem depender da tecnologia?**

Cada conclusão indica a origem da evidência:

| Marca | Significado |
|---|---|
| **E** | Executada nesta auditoria |
| **A** | Análise estática do código ou do diff nesta auditoria |
| **H** | Histórica, de relatório anterior |
| **I** | Inferência arquitetural |

As execuções foram locais, feitas pelo agente. O repositório não tem CI configurado.

## 2. Estado inicial do Git

- HEAD local e remoto em `5b11f97`; working tree limpo; nenhum stash.
- `main` remota em `2083549`, sem alteração durante a Sprint.
- A Sprint soma 15 commits sobre `main`, até o commit auditado.

## 3. Revisão documental

Lidos: ADRs 013, 016 e 034; registro da Sprint; planejamento das Sprints; estado do projeto; estrutura; Tool Result Contract; Tool Engine; e os relatórios das Partes 4, 5 e 6 e das duas correções do S7-07. Os relatórios da Parte 6 e da correção arquitetural foram lidos em parte no registro da aprovação da Parte 6, na mesma data, e em parte nesta auditoria.

Os documentos descrevem o código publicado, exceto nos pontos da seção 12.

## 4. Matriz de rastreabilidade

| Decisão ou requisito | Fonte | Implementação | Teste ou evidência | Estado |
|---|---|---|---|---|
| Porta específica por domínio, sem `IDataProvider` | ADR-034, Papéis | `modules/orders/order_repository.py` | `test_contract_exposes_only_the_approved_operation` (E) | Atendido |
| Operação assíncrona e somente de leitura | ADR-034, Operações e falhas | `IOrderRepository.find_by_id` | `test_contract_operation_is_asynchronous_and_typed`; sonda de 22 comandos recusados (E) | Atendido |
| Modelo imutável e validado | ADR-034, Responsabilidades | `modules/orders/order.py` | `test_order_is_immutable`, `test_order_rejects_*` (E) | Atendido |
| Ausência distinta de falha | ADR-034, Operações e falhas | `None` na porta; `OrderLookupData(order=None)` na Tool | `test_absent_order_is_an_explicit_success` (E) | Atendido |
| Erros da tecnologia convertidos, sem dados na mensagem | ADR-034, Operações e falhas | `sqlite_order_repository.py`, `validation.py` | `test_logs_never_expose_order_data_or_the_path`; sonda com 8 falhas (E) | Atendido |
| Exceções inesperadas se propagam | ADR-034, Operações e falhas | `except` restrito em Provider e Tool | `test_unexpected_exception_is_propagated`, `test_unexpected_exception_propagates` (E) | Atendido |
| Dois Providers sob o mesmo contrato | ADR-034, Primeiros Providers | `infrastructure/data/` | `test_order_repositories.py`; sonda diferencial (E) | Atendido |
| Esquema preexistente; nada é criado | ADR-034, Esquema | `mode=rw` e modo somente leitura | `test_missing_file_is_a_failure_and_is_not_created`, `test_missing_structure_*` (E) | Atendido |
| Conexão única, sem SQL nem modelo | ADR-034, Conexão SQLite | `infrastructure/sqlite_connection.py` | `test_connection_knows_no_adapter_domain_or_core` (E) | Atendido |
| Memória sem mudança de comportamento | ADR-034, Conexão SQLite | `infrastructure/memory/sqlite_provider.py` | 155 testes de memória (E); diff dos testes (A) | Atendido |
| Tool sem SQL, tecnologia ou Provider | ADR-034, Consumo | `order_lookup_tool.py` | `test_the_tool_knows_only_the_tool_contracts_and_the_domain` (E) | Atendido |
| Direção das dependências | ADR-034, Fronteiras de dependência | Todo o `src/` | Seção 9 (E) | Atendido |
| Composition Root conecta os componentes | ADR-034, Localização | `compose_order_lookup` | `test_providers_are_interchangeable` (E) | Atendido |
| Composition Root lê a configuração e constrói o Provider | ADR-034, Responsabilidades e Primeiros Providers | Não há configuração de dados; quem chama constrói o Provider | Busca em `src/` (A) | **Parcial: S7-11** |
| Restrições no contrato de entrada, sem duplicação | ADR-013, Contratos de entrada | `ParameterSpec.constraints`, `NON_BLANK_TEXT` | `test_tool_does_not_repeat_the_validation_of_the_runner` (E) | Atendido |
| Falha de validação não executa a Tool | ADR-013, Falhas de invocação | `ToolRunner.run` | Zero execuções nos dois caminhos (E) | Atendido |
| Mecanismo único para Tool Engine e porta | ADR-013, Mecanismo compartilhado | `invocation.py` delega ao ToolRunner | `test_order_lookup_invocation.py`, `test_order_lookup_flow.py` (E) | Atendido |
| Retry desabilitado por padrão; falha inelegível não repete | ADR-016 | `RetryPolicy()`, `retryable=False` | `test_known_failure_is_never_repeated`; sonda com 5 tentativas permitidas e 1 consulta (E) | Atendido |
| Repository e Provider sem retry | ADRs 016 e 034 | Nenhum laço de repetição | `test_busy_database_is_a_failure_without_retry` (E) | Atendido |
| Sem dependência nova | Restrições da Sprint | `pyproject.toml` | Diff vazio contra `main` (A) | Atendido |

## 5. Auditoria arquitetural

**Domínio.** `Order` é imutável e recusa campo não textual ou vazio. `IOrderRepository` é uma ABC assíncrona, com uma única operação. `OrderRepositoryError` é a exceção da fronteira. (E, A)

**Mudança no Core.** A ADR-034 relaciona, entre as consequências, que o Core permanece inalterado. Isso vale para a fronteira de dados, mas a correção do S7-07 acrescentou ao Core `ParameterConstraint` e a verificação no ToolRunner. Não há contradição: o mecanismo é genérico, não conhece pedidos e implementa o que a ADR-013 já exigia. A ADR-034 não precisa mudar. (A, I)

## 6. Auditoria dos Providers

- **Contrato.** Os dois implementam `IOrderRepository` e não oferecem outra operação pública. (E)
- **Equivalência.** Além da suíte comum, uma sonda gerou 150 conjuntos de registros, com repetições, espaços Unicode, caractere nulo, aspas e texto sem UTF-8 válido. Em 2712 consultas, os dois produziram o mesmo retorno ou a mesma exceção, com a mesma mensagem: **nenhuma divergência**, em ambas as versões do Python. (E)
- **Exposição de dados.** Em 8 falhas conhecidas, mensagem, causa e contexto não continham identificador, status ou caminho. Os logs em nível DEBUG também não. (E)
- **Momento da validação.** Ocorre na consulta, somente sobre o registro consultado. (E)

Diferenças próprias da tecnologia, como arquivo ausente ou banco bloqueado, só existem no SQLite e seguem a mesma exceção do contrato.

## 7. Auditoria da conexão SQLite

- **Proteção.** Foram recusados 22 comandos de escrita, DDL, PRAGMA, `ATTACH`, `VACUUM`, reserva do banco e `load_extension`, sem mudar o arquivo nem criar outros. Também foram recusados os três métodos herdados que contornariam o authorizer e o `backup` de outra `SQLiteConnection`. (E)
- **Encerramento.** Nenhuma thread restou após falha, espera e cancelamento. (E)
- **Uso.** `SQLiteOrderRepository` sempre abre com `read_only=True`. (E)
- **Memória.** Nos testes, mudaram apenas as duas linhas que citavam nomes internos movidos para a conexão. Nenhum arquivo de teste foi removido na Sprint. (A)

## 8. Auditoria da Tool e da composição

Fluxo completo, do Orchestrator ao Provider, e invocação pela porta, com resultados iguais nos dois Providers (E):

| Entrada | Resposta pelo fluxo | `ToolResult` pela porta | Execuções da Tool, em cada caminho |
|---|---|---|---|
| Pedido existente | `Pedido 7: enviado` | Sucesso, com o pedido | 1 |
| Pedido inexistente | `Pedido não encontrado.` | Sucesso, com `order=None` | 1 |
| Registro repetido | `Não foi possível consultar o pedido.` | `orders.lookup_failed` | 1 |
| Só espaços | `Não foi possível consultar o pedido.` | `invocation.invalid_parameters` | **0** |

Pela porta, parâmetro ausente, de outro tipo, `None`, desconhecido ou vazio também resultou em `invocation.invalid_parameters`, sem executar a Tool.

`compose_order_lookup` depende somente da porta e recusa outro tipo de objeto. A escolha do Provider fica com quem a chama (S7-11).

## 9. Auditoria de isolamento

Além dos testes estáticos, cada um dos 62 módulos foi importado em um processo próprio, para verificar o que é carregado direta ou **indiretamente**.

| # | Verificação | Resultado | Evidência |
|---|---|---|---|
| 1 | Core não importa `modules` | Confirmado | `test_core_isolation.py` e importação isolada (E) |
| 2 | Core não importa infraestrutura de dados | Confirmado | Idem (E) |
| 3 | Domínio não importa Providers | Confirmado | `test_modules_isolation.py` e importação isolada (E) |
| 4 | Tool não depende da conexão | Confirmado | `test_tools_isolation.py` e importação isolada (E) |
| 5 | Tool não depende de SQL | Confirmado | SQL só em `sqlite_order_repository.py` e `sqlite_provider.py` (A) |
| 6 | Providers dependem do domínio, não o contrário | Confirmado | `test_data_isolation.py` e importação isolada (E) |
| 7 | Composition Root é o ponto de composição | Confirmado, com a ressalva S7-11 | `test_only_the_composition_root_knows_the_concrete_tools` (E) |
| 8 | Sem ciclos de importação | Confirmado | `test_project_modules_have_no_import_cycles` (E) |
| 9 | Sem violação indireta | Confirmado | 51 verificações, nenhuma violação (E) |
| 10 | Os testes detectam violações | Confirmado, com uma exceção | 16 violações injetadas, todas detectadas (E) |

**Exceção do item 10.** Os testes leem comandos `import` e não percebem uma importação dinâmica, como `importlib.import_module`. Uma violação desse tipo foi injetada e passou. Não há importação dinâmica em `src/`. (E, A)

## 10. Resultados dos testes

Ambientes existentes, fora do repositório e sem alteração: Linux, SQLite 3.45.1, aiosqlite 0.22.1 e pytest 9.2.0. Comando, a partir de `system/`, com o interpretador de cada ambiente:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -rs -p no:cacheprovider tests
```

| Suíte completa | Aprovados | Reprovados | Ignorados | Duração |
|---|---:|---:|---:|---:|
| Python 3.10.12 | 1705 | 0 | 1 | 19,19 s |
| Python 3.12.3 | 1705 | 0 | 1 | 17,48 s |

A contagem é igual à esperada. Saída do ignorado, nas duas versões:

```text
SKIPPED [1] tests/integration/test_ai_flow.py:118: chamada real à OpenAI: defina ASSIST_ENGINE_LIVE_TESTS=1
```

Grupos, com o mesmo comando e seus caminhos. Eles se sobrepõem, e as contagens são iguais nas duas versões. Nenhum teste foi reprovado.

| Grupo | Caminhos em `tests/` | Aprovados | 3.10.12 | 3.12.3 |
|---|---|---:|---:|---:|
| Modelo do domínio | `modules/orders/test_order.py` | 17 | 0,06 s | 0,04 s |
| Repository | `modules/orders/test_order_repository.py` | 8 | 0,04 s | 0,05 s |
| Providers | `infrastructure/data` | 161 | 2,40 s | 2,17 s |
| Equivalência | `infrastructure/data/test_order_repositories.py` | 106 | 0,82 s | 0,81 s |
| Conexão SQLite | `infrastructure/test_sqlite_connection.py` | 116 | 3,07 s | 2,94 s |
| Tool, adapter e conversor | `infrastructure/tools/test_order_lookup_tool.py`, `test_order_lookup_capability.py` | 50 | 0,13 s | 0,13 s |
| Tool Engine | `core/tools/test_tool_engine.py`, `integration/test_tool_flow.py` | 43 | 1,09 s | 1,07 s |
| `ToolInvocationPort` | `core/tools/test_invocation.py`, `integration/test_order_lookup_invocation.py` | 37 | 0,60 s | 0,59 s |
| ToolRunner e contratos | `core/tools/test_runner.py`, `test_contracts.py` | 189 | 0,19 s | 0,16 s |
| Composição da consulta | `integration/test_order_lookup_flow.py`, `-k "composition or binding"` | 7 | 0,48 s | 0,49 s |
| Fluxo da consulta | `integration/test_order_lookup_flow.py` | 41 | 0,61 s | 0,60 s |
| Integração | `integration` | 204, e 1 ignorado | 3,34 s | 3,04 s |
| Isolamento | `core/test_core_isolation.py`, `modules/test_modules_isolation.py`, `infrastructure/data/test_data_isolation.py`, `infrastructure/tools/test_tools_isolation.py` | 19 | 0,62 s | 0,66 s |
| Regressão da memória | `infrastructure/memory`, `core/memory`, `integration/test_memory_flow.py` | 155 | 5,75 s | 5,40 s |

**Defeitos injetados**, em cópias externas, com Python 3.12.3 (E):

- 31 da correção do S7-07, repetidos: todos detectados.
- 45 novos, sobre domínio, Providers, conexão, Tool, composição e isolamento: 44 detectados. O outro é a importação dinâmica descrita na seção 9.

**Problemas durante a auditoria.** As primeiras versões das sondas tinham erros próprios, como nomes de API incorretos e um caso de ciclo que não formava ciclo. Foram corrigidas e reexecutadas; nenhum erro era do projeto.

## 11. Auditoria das limitações

| ID | Situação | Evidência nesta auditoria | Registro |
|---|---|---|---|
| S5-06 | Continua válida | Espera de 5,0 s com o banco bloqueado; cancelamento pedido aos 0,3 s entregue aos 5,0 s (E) | Correto |
| S5-13 | Continua válida | `_tx` usado em `SQLiteConnection.stop`; `aiosqlite<0.23` em `pyproject.toml` (A) | Correto |
| S7-01 | Continua válida | Leitura em WAL criou `-wal` e `-shm`; recuperação do journal mudou o arquivo e preservou os dados confirmados (E) | Correto |
| S7-02 | Continua válida | Escrita concluída por `cursor.connection` (E) | Correto |
| S7-03 | Continua válida | Pelo objeto interno, o carregador nativo foi acionado e falhou só por falta do arquivo (E); nenhuma extensão real foi carregada, por falta dos cabeçalhos do SQLite (I) | Correto |
| S7-04 | Continua válida | Banco protegido sobrescrito nas duas formas descritas (E) | Evidência complementada: antes, só uma forma constava como reproduzida |
| S7-05 | Continua válida | PRAGMA de consulta, `pragma_table_info`, `iterdump` e FTS5 recusados (E) | Correto |
| S7-07 | Resolvida | Zero execuções da Tool com parâmetro inválido, nos dois caminhos (E) | Correto, entre as resolvidas |
| S7-08 | Continua válida | Nenhum registro em log; código ausente do conteúdo da resposta (E) | Correto |
| S7-09 | Continua válida | Uma consulta, com até 5 tentativas permitidas (E) | Correto |
| S7-10 | Continua válida | `FromStep` resultou em `tool_flow.parameter_resolution_failed` (E) | Correto |
| **S7-11** | **Nova** | Nenhum código de `src/` constrói um Provider de dados nem lê sua configuração (A) | Acrescentada |

**S7-11.** A ADR-034 atribui à Composition Root ler a configuração e construir os componentes, e prevê configuração própria para os dados. `compose_order_lookup` recebe o Provider pronto. O relatório da Parte 6 já explicava a ausência de configuração, por não haver processo executável que a leia, mas isso não constava entre as limitações. Não é um defeito: a fronteira e a substituição funcionam e estão testadas. A construção em produção fica para quando houver um canal de entrada, prevista a partir da Sprint 8.

Nenhuma limitação foi encerrada.

## 12. Inconsistências encontradas

| # | Documento | Inconsistência | Evidência |
|---|---|---|---|
| 1 | `project-status.md` | Providers de pedidos "sem consumidores", com Tool e composição "pendentes" | `OrderLookupTool` e `compose_order_lookup` existem desde `e3dd254` |
| 2 | `project-status.md` | Nenhum componente enviaria mensagens com o papel SYSTEM | `ai_engine.py` as envia quando Knowledge está habilitado |
| 3 | `12-dependencies/06-by-component/08-ai-engine.md` | O AI Engine ainda não consumiria a porta de Knowledge | `ai_engine.py` a consome desde a Sprint 6 |
| 4 | `07-project-structure.md` | Três arquivos de teste da Sprint 6 ausentes da árvore e um trecho de código sem fechamento | Comparação com os arquivos versionados |
| 5 | `docs/sprints/README.md` | Sprint 6 ausente da lista de registros das Sprints concluídas | `sprint-06-rag.md` existe, com estado Concluída |
| 6 | Registro da Sprint 7 | S7-11 não registrada; evidência incompleta em S7-04 | Seção 11 |

Os itens 2 a 5 são anteriores à Sprint 7. Nenhum defeito de código foi encontrado.

## 13. Correções realizadas

Somente documentais. Os seis itens acima foram corrigidos pontualmente, e o estado da Parte 7 foi atualizado no registro da Sprint, no planejamento, no estado do projeto e na estrutura. Código, testes, dependências e ADRs não foram alterados.

Foram verificados 757 links internos no commit auditado, sem quebras, e todos os SHAs citados nos documentos da Sprint existem. Textos históricos dos relatórios foram preservados.

## 14. Pendências

- **Abertas após a aprovação:** S7-11, aceita, e as demais limitações abertas do [registro da Sprint](../../sprints/sprint-07-data-provider.md#limitações-e-riscos).
- **Antes do uso com dados reais:** a ADR-034 exige decisão sobre autorização de acesso e proteção em repouso.
- **Observação sobre testes:** os de isolamento não detectam importação dinâmica (seção 9).
- **Observação sobre o `README.md`:** o roadmap inicial mantém todos os itens desmarcados, inclusive os já entregues. É anterior à Sprint e não foi alterado.

## 15. Conclusão

**Sim: o domínio acessa dados sem depender da tecnologia.** O domínio define a porta e não carrega nenhuma tecnologia de persistência, nem indiretamente. Dois Providers de naturezas diferentes se substituem sem mudança no domínio, na Tool ou no Core, com resultados iguais.

A resposta vale para o caso de referência: uma consulta por identificador, somente de leitura e exercitada em testes, porque ainda não há canal de entrada.

**Classificação: B — Pronta com ressalvas.** Não há defeito bloqueador. A classificação não é A porque uma responsabilidade prevista na ADR-034, a configuração e a construção do Provider pela Composition Root, ainda não foi exercida (S7-11) e precisa ser aceita explicitamente.

A classificação é a da entrega. Em 2027-01-01, o responsável pelo projeto aceitou a S7-11 e aprovou a Parte 7 e a [Sprint 7](../../sprints/sprint-07-data-provider.md#encerramento-da-sprint).

## 16. Checklist de encerramento

**Arquitetura**

- [x] ADR-034 atendida, com a ressalva S7-11.
- [x] ADR-013 atendida.
- [x] ADR-016 atendida.
- [x] Fronteira entre domínio e infraestrutura preservada.
- [x] Core independente do domínio.
- [x] Providers desacoplados.
- [x] Composition Root correto, com a ressalva S7-11.
- [x] Ausência de ciclos.
- [x] Ausência de dependências indevidas.

**Implementação**

- [x] Repository conforme contrato.
- [x] Provider SQLite conforme contrato.
- [x] Provider InMemory conforme contrato.
- [x] Equivalência dos Providers.
- [x] Conexão SQLite conforme contrato.
- [x] Tool concreta conforme contrato.
- [x] Fluxo integrado validado.
- [x] S7-07 resolvido.

**Testes** — execução local, não em CI

- [x] Python 3.10.12.
- [x] Python 3.12.3.
- [x] Suíte completa.
- [x] Testes de integração.
- [x] Testes de isolamento.
- [x] Testes de equivalência.
- [x] Regressão.
- [x] Resultados documentados.

**Documentação**

- [x] ADRs coerentes.
- [x] Arquitetura coerente.
- [x] Estrutura do projeto coerente.
- [x] Relatórios coerentes.
- [x] Limitações registradas.
- [x] Estado da Sprint atualizado.
- [x] Estado geral do projeto atualizado.
- [x] Referências verificadas.

**Git**

- [x] Branch correta.
- [x] Base reconciliada com o remoto.
- [x] Nenhuma alteração preexistente descartada.
- [x] `git diff --check`.
- [x] Diff revisado.
- [x] Commit da validação criado: o que introduz este relatório.
- [x] Push realizado, desse mesmo commit.
- [x] Working tree limpo após o commit.

**Aprovação**

- [x] Parte 7 e Sprint 7 aprovadas pelo responsável pelo projeto.
