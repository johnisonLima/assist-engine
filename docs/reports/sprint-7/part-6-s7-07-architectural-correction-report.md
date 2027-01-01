# Relatório de Correção Arquitetural — S7-07 (Sprint 7, Parte 6)

**Data:** 2026-12-31
**Commit-base:** `7529afca82148a58343caaa7f27b405b10de0aff`, em `feature/data-provider`
**Commit da correção:** `bf041d91a32a6ad8c95ca4ca2560ca9a7018b196`
**Estado:** Publicada; aprovada com a Parte 6 em 2027-01-01

## 1. Contexto

A [primeira correção do S7-07](part-6-s7-07-correction-report.md) fez a `OrderLookupTool` recusar o identificador vazio dentro de `execute`. O Repository deixou de ser chamado, mas a revisão independente apontou uma divergência com a [ADR-013](../../adr/ADR-013-tool-invocation-port.md).

## 2. Problema arquitetural

A ADR-013 determina que:

- cada Tool declara em seu contrato de entrada os parâmetros, tipos, obrigatoriedade, **restrições e validações**;
- o mesmo contrato vale para o Tool Engine e a `ToolInvocationPort`, sem definições duplicadas por consumidor;
- falhas de validação **não provocam a execução da Tool** nem novas tentativas.

`ParameterSpec` só declarava nome, tipo e obrigatoriedade. Sem ter onde declarar a restrição de valor, a regra ficou em dois lugares: no `ParameterAdapter` e em `execute`.

## 3. Diagnóstico

No commit-base, com os componentes reais e um contador em `OrderLookupTool.execute`, em Python 3.10.12 e 3.12.3:

| Caminho | `""`, `"   "` e `"\n\t"` | `execute` chamado |
|---|---|---|
| `ToolInvocationPort` | `invocation.invalid_parameters` | **1 vez** |
| Tool Engine | `invocation.invalid_parameters` | 0; recusado pelo adapter |

A falha retornada era correta. O ponto da recusa, não.

## 4. Alternativas avaliadas

Análise concluída antes da implementação.

- **A1 — Opção fechada em `ParameterSpec`**, como `allow_blank=False`. O Core conhece cada restrição possível.
- **A2 — Restrições declaradas em `ParameterSpec`.** Cada restrição tem uma descrição e um predicado síncrono fornecidos pela Tool. O Core conhece somente o mecanismo.
- **B — Validador independente**, como um método `validate` na Tool, chamado pelo ToolRunner antes de `execute`.
- **C1 — Tipo especializado em `expected_type`**, uma classe cujo `isinstance` só aceita texto não vazio.
- **C2 — Validação em `ToolInvocationPortAdapter`.**

## 5. Comparação

| Critério | A1 | A2 | B | C1 | C2 |
|---|---|---|---|---|---|
| Recusa antes de `execute` | Sim | Sim | Sim | Sim | Sim |
| Aderência à ADR-013 | Parcial: só as restrições previstas pelo Core | Sim | Sim | Sim | Não: cria uma segunda validação |
| Isolamento e independência de domínio | Sim | Sim | Sim | Sim | Não: a porta conheceria a regra da Tool |
| ToolRunner como mecanismo único | Sim | Sim | Sim | Sim | Não |
| Tools existentes | Sem mudança | Sem mudança | Membro novo no Protocol `Tool`, exigido de todas ou opcional e fora do contrato | Sem mudança | Sem mudança |
| Python 3.10 | Sim | Sim | Sim | Sim | Sim |
| Testes | Simples | Simples | Simples | Menos diretos | Duplicados |
| Extensibilidade | Baixa: cada regra altera o Core | Alta | Alta, inclusive entre parâmetros | Média | Baixa |
| Complexidade | Muito baixa | Baixa: um tipo pequeno | Média: dois mecanismos de validação | Alta: metaclasse | Média |
| Risco de duplicação | Baixo | Baixo | Médio: `validate` pode repetir tipos | Baixo | Alto |
| Contratos públicos | Um campo opcional | Um campo opcional e um tipo | Altera `Tool` | Nenhum, mas muda o sentido de "tipo" | Nenhum |

## 6. Solução escolhida e justificativa

**A2.** É a menor mudança que permite a qualquer Tool declarar suas próprias restrições sem que o Core as conheça. O campo é opcional e aditivo, e a declaração fica no contrato de entrada, onde a ADR-013 a coloca.

- **A1** seria mais simples, mas cada nova regra exigiria alterar o Core.
- **B** só se justificaria para regras que relacionam parâmetros, sem consumidor hoje. Pode ser avaliada se essa necessidade surgir.
- **C1** esconde uma regra de valor em um tipo, e **C2** contraria a ADR-013.

O custo de A2 é admitir código da Tool durante a validação. O contrato exige um predicado síncrono e sem I/O, mas isso não é verificável em geral. O ToolRunner exige que o retorno seja booleano.

## 7. Contratos alterados

| Contrato | Alteração |
|---|---|
| `ParameterConstraint` | Novo: `description` e `is_satisfied_by`, imutável e validado na construção |
| `ParameterSpec` | Campo opcional `constraints`, tupla vazia por padrão; as declarações existentes continuam válidas |
| ToolRunner | Verifica as restrições em ordem, após o tipo e antes de `execute`; a assinatura não mudou |

Comportamento da verificação:

- Violação retorna `invocation.invalid_parameters`, com `retryable=False` e a mensagem `Parameter <nome> <descrição>.`, sem o valor.
- Ocorre uma vez por invocação, sem repetição a cada tentativa, e somente para parâmetros presentes.
- Retorno não booleano é `ToolContractError`; exceção do predicado se propaga. Nos dois casos, a Tool não é executada.

`Tool`, `ToolInvocationPort`, `ToolResult`, `ParameterAdapter` e o Tool Engine não mudaram.

### Regra do pedido

`OrderLookupTool` declara `NON_BLANK_TEXT` para `order_id`. As outras duas cópias da regra foram removidas:

- **Na Tool.** `execute` pressupõe parâmetros validados pelo ToolRunner, único caminho de execução nos fluxos existentes. Chamado diretamente com texto vazio, encaminha o valor ao Repository, que levanta `ValueError`: é erro de programação, não falha esperada de invocação. Nenhum caso arquitetural justifica manter a segunda proteção.
- **No `ParameterAdapter`.** Ele verifica o tipo do payload, como exige a ADR-010, e converte. A primeira correção havia preservado ali a validação do identificador; mantê-la seria a definição duplicada por consumidor que a ADR-013 veda. A resposta ao usuário não muda.

O Repository mantém a validação de seus argumentos, que é parte do contrato aprovado da porta.

## 8. Arquivos modificados

| Arquivo em `system/` | Alteração |
|---|---|
| `src/core/tools/contracts.py` | `ParameterConstraint` e `ParameterSpec.constraints` |
| `src/core/tools/runner.py` | Verificação das restrições |
| `src/infrastructure/tools/order_lookup_tool.py` | Restrição declarada; validação em `execute` removida |
| `src/infrastructure/tools/order_lookup_capability.py` | Validação do identificador removida do adapter |
| `tests/core/tools/test_contracts.py`, `test_runner.py` | Testes acrescentados |
| `tests/infrastructure/tools/test_order_lookup_tool.py`, `test_order_lookup_capability.py` | Atualizados |
| `tests/integration/test_order_lookup_flow.py`, `test_order_lookup_invocation.py` | Acrescentados e atualizados, respectivamente |

Documentos: este relatório, o [relatório da Parte 6](part-6-implementation-report.md), a [primeira correção](part-6-s7-07-correction-report.md), que recebeu apenas um aviso de substituição, o registro da Sprint, o estado do projeto, a estrutura, o Tool Engine e o Tool Result Contract.

## 9. Testes

**Acrescentados:**

- **ToolRunner:** violação sem executar nem repetir, com retry da Tool e por override; ordem das restrições; valor válido inalterado; parâmetro ausente ou de tipo errado; verificação única por invocação; predicado inválido ou com exceção.
- **Contratos:** construção, imutabilidade e valores recusados.
- **Tool Engine:** o adapter converte, o ToolRunner recusa e `execute` não é chamado, com InMemory e SQLite.

**Expectativas alteradas.** Executada sobre o código novo, a suíte do commit-base falha em 25 casos, todos criados na Parte 6:

| Casos | Antes | Agora |
|---|---|---|
| 12, pela porta | Mensagem da Tool; com retry habilitado, exigia **uma** execução de `execute` | Mensagem do ToolRunner; exige **zero** execuções, com e sem retry |
| 7, da Tool isolada | `execute` recusava o valor | Recusa verificada pelo ToolRunner, sem executar a Tool |
| 5, do adapter | O adapter recusava o identificador | O adapter o encaminha; a recusa é verificada no fluxo |
| 1, dos metadados | Sem restrição declarada | Restrição declarada |

Essas mudanças decorrem do novo ponto de recusa. Nenhum teste do subsistema de Tools anterior à Parte 6 precisou mudar.

## 10. Resultados por versão do Python

Execução local pelo agente, não em CI. A partir de `system/`, com o interpretador de cada ambiente:

```bash
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -rs -p no:cacheprovider tests
```

| Suíte completa | Aprovados | Reprovados | Ignorados | Duração |
|---|---|---|---|---|
| Linha de base, nas duas versões | 1668 | 0 | 1 | — |
| Python 3.10.12 | 1705 | 0 | 1 | 14,14 s |
| Python 3.12.3 | 1705 | 0 | 1 | 13,63 s |

O ignorado é a chamada real à OpenAI. Os grupos usam o mesmo comando, com seus caminhos, e se sobrepõem.

| Grupo | Caminhos em `tests/` | Python 3.10.12 | Python 3.12.3 |
|---|---|---|---|
| Contratos de Tools | `core/tools/test_contracts.py` | 104 | 104 |
| ToolRunner | `core/tools/test_runner.py` | 85 | 85 |
| Subsistema de Tools completo | `core/tools`, `integration/test_tool_flow.py` | 381 | 381 |
| `OrderLookupTool` | `infrastructure/tools/test_order_lookup_tool.py` | 27 | 27 |
| Adapter e conversor | `infrastructure/tools/test_order_lookup_capability.py` | 23 | 23 |
| Fluxo pelo Tool Engine | `integration/test_order_lookup_flow.py` | 41 | 41 |
| `ToolInvocationPort` | `integration/test_order_lookup_invocation.py` | 24 | 24 |
| Providers | `infrastructure/data` | 161 | 161 |
| Isolamento | `test_core_isolation.py`, `test_modules_isolation.py`, `test_data_isolation.py`, `test_tools_isolation.py` | 19 | 19 |

**Defeitos injetados:** 31, em cópias externas, em Python 3.12.3, todos detectados. Na primeira rodada, a reintrodução da validação na Tool não foi percebida; um teste passou a cobri-la.

## 11. Revisão de isolamento

| Pergunta | Resposta | Evidência |
|---|---|---|
| A ADR-013 é atendida literalmente? | Sim | Testes e análise |
| A validação ocorre antes de `Tool.execute`? | Sim, nos dois caminhos | Testes com contador de execuções |
| A porta continua delegando ao ToolRunner? | Sim; `invocation.py` não mudou | Diff e testes com a porta real |
| O Tool Engine usa o mesmo mecanismo? | Sim; `tool_engine.py` não mudou | Diff e testes |
| O Core permanece independente de domínio? | Sim; a regra do pedido é declarada na Tool | Testes de isolamento |
| Há dependência circular? | Não | Teste de ciclos de importação |
| As Tools existentes continuam funcionando? | Sim | Testes anteriores do subsistema, inalterados |
| É compatível com Python 3.10? | Sim | Suíte completa |
| O contrato continua simples? | Sim: um tipo com dois campos e um campo opcional | Análise |

A ausência de I/O e o determinismo dos predicados são exigências do contrato, não verificadas pelo ToolRunner. Para `NON_BLANK_TEXT`, foram conferidos por análise do código.

## 12. Revisão das ADRs

Nenhuma ADR foi alterada, e não foi encontrada contradição que o exija.

- **ADR-013:** já inclui restrições e validações no contrato de entrada. A correção implementa essa parte.
- **ADR-010:** o adapter continua verificando o tipo do payload. A tabela de códigos, que cita o ParameterAdapter e o ToolRunner, volta a corresponder ao código.
- **ADR-016:** falha de validação não é repetida.
- **ADR-034:** a Tool conhece somente a porta e os contratos de Tools.

## 13. Limitações remanescentes

- Uma restrição avalia um único parâmetro. Regras que relacionam parâmetros não têm suporte nem consumidor.
- S7-08 a S7-10, no [registro da Sprint 7](../../sprints/sprint-07-data-provider.md#limitações-e-riscos), estão fora deste escopo.

## 14. Estado do Git

**Na entrega para revisão, em 2026-12-31:** branch `feature/data-provider`, com HEAD local e remoto em `7529afc`. O working tree estava limpo no início. Nenhum commit, push, merge ou rebase foi feito pelo agente.

**Após a publicação, em 2027-01-01:** a correção foi commitada e publicada pelo responsável pelo projeto no commit `bf041d91a32a6ad8c95ca4ca2560ca9a7018b196`, filho direto do commit-base. HEAD local e remoto coincidiam nesse commit, com o working tree limpo, antes do registro da aprovação.

## 15. Conclusão

A validação declarada pela Tool é executada pelo ToolRunner antes de `execute`, igualmente nos dois caminhos.

- **Na entrega:** classificação A, pronta para nova revisão, com a Parte 6 aguardando aprovação.
- **Estado final:** a revisão independente confirmou a solução, e a Parte 6 foi [aprovada em 2027-01-01](../../sprints/sprint-07-data-provider.md#encerramento-da-parte-6). A Parte 7 não foi iniciada.
