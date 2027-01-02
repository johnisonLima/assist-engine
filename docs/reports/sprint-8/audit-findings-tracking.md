# Sprint 8 — API: Encerramento e Acompanhamento da Auditoria

- **Estado:** Concluída
- **Encerramento aprovado em:** 2027-01-01, pelo responsável pelo projeto
- **Commit-base:** `2fb0369`, na branch `feature/sprint-8-api`
- **Pergunta orientadora:** O Assist Engine consegue ser acessado externamente?
- **Decisão:** [ADR-035](../../adr/ADR-035-http-api-boundary-and-contracts.md)

**A API permanece sem autenticação e não está autorizada para exposição pública.**

Este documento é o registro da Sprint 8. Ele reúne a aprovação dos grupos, o estado dos achados da auditoria independente, a validação e as pendências transferidas. O relatório original da auditoria não está no repositório.

## Encerramento

A resposta à pergunta orientadora é sim: `POST /v1/chat` aciona o fluxo completo, da mensagem à resposta, sem alteração no Core. A chamada real à OpenAI não foi executada.

Depois da implementação, as correções da auditoria foram feitas em quatro grupos, todos aprovados:

| Grupo | Escopo | Estado |
|---|---|---|
| 1 | A8-01 e A8-03: empacotamento e validação da porta | Aprovado |
| 2 | A8-05: destino das chamadas à OpenAI | Aprovado |
| 3 | A8-04 e A8-09: regressão dos middlewares e header `Allow` | Aprovado |
| 4 | Consolidação documental, decisões A8-06 a A8-08 e A8-10 | Aprovado |

A auditoria final não encontrou defeito crítico nem alteração fora do escopo e considerou a arquitetura conforme. O encerramento foi aprovado com cinco ajustes documentais, já incorporados.

## Estado dos achados

| ID | Achado | Estado | Evidência |
|---|---|---|---|
| A8-01 | A instalação não editável omitia `composition_root` e `main` | Corrigido e aprovado (Grupo 1) | `py-modules` e `setuptools>=62.3` em `pyproject.toml`; `tests/test_packaging.py` |
| A8-02 | A desconexão do cliente não cancela o processamento | **Adiado; permanece aberto** | Depende da [S5-07](../../sprints/sprint-05-memory-provider.md#s5-07); [detalhes](#a8-02) |
| A8-03 | A porta só era validada depois da inicialização | Corrigido e aprovado (Grupo 1) | Validação no parser de `main.py`; `tests/test_main.py` |
| A8-04 | A inversão dos middlewares não era detectada | Corrigido por teste de regressão e aprovado (Grupo 3) | `test_failure_while_the_server_delivers_the_body_is_500_with_one_safe_record`; a ordem de produção já estava correta |
| A8-05 | `OPENAI_BASE_URL` sem controle explícito | Corrigido e aprovado (Grupo 2); política documentada | [Política](../../adr/ADR-035-http-api-boundary-and-contracts.md#destino-das-chamadas-à-openai); `test_openai_endpoint.py` e `test_openai_redirect.py`. Não abrange os [cabeçalhos herdados do ambiente](../../adr/ADR-035-http-api-boundary-and-contracts.md#outras-variáveis-lidas-pelo-sdk) |
| A8-06 | Os access logs registram a query string | Decisão de manter o comportamento, documentada | [Registros](../../adr/ADR-035-http-api-boundary-and-contracts.md#registros) |
| A8-07 | U+0000 é aceito no conteúdo | Decisão de manter o comportamento, documentada | [U+0000](../../adr/ADR-035-http-api-boundary-and-contracts.md#u0000); [evidências](#a8-07) |
| A8-08 | Corpo vazio recebe 422 | Decisão de manter o comportamento, documentada | [Corpo vazio](../../adr/ADR-035-http-api-boundary-and-contracts.md#corpo-vazio); `test_malformed_body_never_reaches_the_application_layer` |
| A8-09 | Busca do header `Allow` diferenciava maiúsculas | Corrigido e aprovado (Grupo 3) | `test_allow_is_forwarded_whatever_its_capitalization` |
| A8-10 | Execução em Python 3.10 não comprovada na auditoria | Validado | [Validação em Python 3.10.12](#validação-em-python-31012) |

### A8-02

O processamento continua até terminar ou atingir o tempo máximo de 60 segundos. Cancelá-lo na desconexão poderia interromper a gravação da memória: o turno pode ter sido gravado, a resposta se perde, e uma nova tentativa pode duplicá-lo. A solução exige investigação arquitetural futura, junto com a S5-07.

### A8-07

| Componente | Evidência |
|---|---|
| Schemas e resposta HTTP | `test_valid_text_is_preserved_exactly` e `test_valid_text_makes_the_round_trip_unchanged`, caso `escapes` |
| AI Engine | `tests/core/ai/test_ai_engine.py`, texto com `\x00` |
| Memory Providers InMemory e SQLite | `tests/infrastructure/memory/test_memory_providers.py`, entrada terminada em `\0` |

Uma execução manual com o servidor real e SQLite também confirmou que U+0000 é preservado no histórico e distingue conversas no `conversation_id`. Esse uso no identificador persistido não tem teste automatizado. A aceitação pela API real da OpenAI não foi verificada.

## Validação em Python 3.10.12

Execuções locais em Linux, com o código atual. O repositório não tem CI configurado.

| | Python 3.10.12 | Python 3.12.3 |
|---|---|---|
| Testes coletados | 2217 | 2217 |
| Aprovados | 2216 | 2216 |
| Reprovados ou com erro | 0 | 0 |
| Ignorados | 1 | 1 |
| fastapi / starlette | 0.162.5 / 1.7.0 | 0.170.9 / 1.11.2 |
| uvicorn | 0.54.0 | 0.58.0 |
| httpx2 | 2.14.0 | 2.18.4 |
| openai / aiosqlite / pydantic / pytest | 3.77.0 / 0.22.1 / 2.14.4 / 9.2.0 | iguais |

- O teste ignorado é a chamada real à OpenAI ([S5-03](../../sprints/sprint-05-memory-provider.md#s5-03)).
- As versões de FastAPI e Uvicorn diferem porque as mais novas não aceitam Python 3.10.
- Em Python 3.10 há um aviso de depreciação do `opentelemetry`, emitido pelo próprio FastAPI 0.162.5.
- As instalações não editáveis, básica e com `[api]`, funcionaram em Python 3.10.12: a primeira informa a falta do Uvicorn, e a segunda inicia, responde e encerra o servidor.

### Reprodução

O projeto requer Python 3.10 ou superior. Para repetir a validação, instale Python 3.10.12 e 3.12.3 pelo meio de sua preferência. Cada versão usa um ambiente virtual próprio, criado com o interpretador correspondente, que não precisa estar no `PATH`. O interpretador precisa incluir os módulos `venv` e `ensurepip`, que algumas distribuições Linux fornecem em um pacote separado.

Nos comandos, executados a partir de `system/`, substitua `/caminho/para/python3.10` pelo interpretador instalado:

```bash
/caminho/para/python3.10 -m venv venv/3.10
```

```bash
venv/3.10/bin/python --version
```

```bash
venv/3.10/bin/python -m pip install -e ".[dev]"
```

```bash
venv/3.10/bin/python -m pytest -rs
```

Para Python 3.12.3, repita os comandos com o outro interpretador e o diretório `venv/3.12`. O Git ignora `venv/`. As dependências não têm versão fixa; uma instalação futura pode obter versões diferentes das da tabela.

Na validação, a suíte foi dividida em quatro partes, executadas em paralelo; os totais são a soma delas.

## Pendências transferidas

Nenhuma impede o encerramento. As de outras Sprints mantêm o identificador e o registro de origem.

### Da Sprint 8

| Pendência | Estado | Tratamento futuro |
|---|---|---|
| [A8-02](#a8-02), cancelamento por desconexão | Aberta; ligada à S5-07 | Investigar cancelamento e idempotência |
| Autenticação | Ausente | Necessária antes de qualquer exposição pública |
| [`OPENAI_CUSTOM_HEADERS`](../../adr/ADR-035-http-api-boundary-and-contracts.md#outras-variáveis-lidas-pelo-sdk) | Limitação conhecida e risco de configuração do ambiente | Não herdar a variável, ou aceitar somente cabeçalhos autorizados e validados na inicialização |
| [Recebimento incompleto do corpo HTTP](../../adr/ADR-035-http-api-boundary-and-contracts.md#tempo-máximo) | Risco conhecido; sem limite de tempo | Avaliar um limite coerente com o de tamanho |
| [U+0000 no `conversation_id` com SQLite](#a8-07) | Comportamento confirmado manualmente | Acrescentar o teste automatizado |

`OPENAI_CUSTOM_HEADERS` e o recebimento do corpo são riscos identificados na auditoria. A herança da variável pelo SDK é anterior à Sprint 8.

### Herdadas

| Pendência | Estado após a Sprint 8 |
|---|---|
| [S5-03](../../sprints/sprint-05-memory-provider.md#s5-03) | Aberta. A integração real com a OpenAI não foi executada. |
| [S5-07](../../sprints/sprint-05-memory-provider.md#s5-07) | Aberta. A API a torna alcançável pelo tempo máximo, e a desconexão do cliente também pode causar a perda da resposta e a duplicação do turno em uma nova tentativa. |
| [S5-09](../../sprints/sprint-05-memory-provider.md#s5-09) | Aberta no Adapter OpenAI. A API recusa esse texto na entrada; a exceção ainda ocorre para quem usa o Core sem HTTP e sem Knowledge. |
| [S7-11](../../sprints/sprint-07-data-provider.md#limitações-e-riscos) | Aberta. Já existe um processo que lê a configuração, mas a composição de produção não constrói um Provider de dados. |
| `CapabilityRecognizer` de produção, sem identificador | Aberta. Nenhum reconhecedor concreto existe em `src/`, e a consulta de pedido não pode ser selecionada a partir de texto. Distinta da S7-11; observada no [relatório da Parte 6 da Sprint 7](../sprint-7/part-6-implementation-report.md). |
| Logging do Pipeline, sem identificador | Aberta. O traceback registrado inclui a mensagem da exceção, que pode conter dados da solicitação. |

A [S5-10](../../sprints/sprint-05-memory-provider.md#s5-10) foi **resolvida** pela Sprint 8; a evidência está no registro dela.
