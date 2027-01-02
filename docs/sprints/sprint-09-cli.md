# Sprint 9 — CLI

- **Fase:** 6 — Comunicação
- **Estado:** Concluída
- **Conclusão registrada em:** 2027-01-01
- **Pergunta orientadora:** O Assist Engine consegue ser utilizado pelo terminal?
- **Decisão:** [ADR-036](../adr/ADR-036-cli-boundary-and-contracts.md), que define escopo, fronteira, contratos e itens fora do escopo.

As missões estão no [planejamento](README.md#sprint-9--cli). Este documento registra a execução.

## Objetivo

Disponibilizar o Assist Engine pelo terminal, com os contratos e a composição já existentes e sem alterar o Core.

## Registro de execução

| Etapa | Objetivo | Estado | Registro |
|---|---|---|---|
| 1 | Formalização das decisões D1 a D13 | Concluída e aprovada | ADR-036 |
| 1.1 | Consolidação das decisões D14 a D19 | Concluída e aprovada | ADR-036 |
| 2 | Implementação, testes e decisões D20 e D21 | Concluída e aprovada | `system/src/infrastructure/cli/` |
| Final | Regularização documental | Concluída e aprovada na auditoria final | Este documento |

A primeira auditoria aprovou os testes, o isolamento arquitetural e a segurança, e não encontrou regressão. Ela reprovou a Sprint somente por inconsistências documentais: a ausência de D20 e D21 como decisões próprias na ADR-036, o estado no planejamento e a falta deste registro. A etapa final tratou as três, sem alterar código nem testes, e a auditoria final aprovou a Sprint.

## Implementações

| Entrega | Local | Decisões |
|---|---|---|
| CLI Adapter, somente com a biblioteca padrão | `infrastructure/cli/` | D1, D13 |
| Execução por `python -m infrastructure.cli`, sobre `open_chat_service` | `__main__.py` | D3, D12 |
| Aviso de memória não configurada e falhas de inicialização seguras | `__main__.py` | D6, D15, D17 |
| Loop interativo pelo contrato `IChatService` | `session.py` | D2, D4 |
| `ConversationId` único por sessão | `session.py` | D5 |
| Tratamento de falhas e encerramento na terceira consecutiva | `session.py` | D9, D16, D21 |
| Encerramento por EOF ou Ctrl+C, na leitura e no processamento | `session.py`, `terminal.py`, `__main__.py` | D9 |
| Validação da entrada | `input_validation.py` | D7 |
| Leitura de linhas longas e apresentação neutralizada | `terminal.py` | D8, D18, D19 |
| Registros em arquivo privado, com rotação | `logs.py` | D11, D14, D20 |

D10 determina a ausência de tempo máximo próprio e não tem código correspondente. A configuração está descrita no [README](../../README.md#cli).

## Arquitetura

A implementação segue a ADR-036 e as fronteiras existentes:

- A CLI conhece somente `IChatService`, `has_primary_record` e os modelos `Message`, `MessageRole` e `ConversationId`. Recebe `Response` sem conhecer as variantes de `Result`.
- Somente o ponto de entrada conhece `open_chat_service`. Não há outro Composition Root.
- Nenhum outro módulo depende da CLI, e ela não depende da infraestrutura HTTP.
- Core, Application Layer, Composition Root, API HTTP e `pyproject.toml` não foram alterados.

`test_cli_isolation.py` verifica as dependências a cada execução da suíte.

## Testes

Resultados da suíte completa na auditoria da implementação:

| Ambiente | Resultado |
|---|---|
| Python 3.10.12 | 2300 aprovados, 1 ignorado |
| Python 3.12.3 | 2300 aprovados, 1 ignorado |

Nenhum teste foi reprovado. Antes da Sprint, eram 2216 aprovados e 1 ignorado; a CLI acrescentou 84.

O teste ignorado é `test_live_openai_flow`, em `tests/integration/test_ai_flow.py`, que faz uma chamada real à OpenAI e pode gerar custo. Ele só é executado com `ASSIST_ENGINE_LIVE_TESTS=1` e as credenciais no ambiente ([S5-03](sprint-05-memory-provider.md#s5-03)).

`tests/integration/test_cli.py` executa a CLI em um pseudoterminal, com o SDK real da OpenAI diante de um servidor local simulado. A suíte não foi repetida na etapa final, que alterou somente documentação.

## Critérios de aceitação

O planejamento não definia critérios próprios para esta Sprint. Os abaixo derivam de suas missões e da ADR-036.

| Critério | Evidência |
|---|---|
| CLI Adapter isolado, sobre `IChatService` e a composição existente | `test_cli_isolation.py`; `test_cli_main.py` |
| Entrada validada antes de chegar ao sistema, sem truncamento silencioso de linhas longas | `test_cli_input_validation.py`; `test_cli_terminal.py`; `test_cli.py` |
| Saída apresentada sem controlar o terminal | `test_cli_terminal.py`; `test_cli.py` |
| Identidade única por sessão, com e sem memória | `test_cli_session.py`; `test_cli.py` |
| Configuração inválida recusada sem expor valores | `test_cli_main.py`; `test_cli.py` |
| Falhas sem traceback, com encerramento na terceira consecutiva | `test_cli_session.py` |
| Registros fora do terminal, privados, com rotação e sem as mensagens das exceções | `test_cli_logs.py`; `test_cli.py` |
| Encerramento controlado, com liberação da conexão com o provider | `test_cli.py` |
| Suíte completa aprovada nas duas versões de Python | [Testes](#testes) |

## Limitações conhecidas

As consequências completas estão na [ADR-036](../adr/ADR-036-cli-boundary-and-contracts.md#custos-e-limitações).

| ID | Limitação | Consequência ou ação |
|---|---|---|
| [S5-03](sprint-05-memory-provider.md#s5-03) | A integração com a OpenAI real não foi executada. | Aberta. A CLI foi exercitada somente diante de uma OpenAI simulada. |
| S9-01 | O funcionamento em macOS e Windows não foi verificado. | Os testes foram executados em Linux. Verificar antes de declarar suporte. |
| S9-02 | Uma conversa não pode ser continuada em outra sessão, mesmo com SQLite. | Decorre de D5. |
| S9-03 | U+0000 removido pelo terminal ou pelo `readline` não é detectado. | O caractere não chega a `Message`, mas o texto pode ser alterado sem aviso. |
| S9-04 | Sem `readline`, uma linha que atinge o limite do terminal, 4.095 bytes no Linux, é recusada. | O usuário é avisado e precisa enviar uma mensagem menor. |
| S9-05 | Nem toda falha de inicialização informa a variável envolvida, como as de `OPENAI_BASE_URL`. | O aviso é genérico. A composição não oferece o nome de forma estruturada, e a CLI o obtém do texto do erro. |
| S9-06 | O encerramento imediato por falha de recursos tem alcance limitado: só ocorre fora do processamento da mensagem, como em um erro do terminal. | Durante o processamento, a CLI não distingue uma falha isolada de recursos inutilizados, e a sessão só termina na terceira exceção consecutiva (D21). |
| S9-07 | Repetir a mensagem após uma exceção inesperada pode duplicar um turno já gravado. | Relacionada à [S5-08](sprint-05-memory-provider.md#s5-08). |
| S9-08 | Não há tempo máximo por turno. | Decorre de D10. Ctrl+C interrompe a espera. |
| S9-09 | O log omite as mensagens das exceções e os registros abaixo de WARNING, mas não sanitiza o texto dos registros WARNING ou superiores. | Esse texto é gravado como foi emitido. Cabe a quem o emite não incluir dados sensíveis (D20). |

## Resultado

- **Resposta à pergunta orientadora:** sim. O Assist Engine pode ser utilizado pelo terminal, com a ressalva de que a integração real com a OpenAI não foi validada.
- **Entrega:** assistente funcionando via terminal, com o mesmo serviço e a mesma configuração da API.
- **Encerramento:** a Sprint foi aprovada na auditoria final, em 2027-01-01. As [limitações conhecidas](#limitações-conhecidas) permanecem abertas e não condicionam a conclusão.
