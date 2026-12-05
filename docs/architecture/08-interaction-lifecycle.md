# Interaction Lifecycle

**Status:** Especificação arquitetural derivada da ADR-014 aceita  
**ADR:** [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)

Este documento detalha a operação do Interaction Lifecycle. As garantias e limites decisórios são estabelecidos pela ADR-014; este documento não aprova interfaces, tecnologias ou comportamentos expressamente adiados.

## 1. Visão geral e responsabilidades

O Interaction Lifecycle gerencia o estado operacional das interações que aguardam esclarecimentos entre execuções. Pertence à Application Layer e não é um gerenciador genérico de sessões ou conversas.

Um Executor Decorator envolve Executors selecionáveis pela aplicação, preservando `execute(request: Request, context: Context) -> Result`. Antes de devolver o resultado ao Orchestrator, observa-o sincronamente por um Typed Observer. O Observer reconhece `NeedsInputResult` e resultados terminais e solicita transições ao Lifecycle; não armazena estado, constrói Response ou contém política de negócio.

O Lifecycle mantém os registros das interações que precisam de continuidade: cria e localiza interações pendentes, registra e atualiza estados, realiza claims atômicos para retomada, encerra e expira interações e protege contra concorrência e retomadas duplicadas.

O Lifecycle persiste estados e aplica transições. Não executa Tools, seleciona Executors, constrói Responses nem recupera memória conversacional. Orchestrator coordena por contratos e não interpreta variantes de `Result` para gerenciar continuidade. O `NeedsInputResult` é observado antes da construção da resposta: a persistência de `AwaitingClarification` ocorre antes do envio da pergunta, e uma falha nessa persistência impede o envio. ResponseBuilder continua recebendo `Result` e produzindo `Response`, sem interpretar suas variantes. A aplicação usa contrato de saída separado para transportar Response e metadados de continuidade ao Adapter, que os encaminha ao canal. A estrutura concreta desse contrato permanece a definir.

Memory Provider mantém responsabilidade sobre memória conversacional; Tool Engine não controla a continuidade geral. Reconciliação de operação externa cabe ao componente/Executor responsável pela operação; Lifecycle registra o resultado e aplica a transição.

## 2. Conceitos, identificadores e dados

| Identificador | Uso |
|---|---|
| `Message.id` | Identificador interno de uma mensagem. |
| `conversation_id` | Conversa estável dentro do canal. |
| `interaction_id` | Interação lógica que pode atravessar execuções. |
| `execution_id` | Execução individual do Core; recuperação do mesmo claim cria novo ID. |
| `continuation_reference` | Referência opaca a uma etapa de continuidade. |
| `source_message_id` | Identificador original da mensagem fornecido pelo canal, usado na chave de deduplicação. |

`Request` e `Context` são argumentos independentes do Executor. `Request` contém `message`, obrigatória, e pode conter `interaction_id` somente quando a Application Layer tiver validado previamente a interação. `conversation_id`, `execution_id`, o identificador de deduplicação e `continuation_reference` não pertencem a `Request`; tampouco há campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id` ou timestamps. O Adapter fornece a referência externa de continuidade; a Application Layer a valida e associa à conversa e ao participante, encaminhando apenas o `interaction_id` validado. O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle e é distinto de `Message.id`. `Request` não contém `Context`, histórico conversacional ou estado operacional persistido do Lifecycle.

### InteractionRecord e InteractionRepository

`InteractionRecord` é o modelo conceitual do estado operacional persistido, não um schema físico. Reúne somente dados necessários ao Lifecycle; não armazena `Request`, `Context`, histórico conversacional completo nem resultados temporários de Tools. Seus dados conceituais são:

- identidade e associação: `interaction_id`, `conversation_id`, `participant_id` e `status`;
- concorrência e tempos: `version`, `created_at`, `updated_at` e `expires_at`;
- esclarecimento: `clarification_id` e `clarification_attempt`;
- execução retomada: `lease_id`, `lease_expires_at`, `execution_started_at` e `execution_reference`;
- continuidade e deduplicação: `continuation_reference` e `processed_message_ids`.

`processed_message_ids` pode residir em uma estrutura de deduplicação separada do `InteractionRecord`. Essa estrutura associa os registros à chave obrigatória `channel_id + conversation_id + source_message_id`; `channel_id` não é campo obrigatório do `InteractionRecord`. O valor de `continuation_reference` é representado conceitualmente no estado, mas somente seu hash é armazenado. `execution_reference` aponta para informações necessárias à reconstrução da execução; o Lifecycle não passa a ser proprietário dessas informações. O identificador de origem usado na deduplicação é `source_message_id`, não `Message.id`.

`InteractionRepository` é um port da Application Layer. Garante persistência e atomicidade das operações solicitadas, mas não implementa regras de transição, políticas de negócio, retry ou recuperação. O Lifecycle/Application Layer decide quais transições solicitar e interpreta os resultados do Repository.

`Context` contém informações transitórias, explicitamente estruturadas e relevantes para a execução atual; permite compartilhá-las entre componentes quando necessário. É imutável: componentes retornam uma nova instância quando enriquecem as informações ou a mesma instância quando não há alteração. Não é memória, histórico conversacional, estado persistido ou recipiente genérico de dados. Sua estrutura concreta e seus campos ainda não estão aprovados.

`participant_id` é normalizado pela integração confiável do canal, nunca aceito como confiável apenas por ter sido informado pelo usuário. Antes do claim, a aplicação valida conjuntamente `continuation_reference`, `conversation_id` e `participant_id`.

## 3. Máquina de estados

| Estado | Significado |
|---|---|
| `InExecution` | Interação sendo processada. Na primeira execução é transitório e não persistido. |
| `AwaitingClarification` | Interação persistida aguardando resposta válida. |
| `Completed` | Interação persistida encerrada. |
| `Expired` | Validade temporal da interação pendente excedida. |
| `RecoveryRequired` | Resultado da execução retomada é incerto e exige reconciliação. |

Transições permitidas:

| Origem | Evento/condição | Destino |
|---|---|---|
| `InExecution` inicial transitório | Resultado terminal | Sem registro persistido. |
| `InExecution` inicial transitório | `NeedsInputResult` persistível | `AwaitingClarification`. |
| `AwaitingClarification` | Claim válido e atômico | `InExecution`. |
| `InExecution` de retomada, com claim realizado | Falha comprovadamente anterior ao início do Executor; claim liberado atomicamente | `AwaitingClarification`. |
| `AwaitingClarification` | TTL expirado | `Expired`. |
| `InExecution` de retomada | Novo `NeedsInputResult` | `AwaitingClarification`. |
| `InExecution` de retomada | Resultado terminal | `Completed`. |
| `InExecution` reivindicado | Lease expirado e repetição comprovadamente segura | Permanece `InExecution`, com substituição atômica do lease. |
| `InExecution` reivindicado | Lease expirado e operação insegura/incerta | `RecoveryRequired`. |
| `RecoveryRequired` | Operação confirmada concluída | `Completed`. |
| `RecoveryRequired` | Confirmada não executada e segura para repetir | `InExecution`. |
| `RecoveryRequired` | Resultado desconhecido | Permanece `RecoveryRequired`. |

Transições incompatíveis com o estado ou baseadas em versão desatualizada são rejeitadas. As variantes de `Result` encerram a execução atual; nenhuma variante, isoladamente, determina o encerramento da interação. O Lifecycle decide a transição conforme o estado e as regras aplicáveis. `Completed` só se aplica a interações já persistidas: uma primeira execução terminal não cria registro retroativo.

O Repository aplica Optimistic Concurrency Control usando `version`: atualizações são condicionais ao estado e à versão esperados, ocorrem atomicamente e incrementam a versão em caso de sucesso. Claim valida estado, versão e validade temporal, associa a mensagem de origem à deduplicação, transita para `InExecution`, incrementa `clarification_attempt` para uma resposta válida e atualiza `version` em uma operação atômica. Claims concorrentes não podem iniciar duas execuções. Expiração e reconciliação também persistem suas transições atomicamente.

Os resultados conceituais do Repository são `Success`, `NotFound`, `VersionConflict`, `StateConflict`, `Duplicate` e `ConditionNotMet`. A Application Layer interpreta esses resultados; o Repository não determina políticas do Lifecycle. Transações de persistência são separadas da execução de operações externas.

## 4. Fluxos de execução

### 4.1 Primeira execução

1. A aplicação constrói `Request` com `message` e, quando houver interação previamente validada, `interaction_id`; constrói `Context` separadamente a partir das informações transitórias explicitamente fornecidas.
2. A execução fica em `InExecution` somente enquanto processa, sem registro persistente.
3. Se o resultado for terminal, não se cria registro operacional.
4. Se produzir `NeedsInputResult`, Lifecycle persiste a interação em `AwaitingClarification`, associando uma referência à etapa.
5. Somente após persistência bem-sucedida a pergunta pode seguir pelo fluxo de resposta e ser enviada ao canal. O `NeedsInputResult` já foi observado pelo Typed Observer antes de chegar ao ResponseBuilder; este não interpreta a variante.

Não há garantia de deduplicação persistente nem de recuperação global para falhas ocorridas durante essa primeira execução. Se uma primeira execução for interrompida durante operação externa de resultado desconhecido, não se cria retroativamente registro `RecoveryRequired`; a responsabilidade por idempotência e recuperação permanece com o componente executor.

### 4.2 Retomada

1. Mensagem recebida apresenta uma referência opaca; a aplicação valida referência, conversa, participante, validade, estado, etapa e ausência de claim incompatível/consumido.
2. A aplicação faz claim atômico de `AwaitingClarification` para `InExecution` e registra a mensagem consumida.
3. Só após validação e claim a mensagem pode entrar no fluxo de execução.
4. Novo `NeedsInputResult` cria atomicamente um novo `clarification_id`, associa uma nova referência, retorna a interação a `AwaitingClarification` e renova o TTL. Criar essa etapa não incrementa novamente `clarification_attempt`.
5. Resultado terminal de interação persistida transita para `Completed`.

## 5. Continuidade e validação

`continuation_reference` é uma credencial externa opaca, aleatória, não sequencial e gerada com segurança criptográfica. O armazenamento mantém somente seu hash; unicidade é garantida pelo armazenamento e, em caso de colisão, gera-se nova referência. A referência não é reutilizada entre etapas, não integra `Request` e não deve aparecer em logs indiscriminados. `interaction_id` é o identificador interno validado que pode ser encaminhado a `Request`.

O Adapter transporta a referência e informações de canal; a Application Layer valida sua associação e validade. Antes da retomada, validar:

- existência da referência;
- associação ao canal correto;
- associação à conversa correta e ao participante correto;
- validade temporal;
- estado atual e etapa correspondente;
- ausência de claim incompatível ou já consumido.

Cada etapa de esclarecimento tem referência própria: ao entrar em `AwaitingClarification`, gera-se a referência e ela é associada aos metadados de saída da resposta; quando a resposta válida é consumida, a referência anterior é invalidada atomicamente. Resposta inválida não consome nem invalida a referência. Expiração e encerramento invalidam a referência. Referências antigas, consumidas, inválidas ou incompatíveis são rejeitadas e não iniciam execução nem são associadas a outra interação. Algoritmo, tamanho e biblioteca de geração não estão definidos.

Referências inválidas, inexistentes, expiradas ou incompatíveis são rejeitadas. A resposta externa não revela se uma referência pertence a outra conversa ou participante, nem expõe informações internas da interação.

## 6. Política de esclarecimentos

`clarification_attempt` conta respostas válidas de esclarecimento consumidas, não execuções técnicas. Cada resposta válida consumida incrementa o contador em 1 durante o claim atômico; portanto, a primeira resposta válida resulta em 1, partindo do valor inicial 0. Lifecycle mantém o estado e o contador; Repository garante a atomicidade do incremento com o claim.

| Situação | Valor/efeito |
|---|---|
| Primeira execução | 0. |
| Cada resposta válida de esclarecimento consumida | Incrementa o contador em 1. |
| Nova interação independente | Reinicia em 0. |
| Retry técnico, falha de infraestrutura ou recuperação do mesmo claim | Não incrementa. |

Lifecycle é a fonte da verdade operacional. A Application Layer fornece ao adapter específico do Tool Engine um `ToolEngineExecutionContext` auxiliar com informações próprias da política de execução, incluindo `clarification_attempt`. Esse contexto auxiliar não altera o contrato geral `execute(request: Request, context: Context) -> Result`, não adiciona o contador a `Request` nem a `Context` geral e não utiliza estado mutável compartilhado para transportar essas informações. O adapter da Application Layer implementa o Executor geral, obtém o contexto auxiliar específico da execução e chama o contrato especializado do Tool Engine. Orchestrator não conhece essa particularidade.

A estratégia responsável define se a resposta atende aos critérios de validade do esclarecimento. A Application Layer coordena essa validação antes do consumo; respostas inválidas não são consumidas, não incrementam o contador e não invalidam a referência. Tentativas inválidas e proteção contra abuso ficam fora do Lifecycle. Cada etapa é identificada por um novo `clarification_id`; respostas associadas a etapas anteriores são rejeitadas. O limite de esclarecimentos válidos pertence à estratégia responsável. Criar uma nova etapa não incrementa novamente `clarification_attempt`.

Se, após uma resposta válida consumida, ainda faltarem informações e o limite da política tiver sido atingido, o Tool Engine não solicita outro esclarecimento e retorna `NegativeResult`, que encerra essa execução. Com base no estado e na política de esclarecimentos, o Lifecycle então aplica a transição terminal da interação persistida. `NegativeResult`, por si só, não determina o encerramento da interação.

## 7. Concorrência e deduplicação

Claim de retomada usa Optimistic Concurrency Control baseado em `version` e atualizações condicionais e atômicas. Apenas uma execução adquire o claim em determinado momento. A operação valida estado e versão esperados e validade temporal, associa atomicamente a mensagem à deduplicação, transita para `InExecution`, incrementa o contador para a resposta válida consumida e incrementa a versão. Isso impede retomadas simultâneas, consumo ou incremento duplicado e transições com estado desatualizado; conflitos são apresentados como resultados conceituais do Repository definidos na seção 3.

A chave de deduplicação é `channel_id + conversation_id + source_message_id`. `source_message_id` é o identificador original fornecido pelo canal e é distinto de `Message.id`, identidade interna da mensagem no Assist Engine. A deduplicação persistente é restrita a retomadas de interações persistidas e é registrada atomicamente durante o claim. Registros são preservados enquanto a interação estiver em estado não terminal; sua retenção após estado terminal seguirá política posterior, ainda sem prazo definido.

Uma mensagem duplicada, inclusive enquanto o claim original estiver ativo, resulta em `Duplicate`: não cria claim nem execução, não incrementa contador e não produz novo efeito externo. A Application Layer interpreta o resultado e o Adapter pode enviar uma resposta técnica específica do canal; não há nova execução ou resposta de negócio para a duplicidade. O Adapter não persiste dados nem valida referências ou transições do Lifecycle.

### Recuperação do mesmo claim

Execution Lease é uma autorização temporária de execução para uma interação retomada. `lease_id` identifica a lease e é distinto de `execution_id`, que identifica a execução; cada Lease pertence a exatamente uma execução. A lease é adquirida durante o claim, tem duração configurável e registra `lease_expires_at`. Toda operação que altera o estado de uma interação retomada valida `interaction_id`, `lease_id`, `execution_id`, a versão esperada e a validade temporal da Lease, comparando o instante atual com `lease_expires_at`. Lease expirado não autoriza atualizações posteriores. Sua renovação é explícita e atômica; renovações não podem prolongar indefinidamente execuções abandonadas sem evidências de atividade.

Lease vencido inicia avaliação, não prova falha. Lifecycle coordena essa avaliação; o componente proprietário da operação verifica os efeitos externos. Se repetição for comprovadamente segura:

1. identificar claim original e mensagem de retomada;
2. substituir atomicamente o lease;
3. reutilizar `message_id` e identidade do claim;
4. não classificar mensagem como novo consumo;
5. manter `clarification_attempt`;
6. atribuir novo `execution_id` à nova tentativa.

Aplicação preserva ou recupera dados validados necessários à reconstrução. Sem esses dados, não reconstrói automaticamente e exige reconciliação conservadora; mensagem duplicada não vira nova resposta. Idempotência externa continua a cargo do componente executor. Mensagens da primeira execução não recebem garantia de deduplicação persistente.

## 8. TTL e Execution Lease

TTL limita o tempo em `AwaitingClarification`, independentemente do Execution Lease. É configurável, começa ao entrar nesse estado e renova ao criar nova etapa de esclarecimento; não renova ao terminar. A Application Layer fornece uma fonte de tempo controlada e injetável; timestamps persistidos usam UTC. A verificação ocorre sob demanda e a regra de expiração é `now >= expires_at`. A transição atômica para `Expired` invalida a referência. Expiração lógica não exige remoção física; retenção física segue política da infraestrutura ainda não definida.

Execution Lease aplica-se somente a interação persistida retomada e reivindicada; sua duração também é configurável. Sua expiração inicia avaliação de recuperação, não altera o TTL da interação nem comprova falha. Só se substitui/renova atomicamente e repete se for comprovadamente seguro, mantendo `InExecution`, claim e dados da mensagem original sem novo incremento. Operação externa insegura ou de resultado desconhecido leva a `RecoveryRequired`. Na dúvida sobre segurança, prevalece reconciliação; não se repetem automaticamente operações não idempotentes ou de resultado desconhecido.

## 9. Persistência e cenários de falha

Para as regras gerais de classificação, captura, propagação, conversão em `ControlledFailureResult`, fronteira externa e logging, consulte [Core Execution Contracts](09-core-execution-contracts.md). Esta seção registra somente os efeitos das falhas sobre o estado operacional do Interaction Lifecycle.

A persistência inicial é seletiva: somente quando interação precisa aguardar esclarecimento. Não se persistem todas as mensagens ou execuções.

### Falha ao persistir `AwaitingClarification`

A pergunta não é enviada, o fluxo normal de resposta é interrompido e a falha conhecida é convertida pelo Decorator em `ControlledFailureResult`. A falha é registrada por observabilidade independente. Não solicitar informação que não possa ser preservada para continuidade.

### Falha ao persistir `Completed`

A resposta terminal original não é enviada como encerramento confirmado. Conforme [Resultados e exceções](09-core-execution-contracts.md#resultados-e-exceções) e a ADR-014, o fluxo é interrompido e produz `ControlledFailureResult` indicando que não foi possível confirmar a transição; o resultado do Decorator não passa novamente pelo mesmo Observer. A interação permanece sujeita à recuperação e transita para `RecoveryRequired` quando aplicável, sem presumir que foi persistida como `Completed`. A operação externa originária não é repetida automaticamente; a reconciliação segue a seção 11.

Transações de persistência são curtas e limitadas à consistência dos dados do Lifecycle. Nenhuma Tool ou Business Module é executado dentro de uma transação de persistência; não há transação distribuída entre o Lifecycle e operações externas. A Application Layer coordena essas etapas separadamente.

Se a persistência necessária antes da execução falhar, a operação externa não é iniciada. Se a falha ocorrer após o início da operação externa, não se presume sucesso nem falha e não há repetição automática; aplica-se a avaliação e reconciliação da seção 11. Se a persistência do resultado/transição falhar, a transição não é considerada confirmada, a interação retomada permanece no estado operacional não terminal aplicável e uma resposta terminal não é enviada como encerramento confirmado. Falhas de persistência são observáveis por mecanismo independente do armazenamento do Lifecycle.

### Falha durante uma retomada

A decisão depende de ser possível comprovar se o Executor começou:

| Momento da falha | Ação sobre a interação reivindicada |
|---|---|
| Claim já realizado, mas falha comprovadamente anterior ao início do Executor | Liberar o claim atomicamente e retornar a interação para `AwaitingClarification`. |
| Falha após o início do Executor | Manter `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. |
| Não é possível determinar se o Executor começou | Tratar conservadoramente como potencialmente executada e manter `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. |

Não se presume que uma operação externa deixou de ocorrer apenas porque houve falha ou interrupção. Manter `InExecution` nos dois últimos casos não autoriza repetir a operação; a decisão posterior segue as regras de lease, segurança demonstrável e reconciliação.

## 10. Falhas de entrega pelo canal

Persistência e envio são operações independentes. Se `AwaitingClarification` estiver persistido e o envio falhar, mantém-se estado e associação da referência à etapa pendente; não há rollback nem nova execução. O envio pode ser repetido idempotentemente sem nova execução ou geração de referência. Não se cria interação nem referência nova para a mesma etapa por falha de entrega.

## 11. RecoveryRequired e reconciliação

`RecoveryRequired` aplica-se somente a interação persistida que já passou por retomada e impede repetir operação de resultado desconhecido sem avaliação de segurança. A reconciliação é explícita e sob demanda na primeira versão, sem workers ou repetição automática obrigatória. O Lifecycle coordena a recuperação; a Application Layer coordena a comunicação; o componente proprietário da operação verifica os efeitos externos; e o Repository persiste atomicamente o resultado.

O componente proprietário apresenta um dos resultados conceituais:

| Resultado | Significado |
|---|---|
| `Operation Completed` | Operação externa confirmada como concluída. |
| `Operation Not Performed` | Operação externa confirmada como não realizada. |
| `Operation Unknown` | Não foi possível determinar o resultado externo. |

Lifecycle registra a reconciliação e aplica a transição:

| Resultado e segurança | Ação |
|---|---|
| `Operation Completed` | `Completed`. |
| `Operation Not Performed` e repetição comprovadamente segura | `InExecution`. |
| `Operation Not Performed` e repetição não segura | Permanece `RecoveryRequired`. |
| `Operation Unknown` | Permanece `RecoveryRequired`. |

Segurança para nova execução é avaliada pelo componente proprietário da operação. Cada reconciliação tem um registro persistente conceitualmente append-only com `reconciliation_id`, `interaction_id`, `execution_id`, `outcome`, `evidence_reference` e `created_at`; estrutura física e retenção definitiva não estão definidas. Falha durante a reconciliação, ou falha ao persistir seu resultado, não confirma transição: a interação permanece em `RecoveryRequired` até uma reconciliação concluída. A arquitetura não garante recuperação global de falhas na primeira execução.

## 12. Integração com componentes

| Componente | Relação |
|---|---|
| Orchestrator | Coordena por contratos; não interpreta Result para administrar Lifecycle. |
| Executor Decorator | Envolve Executors e observa resultado antes de retornar ao Orchestrator. |
| Typed Observer | Reconhece resultados relevantes e solicita transições síncronas. |
| ResponseBuilder | Continua transformando Result em Response; não recebe estado de Lifecycle. |
| Adapter | Recebe contrato de saída separado com Response e metadados; encaminha ao canal. |
| Tool Engine | Recebe contexto especializado de esclarecimentos; não controla continuidade geral. |
| Memory Provider | Continua responsável por memória conversacional, não estado operacional pendente. |

O ponto de composição dos Decorators, a validação prévia e a estrutura do contrato de saída permanecem conforme decisões conceituais da ADR; detalhes concretos são adiados para implementação.

## 13. Observabilidade e segurança

Operações do Lifecycle devem ser observáveis, incluindo falhas de persistência, conflitos de claim, expiração de lease e necessidade de reconciliação. Quando disponíveis e aplicáveis, os registros dessas operações incluem `interaction_id` e `execution_id`, seguindo as regras gerais de logging e segurança do [contrato de execução](09-core-execution-contracts.md). A observabilidade permanece independente do armazenamento operacional.

## 14. Decisões adiadas

Permanecem pendentes as assinaturas das interfaces e os resultados físicos do Repository; schema físico e tecnologia de armazenamento; algoritmo, tamanho ou biblioteca específica para geração da `continuation_reference`; local e mecanismo concretos da `execution_reference`; valores padrão e parâmetros operacionais de TTL e lease; retenção de dados após estados terminais e política de limpeza física; estratégia de workers, filas, eventos ou Outbox; recuperação automática/global; implementação do reenvio idempotente; e estrutura concreta do Application Output Contract. A fonte de tempo, os timestamps UTC, a regra de expiração sob demanda e as propriedades de segurança do token estão definidos conceitualmente neste documento. Nenhuma alternativa física ou tecnológica é escolhida aqui.

## Referências

- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-002 — Arquitetura Hexagonal](../adr/ADR-002-hexagonal-architecture.md)
- [ADR-005 — Abstração de Provedores de Memória](../adr/ADR-005-memory-abstraction.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](../adr/ADR-012-context-as-execution-context.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
- [Tool Result Contract](10-tool-result-contract.md)
