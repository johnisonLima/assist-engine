# ADR-014 — Ciclo de Vida das Interações (Interaction Lifecycle)

**Status:** Aceita
**Data:** 2026-12-02

**Evolução:** As referências nesta ADR à assinatura síncrona de Executor foram substituídas pela assinatura assíncrona da [ADR-024](ADR-024-async-core-execution.md). As transições e operações de persistência do Lifecycle continuam síncronas conforme definido nesta ADR; a Application Layer aguarda a execução assíncrona do Executor.

## 1. Contexto

Determinadas estratégias de execução podem precisar solicitar informações adicionais ao usuário antes de concluir uma operação. A execução atual termina com `NeedsInputResult`, e o sistema precisa preservar estado operacional entre execuções, validar a continuidade, impedir consumo concorrente e tratar expiração e resultados incertos.

`Context` representa uma execução, `Memory Provider` gerencia memória conversacional, `Tool Engine` executa estratégias baseadas em ferramentas e `Orchestrator` coordena por contratos sem interpretar variantes de `Result`. Nenhum desses componentes deve assumir o gerenciamento geral da continuidade.

## 2. Decisão arquitetural

Será introduzido o **Interaction Lifecycle**, responsabilidade da Application Layer para gerenciar interações que aguardam continuidade. Ele será independente do Core de domínio, Pipeline, Memory Provider e Tool Engine.

A persistência será seletiva: começa quando uma execução produz `NeedsInputResult` e precisa aguardar resposta. Um `Executor Decorator` observa resultados sincronamente por meio de um `Typed Observer` e solicita as transições pertinentes.

O Lifecycle mantém estados operacionais, valida referências, reivindica retomadas atomicamente, controla TTL e Execution Lease, garante consumo único de mensagens de retomada e coordena a recuperação conservadora de interações persistidas incertas. A especificação operacional está em [Interaction Lifecycle](../architecture/08-interaction-lifecycle.md).

## 3. Responsabilidades e limites

O Executor Decorator preserva o contrato geral `async execute(request: Request, context: Context) -> Result`; observa o resultado antes de devolvê-lo ao Orchestrator e não implementa regras de negócio nem interpreta detalhes internos do Tool Engine. O Typed Observer reconhece `NeedsInputResult` e resultados terminais, solicita transições síncronas e não mantém armazenamento, constrói respostas ou implementa políticas de negócio.

O Lifecycle persiste estado e aplica transições. Não executa Tools, seleciona Executors, constrói Responses ou recupera memória conversacional. Não será criado `SessionManager` ou `ConversationManager` genérico.

O Orchestrator continua encaminhando `Result` ao ResponseBuilder sem interpretar suas variantes para gerenciar o Lifecycle. O ResponseBuilder recebe `Result` e produz `Response`; seu contrato não muda. A camada de aplicação associa metadados de continuidade por contrato de saída separado, transportando `Response` e metadados até o Adapter. O Adapter encaminha resposta e referência ao canal. A estrutura concreta desse contrato permanece indefinida.

## 4. Contratos, identidade e esclarecimentos

`Message.id`, `source_message_id`, `channel_id`, `conversation_id`, `interaction_id`, `execution_id` e `continuation_reference` são identificadores distintos, com responsabilidades próprias na Application Layer e no Lifecycle. A deduplicação de retomadas usa `channel_id + conversation_id + source_message_id`; não equivale à identidade interna da mensagem e não integra `Request`.

`Request` e `Context` permanecem argumentos independentes do contrato geral. `Request` contém `message` e pode conter somente um `interaction_id` previamente validado pela Application Layer. Identidade de conversa e execução, dados de deduplicação e referência externa não são acrescentados ao contrato geral de execução. `Context` permanece restrito à execução e não transporta estado operacional ou continuidade persistida.

O Adapter transporta a referência externa opaca de continuidade e os identificadores recebidos do canal. Uma integração confiável do canal normaliza `participant_id`; a Application Layer valida a referência e sua associação à conversa e ao participante antes do claim e de encaminhar o `interaction_id` validado. A referência é aleatória, não sequencial, gerada com segurança criptográfica, vinculada à etapa correta e não reutilizada entre etapas; somente seu hash é armazenado. Detalhes do mecanismo de geração permanecem adiados. Regras operacionais de identidade, validação, deduplicação e esclarecimento estão na [especificação do Interaction Lifecycle](../architecture/08-interaction-lifecycle.md).

A política de esclarecimentos não altera o contrato geral de `Executor`. `ToolEngineExecutionContext` é específico do Tool Engine e fornecido pela Application Layer; informações dessa política não passam a integrar `Request` ou `Context` geral. O Lifecycle é fonte de verdade do estado operacional, enquanto a estratégia responsável decide se uma resposta atende aos critérios de esclarecimento. A especificação detalha contador, limite e transições correspondentes.

## 5. Garantias arquiteturais

O Lifecycle possui os estados `InExecution`, `AwaitingClarification`, `Completed`, `Expired` e `RecoveryRequired`. A persistência é seletiva: uma execução inicial terminal não cria registro; quando é necessário aguardar esclarecimento, a interação é persistida como `AwaitingClarification` antes do envio da pergunta. Somente interações persistidas transitam para `Completed`.

O estado é representado conceitualmente por `InteractionRecord` e acessado pelo `InteractionRepository`, port da Application Layer. O registro contém somente os dados operacionais necessários e não armazena `Request`, `Context`, histórico completo ou resultados temporários de Tools. O Repository provê persistência e atomicidade; transições, políticas, retries e recuperação pertencem ao Lifecycle e à Application Layer, não ao Repository.

Claims de retomada e atualizações são condicionais e atômicos, baseados em controle de concorrência otimista. Um claim incompatível, duplicado ou desatualizado não inicia outra execução. A garantia de deduplicação persistente aplica-se às retomadas de interações persistidas; não há garantia equivalente para primeiras execuções nem recuperação global dessas falhas. Idempotência e verificação de efeitos externos permanecem responsabilidade do componente que executa a operação.

TTL e Execution Lease são controles temporais distintos: TTL limita a espera em `AwaitingClarification`; Lease autoriza temporariamente a execução de uma retomada reivindicada, com identidade distinta de `execution_id`. Expiração de Lease inicia avaliação, mas não prova que a execução falhou. Falha comprovadamente anterior ao início do Executor pode liberar o claim; após o início ou quando o início é incerto, a interação permanece em `InExecution`, sujeita à avaliação de recuperação, sem autorização para repetir automaticamente a operação. Operações externas inseguras ou de resultado desconhecido exigem recuperação conservadora.

Falha ao persistir `AwaitingClarification` impede o envio da pergunta. Falha ao persistir `Completed` impede apresentar o encerramento como confirmado e produz falha controlada, sem reobservação recursiva pelo mesmo Observer ou repetição automática da operação externa; a interação não é presumida como `Completed` e permanece sujeita à recuperação. Falha de entrega pelo canal não reverte estado já persistido nem cria outra interação ou referência para a mesma etapa.

Na primeira versão, reconciliação é explícita e sob demanda. O Lifecycle coordena a recuperação, a Application Layer coordena a comunicação e o componente proprietário verifica os efeitos externos; o Repository persiste atomicamente o resultado. Operação concluída leva a `Completed`; operação não realizada permite retornar a `InExecution` somente quando a repetição for comprovadamente segura e, caso contrário, permanece em `RecoveryRequired`; resultado desconhecido permanece em `RecoveryRequired`. Falha na reconciliação ou na persistência de seu resultado não confirma transição e mantém `RecoveryRequired`. Registros de reconciliação são conceitualmente persistentes e append-only. Falha incerta da primeira execução não cria `RecoveryRequired` retroativo. Não há transação distribuída, workers automáticos obrigatórios nem recuperação global de falhas da primeira execução. Os fluxos, condições e efeitos de falha estão definidos na especificação complementar.

## 6. Contratos conceituais e pontos adiados

Os conceitos arquiteturais incluem Executor Decorator, Typed Observer, Interaction Lifecycle, InteractionRecord, InteractionRepository, `ToolEngineExecutionContext`, Continuation Reference, Execution Lease, Execution Reference e Application Output Contract. Suas relações e garantias estão detalhadas na especificação complementar. Permanecem adiados os detalhes físicos e de implementação, incluindo interfaces e assinaturas, schema e tecnologia de armazenamento, parâmetros operacionais, política de retenção, mecanismo de geração da referência e forma concreta do contrato de saída. Não se introduzem abstrações adicionais sem necessidade.

## 7. Abordagens explicitamente excluídas

As seguintes abordagens são excluídas pela decisão e seus limites: gerenciador genérico de sessão/conversa; estado de continuidade no Context ou Memory Provider; gestão geral da continuidade pelo Tool Engine; interpretação de variantes de Result pelo Orchestrator; persistência de todas as mensagens; repetição automática de operações externas incertas.

## 8. Observabilidade e segurança

As operações do Lifecycle devem ser rastreáveis e falhas de persistência, conflitos de claim, expiração de Lease e necessidade de reconciliação devem ser observáveis por mecanismo independente do armazenamento operacional. A observabilidade não deve expor conteúdo de mensagens, credenciais, referências ou outros dados sensíveis. Os dados observáveis aplicáveis e seus limites estão especificados no documento complementar.

## 9. Decisões relacionadas e documentação

Esta ADR complementa ADR-002 (Arquitetura Hexagonal), ADR-005 (Memory Provider), ADR-010 (Tools como capacidades), ADR-011 (Orquestração baseada em contratos), ADR-012 (Context como contexto de execução) e ADR-013 (ToolInvocationPort). A ADR-010 define a estrutura e as responsabilidades do Tool Engine como estratégia especializada; esta ADR define a integração específica com o ciclo de vida das interações e o fornecimento de `ToolEngineExecutionContext` pela Application Layer. O Interaction Lifecycle permanece independente do Tool Engine, que não assume a continuidade geral. Esta ADR não altera contrato geral de Executor, contrato de `Result` ou responsabilidade do ResponseBuilder.

A [especificação do Interaction Lifecycle](../architecture/08-interaction-lifecycle.md) é a fonte de verdade para estados, transições, registro operacional, Repository, continuidade, concorrência, expiração, falhas e recuperação. `docs/architecture/05-message-model.md` distingue `Message.id` de `source_message_id`; a documentação do Adapter descreve o transporte dos identificadores de canal e continuidade e o tratamento técnico de duplicidades. Esses documentos preservam a distinção entre arquitetura-alvo e funcionalidades implementadas.

A [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](ADR-020-clarification-resumption-and-semantic-prevalidation.md) complementa esta ADR com as decisões sobre o estado durável de continuidade na Application Layer, a pré-validação semântica, o Composition Catalog, o fluxo explícito de retomada, o claim atômico e a vinculação da validação, o marcador `execution_start_committed_at`, as regras de compensação, o contrato `ApplicationOutput` e a compatibilidade de versões. Esta ADR permanece a fonte das regras operacionais do Interaction Lifecycle; a ADR-020 registra as decisões arquiteturais complementares sem as duplicar.

## 10. Fora do escopo

Esta decisão não determina implementação imediata; SessionManager/ConversationManager genéricos; persistência de todas as mensagens; estado em Context ou Memory Provider; continuidade no Tool Engine; alteração do contrato de Executor, ResponseBuilder ou Response; filas, eventos, Outbox ou workers automáticos; reconciliação automática; recuperação global da primeira execução; schema físico ou tecnologia de armazenamento; algoritmo, tamanho ou biblioteca específica para a referência; prazo de retenção; parâmetros operacionais de TTL e lease; estrutura concreta do Application Output Contract. A assinatura assíncrona do contrato geral de Executor foi decidida posteriormente pela ADR-024 e não altera os limites de responsabilidade desta ADR. A reconciliação é explicitamente sob demanda em sua forma inicial. Esses pontos podem ser avaliados em decisões futuras quando houver necessidade concreta.

## 11. Consequências

O Lifecycle delimita a continuidade e preserva a independência entre execução, memória, ferramentas e orquestração. Persistência seletiva reduz registros, mas não oferece deduplicação persistente para primeiras mensagens. Claims atômicos protegem retomadas; a recuperação conservadora evita repetição insegura. A aplicação assume responsabilidade adicional de persistência, concorrência, validação de identidade, recuperação e coordenação com entrega independente pelo canal.
