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
| `message_id` | Mensagem individual. |
| `conversation_id` | Conversa estável dentro do canal. |
| `interaction_id` | Interação lógica que pode atravessar execuções. |
| `execution_id` | Execução individual do Core; recuperação do mesmo claim cria novo ID. |
| `continuation_reference` | Referência opaca a uma etapa de continuidade. |

`Request` e `Context` são argumentos independentes do Executor. `Request` contém `message`, obrigatória, e pode conter `interaction_id` somente quando a Application Layer tiver validado previamente a interação. `conversation_id`, `execution_id`, o identificador de deduplicação e `continuation_reference` não pertencem a `Request`; tampouco há campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id` ou timestamps. O Adapter fornece a referência externa de continuidade; a Application Layer a valida e associa à conversa e ao participante, encaminhando apenas o `interaction_id` validado. O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle e é distinto de `Message.id`. `Request` não contém `Context`, histórico conversacional ou estado operacional persistido do Lifecycle.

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
4. Novo `NeedsInputResult` retorna a interação a `AwaitingClarification`, renova o TTL e gera referência para a nova etapa.
5. Resultado terminal de interação persistida transita para `Completed`.

## 5. Continuidade e validação

`continuation_reference` é opaca e não confiável apenas porque chegou pelo Adapter. Antes da retomada, validar:

- existência da referência;
- associação à conversa correta e ao participante correto;
- validade temporal;
- estado atual e etapa correspondente;
- ausência de claim incompatível ou já consumido.

Referências inválidas são rejeitadas e não são automaticamente associadas a outra interação. Cada etapa de esclarecimento tem referência própria: ao entrar em `AwaitingClarification`, gera-se a referência e ela é associada aos metadados de saída da resposta; quando a resposta válida é consumida, invalida-se a referência anterior; nova etapa recebe nova referência. Referências antigas não iniciam execução. Formato e tecnologia são adiados para implementação.

## 6. Política de esclarecimentos

`clarification_attempt` conta respostas válidas de esclarecimento consumidas, não execuções técnicas. Cada resposta válida consumida incrementa o contador em 1; portanto, a primeira resposta válida resulta em 1, partindo do valor inicial 0.

| Situação | Valor/efeito |
|---|---|
| Primeira execução | 0. |
| Cada resposta válida de esclarecimento consumida | Incrementa o contador em 1. |
| Nova interação independente | Reinicia em 0. |
| Retry técnico, falha de infraestrutura ou recuperação do mesmo claim | Não incrementa. |

Lifecycle é a fonte da verdade operacional. A Application Layer fornece ao adapter específico do Tool Engine um `ToolEngineExecutionContext` auxiliar com informações próprias da política de execução, incluindo `clarification_attempt`. Esse contexto auxiliar não altera o contrato geral `execute(request: Request, context: Context) -> Result`, não adiciona o contador a `Request` nem a `Context` geral e não utiliza estado mutável compartilhado para transportar essas informações. O adapter da Application Layer implementa o Executor geral, obtém o contexto auxiliar específico da execução e chama o contrato especializado do Tool Engine. Orchestrator não conhece essa particularidade.

Se, após uma resposta válida consumida, ainda faltarem informações e o limite da política tiver sido atingido, o Tool Engine não solicita outro esclarecimento e retorna `NegativeResult`, que encerra essa execução. Com base no estado e na política de esclarecimentos, o Lifecycle então aplica a transição terminal da interação persistida. `NegativeResult`, por si só, não determina o encerramento da interação.

## 7. Concorrência e deduplicação

Claim de retomada usa controle de versão ou compare-and-swap (CAS) equivalente. Apenas uma execução adquire o claim em determinado momento. A operação protege contra retomadas simultâneas, consumo duplicado da mesma mensagem, incremento duplicado de contador e transições com estado desatualizado; transições inválidas são rejeitadas.

A deduplicação persistente é restrita a retomadas de interações persistidas. É vinculada atomicamente ao claim e utiliza `message_id` combinado com escopo de canal e conversa. Mensagem já consumida não pode iniciar outra execução como novo consumo, incrementar o contador novamente ou produzir efeitos duplicados.

### Recuperação do mesmo claim

Lease vencido inicia avaliação, não prova falha. Se repetição for comprovadamente segura:

1. identificar claim original e mensagem de retomada;
2. substituir atomicamente o lease;
3. reutilizar `message_id` e identidade do claim;
4. não classificar mensagem como novo consumo;
5. manter `clarification_attempt`;
6. atribuir novo `execution_id` à nova tentativa.

Aplicação preserva ou recupera dados validados necessários à reconstrução. Sem esses dados, não reconstrói automaticamente e exige reconciliação conservadora; mensagem duplicada não vira nova resposta. Idempotência externa continua a cargo do componente executor. Mensagens da primeira execução não recebem garantia de deduplicação persistente.

## 8. TTL e Execution Lease

TTL limita o tempo em `AwaitingClarification`: começa ao entrar nesse estado, renova quando retomada produz outro `NeedsInputResult`, não renova ao terminar e é configurável pela aplicação. Ao vencer, a interação passa a `Expired` e a referência deixa de ser válida. Expiração pode ser efetivada durante validação ou por outro mecanismo da aplicação, sempre protegendo a concorrência com claims. Expiração lógica não exige remoção física; retenção e limpeza são responsabilidades separadas.

Execution Lease aplica-se somente a interação persistida retomada e reivindicada; representa validade da posse da execução e sua duração é configurável. Ao expirar, inicia avaliação de recuperação. Só se substitui/renova atomicamente e repete se for comprovadamente seguro, mantendo `InExecution`, claim e dados da mensagem original sem novo incremento. Operação externa insegura ou de resultado desconhecido leva a `RecoveryRequired`. Na dúvida sobre segurança, prevalece reconciliação; não se repetem automaticamente operações não idempotentes ou de resultado desconhecido.

## 9. Persistência e cenários de falha

Para as regras gerais de classificação, captura, propagação, conversão em `ControlledFailureResult`, fronteira externa e logging, consulte [Core Execution Contracts](09-core-execution-contracts.md). Esta seção registra somente os efeitos das falhas sobre o estado operacional do Interaction Lifecycle.

A persistência inicial é seletiva: somente quando interação precisa aguardar esclarecimento. Não se persistem todas as mensagens ou execuções.

### Falha ao persistir `AwaitingClarification`

A pergunta não é enviada, o fluxo normal de resposta é interrompido e a falha conhecida é convertida pelo Decorator em `ControlledFailureResult`. A falha é registrada por observabilidade independente. Não solicitar informação que não possa ser preservada para continuidade.

### Falha ao persistir `Completed`

A resposta terminal original não é enviada como encerramento confirmado. Decorator interrompe o fluxo e retorna `ControlledFailureResult` indicando que não foi possível confirmar a transição; a interação fica sujeita à recuperação e não se presume persistida como `Completed`. O resultado produzido pelo Decorator não passa novamente pelo mesmo Observer. A operação externa originária não é repetida automaticamente.

Falhas durante ou após execução de operação externa cujo resultado seja incerto não autorizam repetição automática. O procedimento depende de segurança/idempotência demonstrável ou reconciliação conforme seção 11. Falhas de persistência são observáveis por mecanismo independente do armazenamento do Lifecycle.

### Falha durante uma retomada

A decisão depende de ser possível comprovar se o Executor começou:

| Momento da falha | Ação sobre a interação reivindicada |
|---|---|
| Claim já realizado, mas falha comprovadamente anterior ao início do Executor | Liberar o claim atomicamente e retornar a interação para `AwaitingClarification`. |
| Falha após o início do Executor | Manter `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. |
| Não é possível determinar se o Executor começou | Tratar conservadoramente como potencialmente executada e manter `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. |

Não se presume que uma operação externa deixou de ocorrer apenas porque houve falha ou interrupção. Manter `InExecution` nos dois últimos casos não autoriza repetir a operação; a decisão posterior segue as regras de lease, segurança demonstrável e reconciliação.

## 10. Falhas de entrega pelo canal

Persistência e envio são operações independentes. Se `AwaitingClarification` estiver persistido e o envio falhar, mantém-se estado e associação da referência à etapa pendente; não há rollback. O envio pode ser repetido idempotentemente. Não se cria interação nem referência nova para a mesma etapa por falha de entrega.

## 11. RecoveryRequired e reconciliação

`RecoveryRequired` aplica-se somente a interação persistida que já passou por retomada e impede repetir operação de resultado desconhecido sem avaliação de segurança.

O componente ou Executor responsável pela operação externa verifica seu resultado. Lifecycle registra a reconciliação e aplica a transição:

| Verificação | Ação |
|---|---|
| Operação confirmada concluída | `Completed`. |
| Confirmada não executada e segura para repetir | `InExecution`. |
| Resultado desconhecido | Permanece `RecoveryRequired`. |

O processo inicial de reconciliação é explícito e manual, coordenado pela camada de aplicação. Não são introduzidos nesta decisão workers automáticos, filas de reconciliação, processamento assíncrono obrigatório ou repetição automática de operações incertas. A arquitetura não garante recuperação global de falhas na primeira execução. Não se presume repetição segura quando ela não puder ser demonstrada.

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

Não definidos pela ADR: assinaturas e estruturas de interfaces; tecnologia de armazenamento; formato concreto da `continuation_reference`; estrutura concreta de Application Output Contract; mecanismo de composição da aplicação; prazos configurados de TTL e lease; mecanismo de retenção/limpeza; estratégia de workers, filas, eventos ou Outbox; recuperação automática/global; detalhes de implementação do reenvio idempotente. Este documento não escolhe essas alternativas.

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
