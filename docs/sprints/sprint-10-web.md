# Sprint 10 — Web

- **Fase:** 6 — Comunicação
- **Estado:** Concluída
- **Validação registrada em:** 2027-01-01
- **Conclusão registrada em:** 2027-01-02
- **Pergunta orientadora:** O Assist Engine consegue ser utilizado por uma interface web?
- **Decisão:** [ADR-037](../adr/ADR-037-web-interface-delivery.md), aceita, que define responsabilidade, hospedagem, conversa, segurança e limites de exposição.

As missões estão no [planejamento](README.md#sprint-10--web). Este documento registra a execução.

## Objetivo

Disponibilizar o Assist Engine em um navegador, com a API HTTP existente e sem alterar o Core.

## Registro de execução

| Etapa | Objetivo | Estado |
|---|---|---|
| Planejamento | Análise arquitetural, plano técnico e ADR-037 | Aprovado |
| Missão 1 | Infraestrutura: rotas, cabeçalhos e empacotamento | Concluída e aprovada |
| Missão 2 | Interface de conversa | Concluída e aprovada com ressalvas |
| Missão 3 | Integração, auditoria, validação e documentação | Concluída e aprovada com ressalvas |
| Encerramento | Registro documental da conclusão | Aprovado |

## Implementações

| Entrega | Local | Decisões |
|---|---|---|
| Entrega de três arquivos em rotas explícitas, com cabeçalhos de segurança | `infrastructure/http/web.py` | D2, D3, D6 |
| Página, comportamento e apresentação visual, sem dependências | `infrastructure/http/static/` | D1, D4 |
| Conversa por carregamento, com identificador somente em memória | `static/app.js` | D5 |
| Conteúdo somente como texto | `static/app.js` | D6 |
| Erros distintos das respostas, sem detalhes internos | `static/app.js` | D7 |
| Arquivos da interface no pacote distribuído | `system/pyproject.toml` | D10 |

O uso está descrito no [README](../../README.md#interface-web).

## Arquitetura

- A interface é um cliente de `POST /v1/chat`. Não há outro adapter de chat nem outra orquestração.
- A API e a CLI continuam sobre `IChatService` e não dependem uma da outra.
- Core, Application Layer, Composition Root, `main.py`, CLI e contrato HTTP não foram alterados.
- Nenhuma dependência foi acrescentada.

`test_http_isolation.py` e `test_cli_isolation.py` verificam as dependências a cada execução da suíte.

## Testes

| Ambiente | Resultado |
|---|---|
| Python 3.10.12 | 2350 aprovados, 1 ignorado |
| Python 3.12.3 | 2350 aprovados, 1 ignorado |

Nenhum teste foi reprovado. Antes da Sprint, eram 2300 aprovados e 1 ignorado; ela acrescentou 50. O teste ignorado faz uma chamada real à OpenAI ([S5-03](sprint-05-memory-provider.md#s5-03)).

Dois testes usavam `/` como exemplo de rota inexistente, o que a ADR-037 tornou falso. Um deixou de incluí-la, e o outro passou a usar `/static`. O comportamento de `/` é verificado em `test_web.py`.

A suíte não executa o JavaScript. O comportamento no navegador foi validado pelo [roteiro manual](../reports/sprint-10/mission-2-manual-validation.md), inclusive com o pacote instalado e a entrada oficial.

## Critérios de aceitação

| Critério | Evidência |
|---|---|
| Interface integrada ao fluxo real, com provider simulado | Roteiro manual; `test_server.py` |
| API e CLI preservadas | `test_chat_api.py`; `test_cli.py`; suíte completa |
| Isolamento arquitetural | `test_http_isolation.py`; `test_cli_isolation.py`; `test_core_isolation.py` |
| Cabeçalhos, 404 e 405 conforme as ADRs 035 e 037 | `test_web.py` |
| Conteúdo apresentado como texto e campos do contrato | `test_web_interface.py`; roteiro manual |
| Interface presente no pacote e funcional fora do repositório | `test_packaging.py`; roteiro manual |
| Interface utilizável depois de falhas | Roteiro manual |
| Suíte completa aprovada nas duas versões de Python | [Testes](#testes) |
| Ressalvas e documentação registradas | [Limitações conhecidas](#limitações-conhecidas) |

Todos os critérios foram atendidos.

## Limitações conhecidas

A Sprint foi encerrada com ressalvas. Os itens abaixo permanecem abertos ou aceitos e não invalidam o uso local. As consequências completas estão na [ADR-037](../adr/ADR-037-web-interface-delivery.md#riscos-e-limitações).

| ID | Limitação | Consequência ou ação |
|---|---|---|
| S10-01 | A aplicação não valida o cabeçalho `Host` e é vulnerável a DNS rebinding, apesar de atender somente em loopback. | **Aberta, com prioridade alta.** Confirmada na validação: uma requisição com `Host` externo recebe 200. Existe desde a Sprint 8 e não foi corrigida nesta. A correção altera o comportamento da API e exige decisão própria. Até lá, a aplicação não é segura para exposição em rede. |
| S10-02 | A suíte verifica a estrutura e o conteúdo da interface, mas não executa o JavaScript. | Melhoria futura. Uma regressão no envio, nos estados ou nos erros pode não ser detectada. Repetir o roteiro manual quando `app.js` mudar. |
| S10-03 | Safari, leitores de tela e IME real não foram verificados. No Firefox, faltam os cenários de erro 4xx, 5xx e de rede. | Validação pendente. Verificar antes de declarar suporte. |
| S10-04 | A interface não informa se a memória está configurada. | Um aviso fixo informa que a continuidade depende do servidor. |
| S10-05 | Reenviar após um erro 5xx ou de rede pode duplicar o turno. | A interface avisa. A causa está em [S5-07](sprint-05-memory-provider.md#s5-07) e [S5-08](sprint-05-memory-provider.md#s5-08). |
| S10-06 | Uma conversa não pode ser continuada após recarregar a página, mesmo com SQLite. | Decorre de D5. |
| [S5-03](sprint-05-memory-provider.md#s5-03) | A integração com a OpenAI real não foi executada. | Aberta; pertence ao registro da Sprint 5. Os testes e a validação usaram um provider simulado. |

### Autenticação

A interface não tem autenticação, por decisão do escopo atual, e a aplicação destina-se ao uso local. Qualquer exposição em rede exige antes, no mínimo, validação do `Host` (S10-01) e autenticação, pendência também registrada na [Sprint 8](../reports/sprint-8/audit-findings-tracking.md#pendências-transferidas).

## Resultado

- **Resposta à pergunta orientadora:** sim, para uso local, com a ressalva de que a integração real com a OpenAI não foi validada.
- **Entrega:** primeira interface web, com o mesmo serviço e a mesma configuração da API.
- **Validação:** a implementação foi auditada, e a integração entre a interface web, a API HTTP e a CLI foi validada.
- **Encerramento:** aprovado pelo responsável pelo projeto, com ressalvas, e registrado em 2027-01-02. As [limitações conhecidas](#limitações-conhecidas) permanecem registradas e não condicionam a conclusão.
