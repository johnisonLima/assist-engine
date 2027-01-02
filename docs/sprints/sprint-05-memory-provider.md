# Sprint 5 — Memory Provider

- **Fase:** 3 — Memória
- **Estado:** Concluída
- **Conclusão registrada em:** 2026-12-29
- **Pergunta orientadora:** O Assist Engine consegue lembrar da conversa?

## Objetivo

Permitir que o Assist Engine use, em cada execução, os turnos anteriores da mesma conversa, sem acoplar o Core a uma tecnologia de armazenamento.

O escopo planejado está no [planejamento das Sprints](README.md#sprint-5--memory-provider), e as decisões, nas ADRs [019](../adr/ADR-019-memory-retrieval-as-pipeline-step.md), [022](../adr/ADR-022-orchestrator-contextbuilder-pipeline-coordination.md), [024](../adr/ADR-024-async-core-execution.md) e [027](../adr/ADR-027-conversational-memory.md).

**Restrições:** sem RAG, sumarização, TTL, limite por tokens, retry de gravação, retomada de esclarecimentos ou coordenação entre processos.

## Entregas por etapa

| Etapa | Entrega |
|---|---|
| 1 | Pipeline e PipelineSteps assíncronos |
| 2 | `ConversationId`, `MemoryEntry`, campos do `Context`, `IMemoryProvider` e `MemoryProviderError` |
| 3 | `InMemoryMemoryProvider` e `SQLiteMemoryProvider` |
| 4 | `MemoryRetrievalStep`, identidade da conversa no fluxo e composição da memória |
| 5 | `IMemoryRecorder` e `ConversationMemoryRecorder`, chamados depois do ResponseBuilder |
| 6 | Projeção do histórico pelo AI Engine e validação final |

## Arquitetura implementada

```mermaid
sequenceDiagram

participant Orchestrator
participant ContextBuilder
participant Pipeline as Pipeline / MemoryRetrievalStep
participant Provider as IMemoryProvider
participant AIEngine
participant IAIProvider
participant ResponseBuilder
participant Recorder as IMemoryRecorder

Orchestrator->>ContextBuilder: build(ConversationId)
ContextBuilder-->>Orchestrator: Context inicial
Orchestrator->>Pipeline: await execute(Context)
Pipeline->>Provider: await get_entries(ConversationId, limite)
Provider-->>Pipeline: turnos anteriores
Pipeline-->>Orchestrator: Context com memory_entries
Note over Orchestrator: O Decision Engine seleciona o AI Engine
Orchestrator->>AIEngine: await execute(Request, Context)
AIEngine->>IAIProvider: await generate(histórico + mensagem atual)
IAIProvider-->>AIEngine: AIProviderResponse
AIEngine-->>Orchestrator: Result
Orchestrator->>ResponseBuilder: build(Result)
ResponseBuilder-->>Orchestrator: Response
Orchestrator->>Recorder: await record(ConversationId, Request, Result)
Recorder->>Provider: await append_entries(par user/assistant)
```

A projeção das mensagens está descrita em [AI Engine](../architecture/04-components/09-ai-engine.md#5-entradas), e a configuração, no [README](../../README.md#memória-conversacional).

## Testes e revisão

Resultados da validação final, em 2026-12-29:

| Execução | Resultado |
|---|---|
| Suíte completa — Python 3.14 | 775 aprovados, 1 ignorado |
| Suíte completa — Python 3.10.12 | 775 aprovados, 1 ignorado |

O teste ignorado é o opcional, com chamada real à OpenAI. No Python 3.10, as dependências são resolvidas em versões anteriores de `httpx2` e `jiter`, pois as mais recentes exigem o Python 3.11.

As seis etapas passaram por revisão independente, com defeitos injetados em cópias do projeto.

## Pendências técnicas e limitações identificadas

Consolidação dos relatórios e das revisões independentes das seis etapas, em 2026-12-29. Nenhuma pendência aberta impede a conclusão da Sprint; as de prioridade alta precisam ser resolvidas antes do uso em produção. Os identificadores são permanentes: não devem ser renumerados nem reutilizados.

**Prioridades:** alta, resolver antes de produção; média, deve ser resolvida, sem impedir o desenvolvimento; baixa, refinamento; informativa, limitação conhecida ou validação complementar. O acompanhamento é feito no [status do projeto](../project-status.md#6-débitos-técnicos-e-pendências-conhecidas).

### Pendências abertas

As marcadas com † são anteriores à Sprint 5 e foram apenas identificadas ou reafirmadas nela.

| ID | Pendência | Origem | Categoria | Prioridade | Impacto | Resolução sugerida | Situação |
|---|---|---|---|---|---|---|---|
| [S5-01](#s5-01) | Janela de contexto do modelo sem gerenciamento | Etapa 6 | Arquitetura | Alta | Uma conversa pode ficar presa em falha permanente. | Decidir a política em ADR ([decisão](#decisões-arquiteturais-futuras)). | Aberta |
| [S5-02](#s5-02) | Mensagens em texto aberto, em arquivo legível por outros usuários da máquina | Etapa 6; permissão verificada na consolidação | Segurança | Alta | Exposição de dados pessoais das conversas. | Definir proteção do arquivo e, se necessário, cifragem ([decisão](#decisões-arquiteturais-futuras)). | Aberta |
| [S5-03](#s5-03) † | Chamada real à API da OpenAI não executada | Sprint 3; reafirmada na Etapa 6 | Testes | Alta | Incompatibilidades com a API real só apareceriam em uso. | Executar o teste opcional do [README](../../README.md#execução-e-testes) e uma conversa com histórico. | Aberta |
| [S5-04](#s5-04) | Sem retenção, limpeza ou exclusão de conversas | Etapa 6 | Arquitetura | Média | O banco cresce indefinidamente e não há como atender a um pedido de exclusão pelo contrato. | Decidir a política em ADR ([decisão](#decisões-arquiteturais-futuras)). | Aberta |
| [S5-05](#s5-05) | Turnos não gravados sob muitas gravações simultâneas no SQLite | Etapa 3 | Implementação | Média | O usuário recebe a resposta, mas o turno não entra no histórico. | Avaliar a serialização das gravações no processo ou outro modo de journal. | Aberta |
| [S5-06](#s5-06) | Atraso da resposta e do cancelamento com o SQLite bloqueado | Etapas 3, 4 e 5 | Operação | Média | Respostas podem demorar vários segundos, e um timeout externo não encurta a espera. | Definir o tempo aceitável e rever a espera de 5 s ou o momento da gravação. | Aberta |
| [S5-07](#s5-07) | Response pronta perdida em cancelamento durante a gravação | Etapa 5 | Arquitetura | Média | O usuário não recebe a resposta, embora o turno possa estar gravado. | Decidir se a entrega deve depender da gravação ([decisão](#decisões-arquiteturais-futuras)). | Aberta |
| [S5-08](#s5-08) | Exceção inesperada na gravação não informa que a Response existia | Etapa 5; lacuna identificada na consolidação | Arquitetura | Média | O chamador não distingue essa falha de uma execução sem resposta. | Definir como cumprir esse trecho das ADRs ([decisão](#decisões-arquiteturais-futuras)). | Aberta |
| [S5-09](#s5-09) † | Texto com surrogate isolado causa exceção no Adapter OpenAI | Sprint 3; identificada na Etapa 6 | Implementação | Média | Uma mensagem malformada gera erro inesperado em vez de falha controlada. | Validar o texto na entrada ou traduzir o erro no Adapter. | Aberta |
| [S5-11](#s5-11) | Valor de `MEMORY_HISTORY_LIMIT` não definido por ambiente | Etapa 4 | Operação | Média | Um valor alto aproxima o problema S5-01; um baixo reduz o contexto útil. | Escolher um valor par, conforme o modelo e o tamanho esperado das mensagens. | Aberta |
| [S5-12](#s5-12) | Compatibilidade com Python 3.10 sem verificação contínua | Etapas 1 a 6 | Compatibilidade | Média | Uma regressão na versão mínima passaria despercebida. | Criar uma verificação automatizada nas versões suportadas. | Aberta |
| [S5-13](#s5-13) | `aiosqlite` limitado a `<0.23` por depender de atributo interno | Etapa 3 | Infraestrutura | Baixa | Atualizações da biblioteca, inclusive de segurança, exigem revisão manual. | Revalidar `SQLiteConnection` a cada versão ou remover o contorno se a biblioteca corrigir a falha. | Aberta |
| [S5-14](#s5-14) | Verificação de logs do SDK da OpenAI não automatizada | Etapa 6 | Segurança | Baixa | Uma versão futura do SDK poderia registrar conteúdo em DEBUG sem que um teste falhasse. | Incluir o Adapter OpenAI, com transporte simulado, no teste de logs. | Aberta |
| [S5-15](#s5-15) | Regressões de bloqueio podem travar a suíte | Etapas 1 e 3 | Testes | Baixa | A execução fica parada em vez de indicar a falha. | Avaliar um limite de tempo global por teste. | Aberta |
| [S5-16](#s5-16) | Dois comportamentos do Recorder sem teste específico | Etapa 5 | Testes | Baixa | Uma alteração indevida nesses pontos não seria detectada. | Acrescentar os dois casos. | Aberta |
| [S5-17](#s5-17) | `Context` e `Message` não validam tipos em execução | Etapas 2 e 5 | Implementação | Baixa | Um tipo incorreto falha longe da origem. | Avaliar a validação junto com a implementação dos canais. | Aberta |
| [S5-18](#s5-18) † | Sem verificador de tipos nem linter | Sprint 4; reafirmada nas Etapas 2 e 6 | Testes | Baixa | Erros de tipo dependem de testes e revisão. | Escolher e configurar as ferramentas. | Aberta |
| [S5-19](#s5-19) | Esquema do banco sem versão | Consolidação | Infraestrutura | Baixa | Uma mudança futura na tabela não teria caminho de migração. | Definir o versionamento antes da primeira alteração do esquema. | Aberta |
| [S5-20](#s5-20) | Renderização dos diagramas não conferida | Etapa 6 | Documentação | Informativa | Um erro de sintaxe deixaria o diagrama ilegível. | Conferir a visualização no GitHub após o envio. | Aberta |

### Detalhes das pendências abertas

#### S5-01

**Janela de contexto do modelo sem gerenciamento.** O limite conta entradas, não tokens. Se o histórico recuperado exceder a capacidade do modelo, o provider rejeita a solicitação e o AI Engine devolve `ControlledFailureResult`. Como falhas não são gravadas, o recorte não avança, e todas as mensagens seguintes daquela conversa falham, mesmo as curtas e mesmo após reiniciar a aplicação. Outras conversas não são afetadas. O comportamento foi reproduzido na revisão da Etapa 6 com uma capacidade simulada. Contorno: reduzir `MEMORY_HISTORY_LIMIT`.

#### S5-02

**Mensagens em texto aberto, em arquivo legível por outros usuários da máquina.** O SQLite grava o conteúdo sem cifragem, e o provider não define permissões: com a configuração padrão deste ambiente, o arquivo foi criado com modo `0644`. O `.gitignore` também não cobre arquivos de banco; um caminho dentro do repositório poderia ser versionado por engano. Contorno: usar um diretório de acesso restrito, fora do repositório.

#### S5-03

**Chamada real à API da OpenAI não executada.** O Adapter é testado com o SDK real sobre transporte HTTP simulado. O teste opcional envia uma única mensagem: mesmo quando executado, não valida o envio de histórico. Depende de credenciais e pode gerar custo.

#### S5-04

**Sem retenção, limpeza ou exclusão de conversas.** A ADR-027 deixa TTL fora do escopo, e `IMemoryProvider` só oferece leitura e acréscimo. Qualquer exclusão exige acesso direto ao arquivo.

#### S5-05

**Turnos não gravados sob muitas gravações simultâneas no SQLite.** O SQLite admite um escritor por vez, e cada operação espera até 5 s pelo bloqueio. Na medição em disco (ext4), feita antes do ajuste final do ciclo de vida das conexões, 50 gravações simultâneas não falharam, 100 tiveram de 0 a 24 falhas e 200, de 6 a 82. Todas foram explícitas (`MemoryProviderError`), sem corrupção. Não há retry, conforme a ADR-027.

#### S5-06

**Atraso da resposta e do cancelamento com o SQLite bloqueado.** A espera de até cerca de 5 s vale por comando, na recuperação e na gravação, e pode se acumular: a revisão da Etapa 5 mediu 9,0 s em uma gravação. Um cancelamento só é entregue quando a chamada em andamento termina; na Etapa 3, um `wait_for` de 0,1 s retornou após 5,01 s.

#### S5-07

**Response pronta perdida em cancelamento durante a gravação.** O Orchestrator aguarda o Recorder antes de devolver a Response e preserva o cancelamento. Uma nova tentativa do chamador pode duplicar o turno ([S5-23](#limitações-conhecidas-e-aceitas)).

#### S5-08

**Exceção inesperada na gravação não informa que a Response existia.** As ADRs 019 e 027 mandam propagar exceções inesperadas "mantendo explícito que a Response já foi construída". O Orchestrator as propaga, mas sem essa indicação. `MemoryProviderError` não é afetado: nesse caso, a Response é entregue.

#### S5-09

**Texto com surrogate isolado causa exceção no Adapter OpenAI.** Um texto sem representação em UTF-8, que pode chegar por JSON com escape `\ud800`, causa `UnicodeEncodeError` ao montar a requisição. Os Memory Providers já o tratam como `MemoryProviderError`.

#### S5-11

**Valor de `MEMORY_HISTORY_LIMIT` não definido por ambiente.** A ADR-027 exige um limite explícito, sem fixar um número. A configuração é obrigatória e não tem padrão. Um valor ímpar pode iniciar o recorte por uma resposta do assistente sem a pergunta, pois cada turno ocupa duas entradas. O código aceita valores ímpares.

#### S5-12

**Compatibilidade com Python 3.10 sem verificação contínua.** A suíte foi executada em 3.10.12 na Etapa 6, em um ambiente temporário. O repositório não tem integração contínua nem arquivo de versões fixadas. No 3.10, `httpx2` e `jiter` são resolvidos em versões anteriores às do ambiente de desenvolvimento, pois as atuais exigem o Python 3.11.

#### S5-13

**`aiosqlite` limitado a `<0.23` por depender de atributo interno.** O aiosqlite 0.22.1 pode deixar conexão e thread abertas quando a abertura falha ou é cancelada. `_Connection` corrige isso com o atributo privado `_tx`. Desde a [Parte 4 da Sprint 7](../reports/sprint-7/part-4-implementation-report.md), esse código está em `SQLiteConnection`, compartilhada pelos adapters SQLite.

#### S5-14

**Verificação de logs do SDK da OpenAI não automatizada.** A ausência de conteúdo foi confirmada manualmente com o `openai` 3.76.1. O teste automatizado cobre os Memory Providers e o AI Engine com um provider simulado.

#### S5-15

**Regressões de bloqueio podem travar a suíte.** Os testes usam `asyncio.wait_for` e prazos próprios, que não interrompem uma chamada que bloqueie o event loop nem uma espera pela thread do SQLite. Defeitos injetados nas Etapas 1 e 3 travaram a execução.

#### S5-16

**Dois comportamentos do Recorder sem teste específico.** Sobreviveram à injeção de defeitos: gravar o papel da mensagem original em vez de `user`, e tratar um Recorder que avalia como falso como se estivesse ausente. O código atual está correto em ambos.

#### S5-17

**`Context` e `Message` não validam tipos em execução.** `Context(memory_entries="abc")` e `Context(conversation_id="")` são aceitos. `Message` aceita conteúdo que não é texto, o que é anterior à Sprint; se um Executor responder a ele, o Recorder levanta `TypeError` depois de construída a Response. Exige violar os type hints.

#### S5-18

**Sem verificador de tipos nem linter.** Já constava como evolução futura no [registro da Sprint 4](sprint-04-tool-engine.md#pendências-e-limitações).

#### S5-19

**Esquema do banco sem versão.** A tabela é criada com `CREATE TABLE IF NOT EXISTS`, e `user_version` permanece em 0. Não há efeito enquanto o esquema não mudar.

#### S5-20

**Renderização dos diagramas não conferida.** Os diagramas Mermaid deste registro e do [AI Engine](../architecture/04-components/09-ai-engine.md#11-ciclo-de-vida) foram conferidos somente por leitura.

### Decisões arquiteturais futuras

Os itens abaixo registram a necessidade de decisão. Nenhuma alternativa está aprovada, e nenhuma ADR foi criada.

| Pendência | Problema que exige decisão | Por que a arquitetura atual não resolve | Alternativas a avaliar |
|---|---|---|---|
| S5-01 | Como manter o histórico dentro da capacidade do modelo. | A ADR-027 limita por entradas e exclui tokens, truncamento e sumarização; falhas não são gravadas, e o AI Engine não distingue essa rejeição das demais. | Limite por tamanho ou tokens; redução do histórico após a rejeição; categoria própria de erro no contrato do AI Provider; sumarização. Avaliar também qual componente aplica a política. |
| S5-02 | Que proteção as conversas armazenadas exigem. | As ADRs não tratam de confidencialidade em repouso. | Permissões restritas na criação do arquivo; cifragem do disco; cifragem do banco ou do conteúdo, com gestão de chaves. |
| S5-04 | Por quanto tempo guardar e como excluir conversas. | TTL está fora do escopo da ADR-027, e o contrato não tem exclusão. | Operação de exclusão em `IMemoryProvider`; expiração por tempo ou quantidade; rotina operacional externa ao Core. |
| S5-07 e S5-08 | Se a entrega da Response deve depender do desfecho da gravação. | A ADR-024 exige aguardar o Recorder em sequência, e as ADRs 019 e 027 não definem como indicar que a Response já existia. | Manter a espera e transportar a Response na exceção; limitar o tempo da gravação; gravar após a entrega, com garantias a definir. |

### Limitações conhecidas e aceitas

| ID | Limitação | Origem | Categoria | Prioridade | Impacto | Fundamento e próxima ação | Situação |
|---|---|---|---|---|---|---|---|
| S5-21 | Turnos simultâneos da mesma conversa podem usar o mesmo histórico e são gravados na ordem de conclusão | Etapa 5 | Arquitetura | Informativa | Histórico fora da ordem de início. | ADR-027. Rever se surgir um canal que envie mensagens em paralelo. | Aceita |
| S5-22 | SQLite é local e InMemory é volátil; não há coordenação entre nós | Etapa 3 | Infraestrutura | Informativa | Não atende a uma implantação distribuída. | ADR-027. Um novo provider pode ser criado sobre `IMemoryProvider`. | Aceita |
| S5-23 | Resultado incerto de uma gravação cancelada durante ou após o COMMIT; não há retry | Etapa 3 | Operação | Informativa | Repetir a operação pode duplicar o turno. A gravação nunca é parcial. | ADR-027 e contrato de `IMemoryRecorder`. Deduplicação exigiria decisão própria. | Aceita |
| S5-24 | A retomada de esclarecimentos não recebe memória | Etapa 5 | Arquitetura | Informativa | Uma execução retomada não usa o histórico. | Fora do escopo da ADR-027. | Aceita |
| S5-25 | Uma variante de `Result` sem política aprovada não é gravada nem registrada em log | Etapa 5 | Arquitetura | Informativa | Uma variante nova ficaria fora do histórico até ser incluída. | Escolha conservadora, coberta por teste. Rever ao criar uma variante. | Aceita |
| S5-26 | O diretório do banco precisa existir | Etapa 3 | Operação | Informativa | Sem ele, cada operação falha, e a conversa segue sem memória. | Documentado no README e no provider. | Aceita |
| S5-27 | Um Step síncrono só é rejeitado depois de executar seu corpo | Etapa 1 | Implementação | Informativa | Efeitos do Step podem ocorrer antes do erro. | A falha é explícita (`PipelineStepError`). | Aceita |
| S5-28 | Fechar o event loop à força, com operações pendentes, deixa a conexão para o coletor de lixo | Etapa 3 | Implementação | Informativa | `ResourceWarning`; nada é gravado. | Fora do uso normal: `asyncio.run` não passa por isso. | Aceita |
| S5-29 | Conexões já fechadas aguardam o coletor de lixo | Etapa 3 | Implementação | Informativa | Uso de memória desprezível. | Consequência do contorno de S5-13. | Aceita |
| S5-30 | Um limite com mais de 4.300 dígitos é recusado com mensagem genérica | Etapa 4 | Operação | Informativa | A mensagem não cita a variável. | Irrelevante na prática. | Aceita |

### Pendências resolvidas durante a Sprint

A prioridade indica a gravidade do problema quando foi identificado.

| ID | Pendência | Origem | Categoria | Prioridade | Resolução | Situação |
|---|---|---|---|---|---|---|
| S5-31 | Documentos ainda descreviam o Pipeline como síncrono | Etapa 1 | Documentação | Média | Textos corrigidos na Etapa 1. | Resolvida |
| S5-32 | ADR-027 ausente da tabela de ADRs do status | Etapa 1 | Documentação | Baixa | Incluída na Etapa 2. | Resolvida |
| S5-33 | Contrato não definia o tratamento de `sequence` recebida | Etapa 2 | Arquitetura | Baixa | O provider ignora o valor e atribui outro (Etapa 3). | Resolvida |
| S5-34 | Contrato não definia `limit` não positivo | Etapa 2 | Arquitetura | Baixa | `ValueError` nos providers (Etapa 3) e na composição (Etapa 4). | Resolvida |
| S5-35 | Ordem, recorte e atomicidade sem comprovação | Etapa 2 | Testes | Média | Suíte comum aos dois providers (Etapa 3). | Resolvida |
| S5-36 | Nenhum teste garantia que `MemoryProviderError` herda de `Exception` | Etapa 2 | Testes | Baixa | Teste acrescentado na Etapa 2. | Resolvida |
| S5-37 | Conteúdo das mensagens nos logs DEBUG do `aiosqlite` | Etapa 3 | Segurança | Alta | Parâmetros omitidos do `repr`, com teste. | Resolvida |
| S5-38 | Conexão e thread abertas após cancelamento ou encerramento do event loop | Etapa 3 | Implementação | Média | Ciclo de vida reescrito em `_Connection` e revisado de novo. | Resolvida |
| S5-39 | Providers divergiam com texto não codificável, e a causa do erro continha a mensagem | Etapa 3 | Implementação | Baixa | Validação comum, sem causa encadeada. | Resolvida |
| S5-40 | Log de erro indevido em abertura cancelada | Etapa 3 | Implementação | Baixa | Causa removida, com teste de regressão. | Resolvida |
| S5-41 | Verificação de texto lenta em mensagens enormes | Etapa 3 | Implementação | Baixa | Usa a codificação nativa do Python. | Resolvida |
| S5-42 | Atraso e incerteza do cancelamento não documentados | Etapa 3 | Documentação | Baixa | Docstring do provider e contrato do Recorder. | Resolvida |
| S5-43 | Cancelamento perdido na espera pela thread sem teste | Etapa 3 | Testes | Baixa | Teste acrescentado na Etapa 3. | Resolvida |
| S5-44 | Documentos ainda descreviam a recuperação como pendente | Etapa 4 | Documentação | Média | Textos e árvore de arquivos corrigidos na Etapa 4. | Resolvida |
| S5-45 | Limite com dígitos especiais, como `²`, sem teste | Etapa 4 | Testes | Baixa | Caso acrescentado na Etapa 4. | Resolvida |
| S5-46 | `IMemoryRecorder` ausente das dependências permitidas do Orchestrator | Etapa 5 | Documentação | Média | Documento atualizado na Etapa 5. | Resolvida |
| S5-47 | Cancelamento da gravação e variantes desconhecidas ou derivadas de `Result` sem teste | Etapa 5 | Testes | Baixa | Testes acrescentados na Etapa 5. | Resolvida |
| S5-48 | Atraso máximo e exceção das falhas controladas descritos com imprecisão | Etapa 5 | Documentação | Baixa | Textos corrigidos na Etapa 5. | Resolvida |
| S5-49 | Suíte não executada em Python 3.10 | Etapas 1 a 5 | Compatibilidade | Média | Executada em 3.10.12 na Etapa 6. O interpretador existia no sistema, ao contrário do que relatos anteriores informavam. A verificação contínua segue em S5-12. | Resolvida |
| S5-50 | Contrato do AI Provider preservava o papel de origem da mensagem atual | Etapa 6 | Arquitetura | Baixa | Definido que a mensagem atual é sempre do usuário; documento e testes atualizados. | Resolvida |
| S5-51 | Nenhum teste enviava mais de quatro entradas ao AI Engine | Etapa 6 | Testes | Baixa | Teste acrescentado na Etapa 6. | Resolvida |
| S5-52 | Verificação de imports do AI Engine era parcial | Etapa 6 | Testes | Baixa | Teste reforçado na Etapa 6. | Resolvida |
| S5-53 | Este registro informava revisão independente só a partir da terceira etapa | Consolidação | Documentação | Baixa | Corrigido: as seis etapas foram revisadas. | Resolvida |

### Pendências resolvidas após a Sprint

| ID | Pendência | Origem | Categoria | Prioridade | Resolução | Situação |
|---|---|---|---|---|---|---|
| [S5-10](#s5-10) | Nenhum canal fornece o `ConversationId` | Sprint 4; reafirmada nas Etapas 4 a 6 | Implementação | Média | A API HTTP da Sprint 8 o fornece, e a origem da identidade foi definida na ADR-035. | Resolvida em 2027-01-01 |

#### S5-10

**Nenhum canal fornece o `ConversationId`.** `main.py` encerra com uma mensagem, e nenhum código fora dos testes chama `compose_sqlite_memory`.

Esse era o estado ao fim da Sprint 5. A resolução sugerida tinha duas partes: implementar um canal e definir a origem da identidade. A Sprint 8 atendeu às duas:

- **Canal:** `POST /v1/chat` recebe `conversation_id` e o converte em `ConversationId`. `main.py` inicia a API, e `open_chat_service` chama `compose_sqlite_memory` quando a memória está configurada.
- **Origem da identidade:** vem do cliente, conforme a [ADR-035](../adr/ADR-035-http-api-boundary-and-contracts.md#contrato-de-entrada).
- **Testes:** em `tests/integration/`, `test_conversation_continues_and_is_isolated_from_the_others`, `test_sqlite_conversation_survives_a_restart` e `test_production_composition_answers_over_http`; com o servidor real, `test_official_command_serves_a_conversation_and_shuts_down`.

A API não autentica o cliente: quem conhece um identificador pode continuar a conversa. Essa limitação é tratada na ADR-035.
