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

São distintos `Message.id` (identidade interna da mensagem), `source_message_id` (identificador original fornecido pelo canal), `channel_id`, `conversation_id`, `interaction_id`, `execution_id` e `continuation_reference`. A chave de deduplicação de retomadas é composta por `channel_id + conversation_id + source_message_id`; pertence à Application Layer / Interaction Lifecycle, não equivale a `Message.id` e não integra `Request`.

`Request` contém `message`, obrigatório, e pode conter `interaction_id`, opcional, somente quando houver uma interação previamente validada pela Application Layer. `conversation_id`, `execution_id` e o identificador de deduplicação não pertencem a `Request`: conversa é responsabilidade da Application Layer; identificação da execução pertence à Application Layer / Observabilidade; e deduplicação pertence à Application Layer / Interaction Lifecycle. `Request` também não contém `Context`, histórico, estado persistido, campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id`, timestamps nem referência externa de continuidade.

O Adapter transporta `continuation_reference` e fornece à Application Layer os identificadores de canal, conversa e participante. A Application Layer valida a referência e sua associação antes de encaminhar somente o `interaction_id` validado a `Request`. A referência é credencial externa opaca, aleatória, não sequencial e gerada com segurança criptográfica; somente seu hash é armazenado. A referência não é reutilizada entre etapas nem registrada indiscriminadamente. Detalhes físicos de geração permanecem adiados.

`Context` permanece restrito à execução, sem estado operacional, contador ou dados persistidos de continuidade.

O `participant_id` deve ser normalizado por integração confiável do canal. A aplicação valida conjuntamente referência, conversa e participante antes do claim. Referências são opacas, vinculadas à etapa correta e não confiáveis apenas por terem chegado pelo Adapter; referências inválidas ou antigas não iniciam execução.

A política de esclarecimentos não altera o contrato geral de Executor. `ToolEngineExecutionContext` é específico do Tool Engine e é fornecido pela Application Layer; `clarification_attempt` não integra `Request` ou o `Context` geral. O Lifecycle é fonte de verdade do estado. O contador representa respostas válidas consumidas: primeira execução em zero; incrementa após cada resposta válida consumida; nova interação começa em zero; falhas técnicas, retries e recuperação do mesmo claim não incrementam. Ao atingir o limite sem nova solicitação de informação, o Tool Engine retorna `NegativeResult`, que encerra a execução atual. Com base no estado e na política de esclarecimentos, o Lifecycle aplica a transição terminal da interação persistida; `NegativeResult`, por si só, não determina esse encerramento.

## 5. Garantias arquiteturais

O Lifecycle possui estados `InExecution`, `AwaitingClarification`, `Completed`, `Expired` e `RecoveryRequired`. Execuções iniciais terminais não criam registro; uma execução inicial que solicita esclarecimento persiste diretamente como `AwaitingClarification`. Apenas interações persistidas transitam para `Completed`. A especificação completa das transições e fluxos está no documento complementar.

O estado operacional é representado conceitualmente por `InteractionRecord`, com dados mínimos do Lifecycle, e acessado por `InteractionRepository`, port da Application Layer. O modelo não armazena `Request`, `Context`, histórico completo ou resultados temporários de Tools. O Repository garante persistência e atomicidade, sem aplicar transições, regras de negócio, retry ou recuperação; detalhes conceituais constam na especificação complementar.

Claims de retomada e atualizações usam Optimistic Concurrency Control baseado em `version`, estado/versão esperados e condições temporais. Atualizações são condicionais e atômicas; só uma execução reivindica o claim. O claim associa a mensagem de origem à deduplicação, transita para `InExecution`, incrementa `clarification_attempt` para resposta válida consumida e incrementa `version`. Transições inválidas, duplicadas ou desatualizadas são rejeitadas. Expiração e reconciliação também são persistidas atomicamente. A Application Layer interpreta os resultados conceituais do Repository. Não há garantia de deduplicação persistente ou recuperação global para primeiras execuções; idempotência de operações externas pertence ao componente que as executa.

TTL limita o tempo em `AwaitingClarification`; começa ao entrar nesse estado e renova ao criar nova etapa. O prazo é verificado sob demanda usando fonte de tempo controlada pela Application Layer, com timestamps UTC, e expiração lógica é independente de retenção física. Execution Lease é autorização temporária distinta do TTL e identifica-se por `lease_id`, distinto de `execution_id`. É adquirida no claim, tem duração configurável, pode ser renovada explicitamente e atomicamente após validar interação, lease, execução, versão e validade temporal. Lease expirado não autoriza atualizações posteriores nem prova falha. Operação externa insegura ou de resultado incerto não é repetida automaticamente; exige reconciliação conservadora. Recuperar o mesmo claim reutiliza identidade de claim e mensagem, não consome nova resposta nem incrementa contador, e usa novo `execution_id`.

Falha ao persistir `AwaitingClarification` impede enviar a pergunta. Falha ao persistir `Completed` impede apresentar o encerramento original como confirmado; resulta em `ControlledFailureResult`, sem observação recursiva pelo mesmo Observer e sem repetir automaticamente a operação externa. Falha de envio pelo canal não reverte estado persistido, não cria outra interação nem outra referência para a mesma etapa; repetição pode ser idempotente.

Em retomada cujo claim já foi realizado, uma falha comprovadamente anterior ao início do Executor exige liberar o claim atomicamente e retornar a interação a `AwaitingClarification`. Se a falha ocorrer após o início do Executor, ou não for possível determinar se ele começou, a interação permanece em `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação. Uma falha ou interrupção, por si só, não prova que a operação externa não ocorreu.

Reconciliação é explícita e sob demanda na primeira versão. Lifecycle coordena a recuperação, Application Layer coordena a comunicação, o componente proprietário verifica efeitos externos e Repository persiste atomicamente o resultado. `Operation Completed` leva a `Completed`; `Operation Not Performed` leva a `InExecution` somente se a repetição for comprovadamente segura, caso contrário permanece `RecoveryRequired`; `Operation Unknown` permanece `RecoveryRequired`. A avaliação de segurança pertence ao componente proprietário. Registros de reconciliação são conceitualmente persistentes e append-only. Falha durante reconciliação ou ao persistir seu resultado não confirma transição e mantém `RecoveryRequired`. Não são introduzidos workers automáticos ou repetição automática obrigatória. Falha incerta da primeira execução não cria registro RecoveryRequired retroativo; não há garantia de recuperação global. Persistência e execução externa são separadas, sem transação distribuída.

## 6. Contratos conceituais e pontos adiados

Os conceitos incluem Executor Decorator, Typed Observer, Interaction Lifecycle, InteractionRecord, InteractionRepository, `ToolEngineExecutionContext`, Continuation Reference, Execution Lease, Execution Reference e Application Output Contract. As propriedades conceituais do registro, concorrência, referência e reconciliação estão especificadas no documento complementar. Permanecem adiados: interfaces, assinaturas, schema físico, tecnologia de armazenamento, algoritmo/tamanho/biblioteca de geração do token, parâmetros operacionais, política de retenção e implementação concreta do contrato de saída. Não se introduzem abstrações adicionais sem necessidade.

## 7. Abordagens explicitamente excluídas

As seguintes abordagens são excluídas pela decisão e seus limites: gerenciador genérico de sessão/conversa; estado de continuidade no Context ou Memory Provider; gestão geral da continuidade pelo Tool Engine; interpretação de variantes de Result pelo Orchestrator; persistência de todas as mensagens; repetição automática de operações externas incertas.

## 8. Observabilidade e segurança

Registros devem permitir rastreabilidade sem expor dados sensíveis. Quando disponíveis, incluem `interaction_id`, `execution_id`, operação, código estável de falha e resultado da transição. Falhas de persistência, conflitos de claim, expiração de lease e necessidade de reconciliação devem ser observáveis. Conteúdo de mensagens, credenciais, referências e outros dados sensíveis não devem ser registrados indiscriminadamente. Observabilidade não depende exclusivamente do armazenamento operacional.

## 9. Decisões relacionadas e documentação

Esta ADR complementa ADR-002 (Arquitetura Hexagonal), ADR-005 (Memory Provider), ADR-010 (Tools como capacidades), ADR-011 (Orquestração baseada em contratos), ADR-012 (Context como contexto de execução) e ADR-013 (ToolInvocationPort). A ADR-010 define a estrutura e as responsabilidades do Tool Engine como estratégia especializada; esta ADR define a integração específica com o ciclo de vida das interações e o fornecimento de `ToolEngineExecutionContext` pela Application Layer. O Interaction Lifecycle permanece independente do Tool Engine, que não assume a continuidade geral. Esta ADR não altera contrato geral de Executor, contrato de `Result` ou responsabilidade do ResponseBuilder.

O documento complementar detalha estados, transições, registro operacional, Repository, continuidade, concorrência, expiração, falhas e recuperação. `docs/architecture/05-message-model.md` distingue `Message.id` de `source_message_id`; a documentação do Adapter descreve o transporte dos identificadores de canal e continuidade e o tratamento técnico de duplicidades. Esses documentos preservam a distinção entre arquitetura-alvo e funcionalidades implementadas.

## 10. Fora do escopo

Esta decisão não determina implementação imediata; SessionManager/ConversationManager genéricos; persistência de todas as mensagens; estado em Context ou Memory Provider; continuidade no Tool Engine; alteração do contrato de Executor, ResponseBuilder ou Response; execução assíncrona obrigatória; filas, eventos, Outbox ou workers automáticos; reconciliação automática; recuperação global da primeira execução; schema físico ou tecnologia de armazenamento; algoritmo, tamanho ou biblioteca específica para a referência; prazo de retenção; parâmetros operacionais de TTL e lease; estrutura concreta do Application Output Contract. A reconciliação é explicitamente sob demanda em sua forma inicial. Esses pontos podem ser avaliados em decisões futuras quando houver necessidade concreta.

## 11. Consequências

O Lifecycle delimita a continuidade e preserva a independência entre execução, memória, ferramentas e orquestração. Persistência seletiva reduz registros, mas não oferece deduplicação persistente para primeiras mensagens. Claims atômicos protegem retomadas; a recuperação conservadora evita repetição insegura. A aplicação assume responsabilidade adicional de persistência, concorrência, validação de identidade, recuperação e coordenação com entrega independente pelo canal.
