# ADR-014 — Ciclo de Vida das Interações (Interaction Lifecycle)

- **Status:** Aceita
- **Data:** 2026-12-02

## 1. Contexto

Determinadas estratégias de execução podem precisar solicitar informações adicionais ao usuário antes de concluir uma operação. A execução atual termina com `NeedsInputResult`, e o sistema precisa preservar estado operacional entre execuções, validar a continuidade, impedir consumo concorrente e tratar expiração e resultados incertos.

`Context` representa uma execução, `Memory Provider` gerencia memória conversacional, `Tool Engine` executa estratégias baseadas em ferramentas e `Orchestrator` coordena por contratos sem interpretar variantes de `Result`. Nenhum desses componentes deve assumir o gerenciamento geral da continuidade.

## 2. Decisão arquitetural

Será introduzido o **Interaction Lifecycle**, responsabilidade da Application Layer para gerenciar interações que aguardam continuidade. Ele será independente do Core de domínio, Pipeline, Memory Provider e Tool Engine.

A persistência será seletiva: começa quando uma execução produz `NeedsInputResult` e precisa aguardar resposta. Um `Executor Decorator` observa resultados sincronamente por meio de um `Typed Observer` e solicita as transições pertinentes.

O Lifecycle mantém estados operacionais, valida referências, reivindica retomadas atomicamente, controla TTL e Execution Lease, garante consumo único de mensagens de retomada e coordena a recuperação conservadora de interações persistidas incertas. A especificação operacional está em [Interaction Lifecycle](../architecture/08-interaction-lifecycle.md).

## 3. Responsabilidades e limites

O Executor Decorator preserva o contrato geral `execute(request: Request, context: Context) -> Result`; observa o resultado antes de devolvê-lo ao Orchestrator e não implementa regras de negócio nem interpreta detalhes internos do Tool Engine. O Typed Observer reconhece `NeedsInputResult` e resultados terminais, solicita transições síncronas e não mantém armazenamento, constrói respostas ou implementa políticas de negócio.

O Lifecycle persiste estado e aplica transições. Não executa Tools, seleciona Executors, constrói Responses ou recupera memória conversacional. Não será criado `SessionManager` ou `ConversationManager` genérico.

O Orchestrator continua encaminhando `Result` ao ResponseBuilder sem interpretar suas variantes para gerenciar o Lifecycle. O ResponseBuilder recebe `Result` e produz `Response`; seu contrato não muda. A camada de aplicação associa metadados de continuidade por contrato de saída separado, transportando `Response` e metadados até o Adapter. O Adapter encaminha resposta e referência ao canal. A estrutura concreta desse contrato permanece indefinida.

## 4. Contratos, identidade e esclarecimentos

São distintos o identificador de deduplicação da mensagem recebida na origem, `Message.id` (identidade interna da entidade Message), `conversation_id` (conversa estável no canal), `interaction_id` (interação lógica que pode cruzar execuções), `execution_id` (execução individual do Core) e `continuation_reference` (etapa de continuidade). O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle, é usado para deduplicar mensagens de retomada e não é equivalente a `Message.id` nem integra `Request`.

`Request` contém `message`, obrigatório, e pode conter `interaction_id`, opcional, somente quando houver uma interação previamente validada pela Application Layer. `conversation_id`, `execution_id` e o identificador de deduplicação não pertencem a `Request`: conversa é responsabilidade da Application Layer; identificação da execução pertence à Application Layer / Observabilidade; e deduplicação pertence à Application Layer / Interaction Lifecycle. `Request` também não contém `Context`, histórico, estado persistido, campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id`, timestamps nem referência externa de continuidade.

O Adapter fornece `continuation_reference`; a Application Layer valida essa referência e a associa à conversa e ao participante. Somente o `interaction_id` da interação validada pode ser encaminhado a `Request`.

`Context` permanece restrito à execução, sem estado operacional, contador ou dados persistidos de continuidade.

O `participant_id` deve ser normalizado por integração confiável do canal. A aplicação valida conjuntamente referência, conversa e participante antes do claim. Referências são opacas, vinculadas à etapa correta e não confiáveis apenas por terem chegado pelo Adapter; referências inválidas ou antigas não iniciam execução.

A política de esclarecimentos não altera o contrato geral de Executor. `ToolEngineExecutionContext` é específico do Tool Engine e é fornecido pela Application Layer; `clarification_attempt` não integra `Request` ou o `Context` geral. O Lifecycle é fonte de verdade do estado. O contador representa respostas válidas consumidas: primeira execução em zero; incrementa após cada resposta válida consumida; nova interação começa em zero; falhas técnicas, retries e recuperação do mesmo claim não incrementam. Ao atingir o limite sem nova solicitação de informação, o Tool Engine retorna `NegativeResult`, que encerra a execução atual. Com base no estado e na política de esclarecimentos, o Lifecycle aplica a transição terminal da interação persistida; `NegativeResult`, por si só, não determina esse encerramento.

## 5. Garantias arquiteturais

O Lifecycle possui estados `InExecution`, `AwaitingClarification`, `Completed`, `Expired` e `RecoveryRequired`. Execuções iniciais terminais não criam registro; uma execução inicial que solicita esclarecimento persiste diretamente como `AwaitingClarification`. Apenas interações persistidas transitam para `Completed`. A especificação completa das transições e fluxos está no documento complementar.

Claims de retomada são atômicos (controle de versão/CAS ou equivalente): somente uma execução reivindica a interação e transições inválidas, consumo duplicado, incremento duplicado do contador ou estado desatualizado são rejeitados. Deduplicação persistente aplica-se somente às mensagens de retomada de interações persistidas e associa atomicamente o claim ao identificador de deduplicação da mensagem recebida na origem, no escopo de canal e conversa. Esse identificador é distinto de `Message.id` e não é encaminhado em `Request`. Não há garantia de deduplicação persistente ou recuperação global para primeiras execuções; idempotência de operações externas pertence ao componente que as executa.

TTL limita o tempo em `AwaitingClarification`; Execution Lease representa posse temporária de execução reivindicada. Lease vencido não prova falha. Operação externa insegura ou de resultado incerto não é repetida automaticamente; exige reconciliação conservadora. Recuperar o mesmo claim reutiliza identidade de claim e mensagem, não consome nova resposta nem incrementa contador, e usa novo `execution_id`.

Falha ao persistir `AwaitingClarification` impede enviar a pergunta. Falha ao persistir `Completed` impede apresentar o encerramento original como confirmado; resulta em `ControlledFailureResult`, sem observação recursiva pelo mesmo Observer e sem repetir automaticamente a operação externa. Falha de envio pelo canal não reverte estado persistido, não cria outra interação nem outra referência para a mesma etapa; repetição pode ser idempotente.

Em retomada cujo claim já foi realizado, uma falha comprovadamente anterior ao início do Executor exige liberar o claim atomicamente e retornar a interação a `AwaitingClarification`. Se a falha ocorrer após o início do Executor, ou não for possível determinar se ele começou, a interação permanece em `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. Uma falha ou interrupção, por si só, não prova que a operação externa não ocorreu.

Reconciliação é explícita e inicialmente manual, coordenada pela camada de aplicação. O componente/Executor da operação externa verifica seu resultado; Lifecycle registra a reconciliação e aplica a transição. Não são introduzidos workers automáticos, filas de reconciliação, processamento assíncrono obrigatório ou repetição automática de operações incertas. Falha incerta da primeira execução não cria registro RecoveryRequired retroativo; não há garantia de recuperação global. Persistência e entrega são operações independentes. Falhas de persistência devem ser observáveis por mecanismo independente do armazenamento operacional.

## 6. Contratos conceituais e pontos adiados

Os conceitos são Executor Decorator, Typed Observer, Interaction Lifecycle, Interaction Repository, `ToolEngineExecutionContext`, Continuation Reference, Execution Lease e Application Output Contract. Interfaces, assinaturas, estruturas, formato da referência, tecnologia de armazenamento e implementação concreta do contrato de saída serão definidos na implementação. Não se introduzem abstrações adicionais sem necessidade.

## 7. Abordagens explicitamente excluídas

As seguintes abordagens são excluídas pela decisão e seus limites: gerenciador genérico de sessão/conversa; estado de continuidade no Context ou Memory Provider; gestão geral da continuidade pelo Tool Engine; interpretação de variantes de Result pelo Orchestrator; persistência de todas as mensagens; repetição automática de operações externas incertas.

## 8. Observabilidade e segurança

Registros devem permitir rastreabilidade sem expor dados sensíveis. Quando disponíveis, incluem `interaction_id`, `execution_id`, operação, código estável de falha e resultado da transição. Falhas de persistência, conflitos de claim, expiração de lease e necessidade de reconciliação devem ser observáveis. Conteúdo de mensagens, credenciais, referências e outros dados sensíveis não devem ser registrados indiscriminadamente. Observabilidade não depende exclusivamente do armazenamento operacional.

## 9. Decisões relacionadas e documentação

Esta ADR complementa ADR-002 (Arquitetura Hexagonal), ADR-005 (Memory Provider), ADR-010 (Tools como capacidades), ADR-011 (Orquestração baseada em contratos), ADR-012 (Context como contexto de execução) e ADR-013 (ToolInvocationPort). A ADR-010 define a estrutura e as responsabilidades do Tool Engine como estratégia especializada; esta ADR define a integração específica com o ciclo de vida das interações e o fornecimento de `ToolEngineExecutionContext` pela Application Layer. O Interaction Lifecycle permanece independente do Tool Engine, que não assume a continuidade geral. Esta ADR não altera contrato geral de Executor, contrato de `Result` ou responsabilidade do ResponseBuilder.

O documento complementar detalha estados, transições, fluxos, continuidade, concorrência, expiração, falhas e recuperação. O alinhamento posterior de `docs/architecture/05-message-model.md`, `docs/architecture/03-request-flow.md` e documentação de Orchestrator, ResponseBuilder e Adapters deve preservar a distinção entre arquitetura-alvo e funcionalidades implementadas.

## 10. Fora do escopo

Esta decisão não determina implementação imediata; SessionManager/ConversationManager genéricos; persistência de todas as mensagens; estado em Context ou Memory Provider; continuidade no Tool Engine; alteração do contrato de Executor, ResponseBuilder ou Response; execução assíncrona obrigatória; filas, eventos, Outbox ou workers automáticos; reconciliação automática; recuperação global da primeira execução; formato ou tecnologia da referência; estrutura concreta do Application Output Contract; tecnologia de armazenamento. A reconciliação é explicitamente manual em sua forma inicial. Esses pontos podem ser avaliados em decisões futuras quando houver necessidade concreta.

## 11. Consequências

O Lifecycle delimita a continuidade e preserva a independência entre execução, memória, ferramentas e orquestração. Persistência seletiva reduz registros, mas não oferece deduplicação persistente para primeiras mensagens. Claims atômicos protegem retomadas; a recuperação conservadora evita repetição insegura. A aplicação assume responsabilidade adicional de persistência, concorrência, validação de identidade, recuperação e coordenação com entrega independente pelo canal.
