# Interaction Lifecycle

**Status:** Especificação arquitetural derivada das ADRs 014 e 020 aceitas
**ADRs:** [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md) e [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md)

Este documento detalha a operação do Interaction Lifecycle e da retomada de esclarecimentos. A ADR-014 permanece a fonte das regras operacionais do Lifecycle; a ADR-020 registra as decisões arquiteturais sobre estado de continuidade, pré-validação semântica, Composition Catalog, claim, compensação e contrato de saída. Este documento não aprova interfaces, tecnologias ou comportamentos expressamente adiados.

## 1. Visão geral e responsabilidades

O Interaction Lifecycle gerencia o estado operacional das interações que aguardam esclarecimentos entre execuções. Pertence à Application Layer e não é um gerenciador genérico de sessões ou conversas.

A retomada é coordenada pela Application Layer, que mantém o estado durável de continuidade, valida a referência externa, recupera o estado de continuidade, resolve a composição original no Composition Catalog e verifica sua compatibilidade, coordena a pré-validação semântica com a capacidade dessa composição, coordena o claim atômico, reconstrói o `Context` com os recursos da composição, persiste e confirma o marcador de início e entrega o Executor decorado e o contexto preparado ao Orchestrator. O Lifecycle mantém os registros operacionais, aplica transições e garante as condições transacionais de claim, versão, TTL, lease e deduplicação.

Um Executor Decorator envolve Executors selecionáveis pela aplicação, preservando `async execute(request: Request, context: Context) -> Result`. Antes de devolver o resultado ao Orchestrator, observa-o sincronamente por um Typed Observer. O Observer reconhece `NeedsInputResult` e resultados terminais e solicita transições ao Lifecycle; não armazena estado, constrói Response, coordena a retomada ou contém política de negócio.

O Lifecycle mantém os registros das interações que precisam de continuidade: cria e localiza interações pendentes, registra e atualiza estados, realiza claims atômicos para retomada, encerra e expira interações e protege contra concorrência e retomadas duplicadas.

O Lifecycle persiste estados e aplica transições. Não executa Tools, seleciona Executors, constrói Responses nem recupera memória conversacional. Não conhece estratégias concretas, Decision Engine, Composition Catalog, conteúdo da pergunta de esclarecimento, payload normalizado, regras semânticas de validação ou políticas de limite de tentativas. Orchestrator coordena por contratos e não interpreta variantes de `Result` para gerenciar continuidade. O `NeedsInputResult` é observado antes da construção da resposta: a persistência de `AwaitingClarification` ocorre antes do envio da pergunta, e uma falha nessa persistência impede o envio. ResponseBuilder continua recebendo `Result` e produzindo `Response`, sem interpretar suas variantes.

A Application Layer utiliza o contrato `ApplicationOutput` para transportar ao Adapter duas categorias distintas: uma `Response`, produzida exclusivamente pelo ResponseBuilder, que pode ser acompanhada de metadados de continuidade, incluindo a nova `continuation_reference` de uma próxima etapa; ou uma `ApplicationMessage`, produzida diretamente pela Application Layer, sem ser resultado de execução e sem passar pelo ResponseBuilder. O Adapter adapta as duas categorias ao canal, sem conhecer as variantes internas de `Result`.

Memory Provider mantém responsabilidade sobre memória conversacional; Tool Engine não controla a continuidade geral. Reconciliação de operação externa cabe ao componente/Executor responsável pela operação; Lifecycle registra o resultado e aplica a transição.

## 2. Conceitos, identificadores e dados

| Identificador | Uso |
|---|---|
| `Message.id` | Identificador interno de uma mensagem. |
| `conversation_id` | Conversa estável dentro do canal. |
| `interaction_id` | Interação lógica que pode atravessar execuções. |
| `execution_id` | Execução individual do Core; recuperação do mesmo claim cria novo ID. |
| `lease_id` | Autorização temporária de execução de uma retomada; distinto de `execution_id`. |
| `clarification_id` | Identificador da etapa de esclarecimento, gerado e administrado exclusivamente pelo Lifecycle. |
| `continuation_reference` | Referência externa, opaca e utilizável como credencial de continuidade de uma etapa. |
| `execution_reference` | Referência interna e opaca ao estado de continuidade, administrada pela Application Layer. |
| `source_message_id` | Identificador original da mensagem fornecido pelo canal, usado na chave de deduplicação. |

`continuation_reference` e `execution_reference` não se confundem entre si nem com `interaction_id`, `clarification_id`, `execution_id` ou `lease_id`. A primeira é uma credencial externa associada à etapa atual e consumida pelo claim. A segunda é um handle interno para o estado de continuidade, não é exposta ao canal e não é consumida pelo claim.

`Request` e `Context` são argumentos independentes do Executor. `Request` contém `message`, obrigatória, e pode conter `interaction_id` somente quando a Application Layer tiver validado previamente a interação. `conversation_id`, `execution_id`, o identificador de deduplicação, `continuation_reference` e `execution_reference` não pertencem a `Request`; tampouco há campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id` ou timestamps. O Adapter fornece a referência externa de continuidade; a Application Layer a valida e associa à conversa e ao participante, encaminhando apenas o `interaction_id` validado. O identificador de deduplicação pertence à Application Layer / Interaction Lifecycle e é distinto de `Message.id`. `Request` não contém `Context`, histórico conversacional ou estado operacional persistido do Lifecycle.

### Estado de continuidade

O estado de continuidade é durável, pertence à Application Layer e contém somente o necessário para recuperar a estratégia original, identificar a etapa pendente e reconstruir o contexto da execução retomada. Inclui a chave lógica estável da estratégia, os recursos de reconstrução de contexto e as versões de schema e de contrato da estratégia.

Esse estado não duplica `Request`, `Context`, histórico de mensagens ou resultados temporários de Tools. O Lifecycle mantém apenas o `execution_reference` como referência opaca para localizá-lo; não é proprietário do conteúdo do estado de continuidade.

### InteractionRecord e InteractionRepository

`InteractionRecord` é o modelo conceitual do estado operacional persistido, não um schema físico. Reúne somente dados necessários ao Lifecycle; não armazena `Request`, `Context`, histórico conversacional completo nem resultados temporários de Tools. Seus dados conceituais são:

- identidade e associação: `interaction_id`, `conversation_id`, `participant_id` e `status`;
- concorrência e tempos: `version`, `created_at`, `updated_at` e `expires_at`;
- esclarecimento: `clarification_id` e `clarification_attempt`;
- execução retomada: `lease_id`, `lease_expires_at` e `execution_start_committed_at`;
- continuidade e deduplicação: associação/hash da `continuation_reference`, `execution_reference` e `processed_message_ids`.

`execution_reference` é associado à interação quando ela entra em `AwaitingClarification`, não apenas quando a execução é retomada. Ele permanece associado durante a execução retomada e a compensação. `processed_message_ids` pode residir em uma estrutura de deduplicação separada do `InteractionRecord`. Essa estrutura associa os registros à chave obrigatória `channel_id + conversation_id + source_message_id`; `channel_id` não é campo obrigatório do `InteractionRecord`. O valor de `continuation_reference` é representado conceitualmente no estado, mas somente seu hash é armazenado. O identificador de origem usado na deduplicação é `source_message_id`, não `Message.id`.

Distinguem-se três versões:

| Versão | Responsabilidade |
|---|---|
| `version` do `InteractionRecord` | Controle de concorrência otimista das transições do Lifecycle. |
| Versão de schema do estado de continuidade | Compatibilidade estrutural do estado mantido pela Application Layer. |
| Versão do contrato da estratégia | Compatibilidade entre o estado recuperado e a composição registrada no Composition Catalog. |

A nomenclatura e o formato concreto dessas versões permanecem adiados. Uma migração do estado de continuidade só é permitida quando explicitamente suportada e capaz de preservar a semântica dos dados; ausência de composição ou incompatibilidade impede o consumo e a execução, sem seleção de estratégia alternativa.

`InteractionRepository` é um port da Application Layer. Garante persistência e atomicidade das operações solicitadas, mas não implementa regras de transição, políticas de negócio, retry ou recuperação. O Lifecycle/Application Layer decide quais transições solicitar e interpreta os resultados do Repository.

`Context` contém informações transitórias, explicitamente estruturadas e relevantes para a execução atual; permite compartilhá-las entre componentes quando necessário. É imutável: componentes retornam uma nova instância quando enriquecem as informações ou a mesma instância quando não há alteração. Não é memória, histórico conversacional, estado persistido ou recipiente genérico de dados. Sua estrutura concreta e seus campos ainda não estão aprovados. O payload normalizado pela pré-validação não é incorporado ao `Context` geral; ele é fornecido à estratégia em um contexto específico da estratégia.

`participant_id` é normalizado pela integração confiável do canal, nunca aceito como confiável apenas por ter sido informado pelo usuário. Antes do claim, a aplicação valida conjuntamente `continuation_reference`, `conversation_id` e `participant_id`.

## 3. Máquina de estados

| Estado | Significado |
|---|---|
| `InExecution` | Interação sendo processada. Na primeira execução é transitório e não persistido. |
| `AwaitingClarification` | Interação persistida aguardando resposta semanticamente válida. |
| `Completed` | Interação persistida encerrada. |
| `Expired` | Validade temporal da interação pendente excedida. |
| `RecoveryRequired` | Resultado da execução retomada é incerto e exige reconciliação. |

Transições permitidas:

| Origem | Evento/condição | Destino |
|---|---|---|
| `InExecution` inicial transitório | Resultado terminal | Sem registro persistido. |
| `InExecution` inicial transitório | `NeedsInputResult` persistível | `AwaitingClarification`. |
| `AwaitingClarification` | Claim válido e atômico | `InExecution`. |
| `InExecution` de retomada, com claim realizado | `execution_start_committed_at` comprovadamente ausente, Executor comprovadamente não invocado, lease e TTL válidos, identificadores e versão correspondentes; compensação atômica | `AwaitingClarification`. |
| `AwaitingClarification` | TTL expirado | `Expired`. |
| `InExecution` de retomada | Novo `NeedsInputResult` | `AwaitingClarification`. |
| `InExecution` de retomada | Resultado terminal | `Completed`. |
| `InExecution` reivindicado | Lease expirado e repetição comprovadamente segura | Permanece `InExecution`, com substituição atômica do lease. |
| `InExecution` reivindicado | Lease expirado e operação insegura/incerta | `RecoveryRequired`. |
| `RecoveryRequired` | Operação confirmada concluída | `Completed`. |
| `RecoveryRequired` | Confirmada não executada e segura para repetir | `InExecution`. |
| `RecoveryRequired` | Resultado desconhecido | Permanece `RecoveryRequired`. |

Transições incompatíveis com o estado ou baseadas em versão desatualizada são rejeitadas. As variantes de `Result` encerram a execução atual; nenhuma variante, isoladamente, determina o encerramento da interação. O Lifecycle decide a transição conforme o estado e as regras aplicáveis. `Completed` só se aplica a interações já persistidas: uma primeira execução terminal não cria registro retroativo.

O `execution_start_committed_at` registra o compromisso durável de iniciar a execução retomada e não comprova que o Executor efetivamente começou. A invariante é: nenhuma invocação do Executor pode ocorrer antes da persistência e confirmação desse marcador. A ausência comprovada do marcador indica que a invocação ainda não poderia ter ocorrido; a presença comprovada indica que ela pode ter ocorrido. O estado desconhecido não permite presumir nenhum dos dois. O marcador se aplica às execuções retomadas, não às primeiras execuções sem interação persistida.

O Repository aplica Optimistic Concurrency Control usando `version`: atualizações são condicionais ao estado e à versão esperados, ocorrem atomicamente e incrementam a versão em caso de sucesso. Claim valida estado, versão e validade temporal, associa a mensagem de origem à deduplicação, transita para `InExecution`, incrementa `clarification_attempt` para uma resposta válida e atualiza `version` em uma operação atômica. Claims concorrentes não podem iniciar duas execuções. Expiração e reconciliação também persistem suas transições atomicamente.

Os resultados conceituais do Repository são `Success`, `NotFound`, `VersionConflict`, `StateConflict`, `Duplicate` e `ConditionNotMet`. A Application Layer interpreta esses resultados; o Repository não determina políticas do Lifecycle. Transações de persistência são separadas da execução de operações externas.

## 4. Fluxos de execução

### 4.1 Primeira execução

1. A aplicação constrói `Request` com `message` e, quando houver interação previamente validada, `interaction_id`; constrói `Context` separadamente a partir das informações transitórias explicitamente fornecidas.
2. A execução fica em `InExecution` somente enquanto processa, sem registro persistente.
3. Se o resultado for terminal, não se cria registro operacional.
4. Se o resultado for `NeedsInputResult`, a Application Layer persiste o estado de continuidade, obtém o `execution_reference` e solicita ao Lifecycle a criação ou atualização do registro em `AwaitingClarification`.
5. O Lifecycle gera e mantém o `clarification_id`; a etapa é associada a uma nova `continuation_reference`, cuja associação/hash é mantida pelo Lifecycle. O `InteractionRecord` associa `execution_reference` e `clarification_id`. Somente o hash da `continuation_reference` é armazenado.
6. Somente após a persistência bem-sucedida a pergunta pode seguir pelo fluxo de resposta e ser enviada ao canal. O `NeedsInputResult` já foi observado pelo Typed Observer antes de chegar ao ResponseBuilder; este não interpreta a variante.
7. A resposta é entregue por `ApplicationOutput`; a entrega ao canal é independente da persistência da interação.

A ordem de criação da etapa é: estado de continuidade → `execution_reference` → registro do Lifecycle → `clarification_id` → associação dos dois identificadores. O estado de continuidade não precisa armazenar o `clarification_id`, e não há uma terceira gravação apenas para sincronizar identificadores.

Toda estratégia que possa retornar `NeedsInputResult` deve oferecer a capacidade de pré-validação semântica. A Application Layer verifica sua disponibilidade antes de permitir a continuidade; se estiver ausente ou incompatível, a etapa não pode ser retomada.

Não há garantia de deduplicação persistente nem de recuperação global para falhas ocorridas durante essa primeira execução. Se uma primeira execução for interrompida durante operação externa de resultado desconhecido, não se cria retroativamente registro `RecoveryRequired`; a responsabilidade por idempotência e recuperação permanece com o componente executor.

### 4.2 Retomada

1. O Adapter entrega à Application Layer a mensagem normalizada, a `continuation_reference` externa e os identificadores de origem.
2. A Application Layer valida a referência: existência, associação ao canal, conversa e participante, validade temporal, estado, etapa correspondente e ausência de claim incompatível ou já consumido.
3. A Application Layer recupera o estado de continuidade pelo `execution_reference` associado ao registro, resolve a composição original no Composition Catalog pela chave lógica estável e verifica a compatibilidade das versões e a disponibilidade da capacidade de pré-validação dessa composição. Se a composição estiver ausente ou incompatível, não há consumo, não há execução e nenhuma estratégia alternativa é selecionada.
4. A capacidade de pré-validação da estratégia avalia semanticamente a resposta para a etapa atual. Ela pode produzir um payload normalizado e orientações para nova tentativa, sem executar a estratégia, consumir a interação ou alterar o estado do Lifecycle.
5. O resultado da validação permanece vinculado ao snapshot e à mensagem de origem. Somente uma validação positiva para a mesma etapa, versão e mensagem autoriza o claim.
6. A Application Layer solicita ao Lifecycle o claim atômico com um snapshot imutável contendo `interaction_id`, `clarification_id`, versão do registro, `clarification_attempt`, `expires_at` e `execution_reference`.
7. O claim valida estado, versão, `clarification_id`, TTL, identidade e deduplicação da mensagem e condições de lease; consome a `continuation_reference` da etapa atual, registra o consumo da mensagem, incrementa `clarification_attempt` uma única vez, transita para `InExecution`, adquire o lease, registra os identificadores necessários e atualiza a versão. O `execution_reference` permanece associado.
8. A Application Layer reconstrói o `Context` com os recursos da composição resolvida. Os Decorators já foram aplicados pelo Composition Root; eles não são aplicados novamente a cada retomada.
9. A Application Layer fornece à estratégia o payload normalizado em um contexto específico da estratégia, sem incorporá-lo a `Request` ou ao `Context` geral.
10. Antes de entregar a execução ao Orchestrator, a Application Layer persiste e confirma `execution_start_committed_at`. A falha nessa persistência impede a invocação do Executor.
11. O Orchestrator recebe o Executor já resolvido e o contexto preparado. Ele não executa o Pipeline, não consulta o Decision Engine, não seleciona estratégia alternativa e não conhece o Composition Catalog. Invoca `async execute(request: Request, context: Context) -> Result`.
12. O Executor decorado observa o `Result` por meio do Typed Observer antes de devolvê-lo ao Orchestrator. O Orchestrator o encaminha ao ResponseBuilder, que produz `Response` exclusivamente a partir de `Result.content`.
13. A Application Layer transporta a `Response` por `ApplicationOutput` ao Adapter. Uma nova solicitação de esclarecimento cria uma nova etapa conforme a seção 4.1; um resultado terminal de interação persistida transita para `Completed`.

Falhas ocorridas após o claim e antes da persistência de `execution_start_committed_at`, incluindo falha na reconstrução do `Context` e na preparação da execução, seguem o tratamento da seção 11.

O caminho de retomada não executa novamente o Pipeline nem o Decision Engine. A estratégia original é recuperada, não reavaliada. O contrato geral do Executor permanece inalterado.

## 5. Continuidade, referências e pré-validação

### 5.1 `continuation_reference`

`continuation_reference` é uma credencial externa opaca, aleatória, não sequencial e gerada com segurança criptográfica. O armazenamento mantém somente seu hash; unicidade é garantida pelo armazenamento e, em caso de colisão, gera-se nova referência. A referência não é reutilizada entre etapas, não integra `Request` e não deve aparecer em logs indiscriminados. `interaction_id` é o identificador interno validado que pode ser encaminhado a `Request`.

O Adapter transporta a referência e informações de canal; a Application Layer valida sua associação e validade. Antes da retomada, validar:

- existência da referência;
- associação ao canal correto;
- associação à conversa correta e ao participante correto;
- validade temporal;
- estado atual e etapa correspondente;
- ausência de claim incompatível ou já consumido.

Cada etapa de esclarecimento tem referência própria: ao entrar em `AwaitingClarification`, gera-se a referência e ela é associada aos metadados de saída da resposta; quando a resposta válida é consumida, a referência anterior é consumida atomicamente pelo claim. Resposta semanticamente inválida não consome nem invalida a referência. Expiração e encerramento invalidam a referência. Referências antigas, consumidas, inválidas ou incompatíveis são rejeitadas e não iniciam execução nem são associadas a outra interação. Em compensação válida, a mesma referência da mesma etapa e sua associação/hash são restauradas atomicamente; não se emite uma nova referência para a etapa compensada. Algoritmo, tamanho e biblioteca de geração não estão definidos.

Referências inválidas, inexistentes, expiradas ou incompatíveis são rejeitadas. A resposta externa não revela se uma referência pertence a outra conversa ou participante, nem expõe informações internas da interação.

### 5.2 `execution_reference`

`execution_reference` é uma referência interna e opaca ao estado de continuidade. É criada e administrada pela Application Layer, associada à interação enquanto existir continuidade e mantida no `InteractionRecord` desde `AwaitingClarification`. Não é exposta ao canal, não é consumida pelo claim e permanece associada durante a execução retomada. O Lifecycle não é proprietário do conteúdo do estado de continuidade. A proteção adicional dessa referência permanece uma questão futura.

### 5.3 Pré-validação semântica

A pré-validação é uma capacidade obrigatória e condicional: toda estratégia que possa retornar `NeedsInputResult` deve oferecê-la. Ela é independente do contrato geral de `Executor` e:

- determina se a resposta recebida é semanticamente válida para a etapa atual;
- pode produzir dados normalizados e orientações para uma nova tentativa;
- não executa a estratégia;
- não produz efeitos colaterais;
- não consome a interação;
- não altera o estado do Lifecycle.

A estratégia continua responsável pelas regras semânticas. A Application Layer verifica a disponibilidade e a compatibilidade da capacidade antes de permitir a continuidade. Se ela estiver ausente ou incompatível, não deve ocorrer consumo da referência nem execução.

### 5.4 Vinculação entre validação e snapshot

O resultado da pré-validação permanece vinculado ao snapshot e à mensagem de origem, considerando:

- `interaction_id`;
- `clarification_id`;
- versão validada;
- mensagem de origem;
- validade da resposta;
- payload normalizado, quando aplicável.

Somente uma validação positiva, correspondente à mesma etapa, versão e mensagem, pode autorizar o claim. A Application Layer preserva essa associação. O Lifecycle continua verificando suas próprias condições transacionais, sem interpretar o conteúdo semântico da validação.

### 5.5 Payload normalizado

Quando a pré-validação produzir um payload normalizado, a Application Layer deve preservá-lo e fornecê-lo à estratégia após o claim. A estratégia deve utilizar o payload validado em vez de reinterpretar a mensagem original. O payload permanece em um contexto específico da estratégia, sem ser incorporado ao `Request` ou ao `Context` geral. A persistência durável ou a recuperação do payload após falhas permanece uma questão futura.

### 5.6 Respostas semanticamente inválidas

Uma resposta semanticamente inválida:

- não consome a `continuation_reference`;
- não executa o Executor;
- não incrementa `clarification_attempt`;
- não altera o estado `AwaitingClarification`;
- não cria deduplicação de claim;
- não passa pelo ResponseBuilder como se fosse resultado de execução.

A estratégia fornece a orientação semântica necessária. A Application Layer coordena o retorno dessa orientação por uma `ApplicationMessage`, sem criar um `Result` artificial e sem utilizar o ResponseBuilder como se houvesse execução.

## 6. ApplicationOutput

`ApplicationOutput` é o contrato de saída da Application Layer para o Adapter e transporta duas categorias distintas.

### 6.1 `Response`

- É produzida exclusivamente pelo ResponseBuilder a partir de `Result`.
- Pode ser acompanhada de metadados de continuidade quando necessário.
- Esses metadados incluem, por exemplo, a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento.
- O Adapter recebe a `Response` e os metadados correspondentes e os adapta ao canal.

### 6.2 `ApplicationMessage`

- É produzida diretamente pela Application Layer.
- Não é resultado de execução, não é produzida pelo ResponseBuilder e não cria um `Result` artificial.
- É utilizada para mensagens próprias da Application Layer, como a orientação para corrigir um esclarecimento semanticamente inválido.
- O Adapter a adapta ao canal sem interpretá-la como resultado de execução.

O Adapter adapta as duas categorias ao canal sem conhecer as variantes internas de `Result`. A regra de que somente o ResponseBuilder produz `Response` permanece inalterada. O formato concreto de `ApplicationMessage` e a estrutura física do contrato permanecem abertos.

## 7. Claim, concorrência e deduplicação

Claim de retomada usa Optimistic Concurrency Control baseado em `version` e atualizações condicionais e atômicas. Apenas uma execução adquire o claim em determinado momento. O snapshot imutável utilizado pelo claim contém, no mínimo, `interaction_id`, `clarification_id`, versão do registro, `clarification_attempt`, `expires_at` e `execution_reference`.

A operação valida atomicamente o estado `AwaitingClarification`, a versão esperada, o `clarification_id`, a validade do TTL, a identidade e a deduplicação da mensagem de origem e as condições necessárias para adquirir o lease. Quando confirmada, consome a `continuation_reference` da etapa atual, associa atomicamente a mensagem à deduplicação, transita para `InExecution`, incrementa o contador para a resposta válida consumida, adquire o lease, registra os identificadores necessários e incrementa a versão, mantendo o `execution_reference`. Isso impede retomadas simultâneas, consumo ou incremento duplicado e transições com estado desatualizado; conflitos são apresentados como resultados conceituais do Repository definidos na seção 3.

A confirmação do claim é obrigatória. Se a Application Layer não souber se o claim foi efetivado, o estado é desconhecido: não se presume sucesso nem falha, não se realiza compensação e não se inicia outro consumo da mesma interação. Aplica-se o tratamento conservador da seção 11.

A chave de deduplicação é `channel_id + conversation_id + source_message_id`. `source_message_id` é o identificador original fornecido pelo canal e é distinto de `Message.id`, identidade interna da mensagem no Assist Engine. A deduplicação persistente é restrita a retomadas de interações persistidas e é registrada atomicamente durante o claim. Registros são preservados enquanto a interação estiver em estado não terminal; sua retenção após estado terminal seguirá política posterior, ainda sem prazo definido.

Uma mensagem duplicada, inclusive enquanto o claim original estiver ativo, resulta em `Duplicate`: não cria claim nem execução, não incrementa contador e não produz novo efeito externo. A Application Layer interpreta o resultado e o Adapter pode enviar uma resposta técnica específica do canal; não há nova execução ou resposta de negócio para a duplicidade. O Adapter não persiste dados nem valida referências ou transições do Lifecycle.

### Recuperação do mesmo claim

Execution Lease é uma autorização temporária de execução para uma interação retomada. `lease_id` identifica a lease e é distinto de `execution_id`, que identifica a execução; cada Lease pertence a exatamente uma execução. A lease é adquirida durante o claim, tem duração configurável e registra `lease_expires_at`. Toda operação que altera o estado de uma interação retomada valida `interaction_id`, `lease_id`, `execution_id`, a versão esperada e a validade temporal da Lease, comparando o instante atual com `lease_expires_at`. Lease expirado não autoriza atualizações posteriores. Sua renovação é explícita e atômica; renovações não podem prolongar indefinidamente execuções abandonadas sem evidências de atividade.

Lease vencido inicia avaliação, não prova falha. Lifecycle coordena essa avaliação; o componente proprietário da operação verifica os efeitos externos. Se repetição for comprovadamente segura:

1. identificar claim original e mensagem de retomada;
2. substituir atomicamente o lease;
3. reutilizar o identificador da mensagem de retomada e a identidade do claim;
4. não classificar mensagem como novo consumo;
5. manter `clarification_attempt`;
6. atribuir novo `execution_id` à nova tentativa.

A aplicação preserva ou recupera dados validados necessários à reconstrução. Sem esses dados, não reconstrói automaticamente e exige reconciliação conservadora; mensagem duplicada não vira nova resposta. Idempotência externa continua a cargo do componente executor. Mensagens da primeira execução não recebem garantia de deduplicação persistente.

## 8. Marcador de início e compensação

O campo `execution_start_committed_at` registra o compromisso durável de iniciar a execução retomada; não comprova que o Executor efetivamente começou. A invariante é: nenhuma invocação do Executor pode ocorrer antes da persistência e confirmação desse marcador.

| Situação | Consequência |
|---|---|
| Marcador comprovadamente ausente | A invocação ainda não poderia ter ocorrido. A compensação pode ser considerada, respeitando as demais condições. |
| Marcador comprovadamente presente | A invocação pode ter ocorrido. Não se realiza compensação automática. |
| Estado do marcador desconhecido | Não se presume sucesso nem falha; não se compensa e não se repete o consumo da mesma interação. Aplica-se o tratamento conservador da seção 11. |
| Resultado incerto após o marcador comprovadamente presente | Aplica-se `RecoveryRequired`. |

A compensação só é permitida quando o marcador `execution_start_committed_at` está comprovadamente ausente, está comprovado que o Executor não foi invocado, o lease ainda está válido, o TTL ainda não expirou e os identificadores e a versão esperada correspondem ao claim compensado. A compensação ocorre atomicamente e:

- restaura `AwaitingClarification`;
- restaura a mesma `continuation_reference` da mesma etapa e sua associação/hash;
- mantém o `execution_reference`;
- reverte o incremento de `clarification_attempt`;
- remove a deduplicação vinculada à tentativa compensada;
- libera o lease;
- atualiza a versão.

Falhas ocorridas depois do claim e antes da persistência de `execution_start_committed_at` — incluindo falha na reconstrução do `Context` ou na preparação da execução antes de entregar o controle ao Orchestrator — seguem as mesmas condições. Quando o marcador estiver comprovadamente ausente e o Executor não puder ter sido invocado, a compensação pode ser considerada somente se as demais condições forem atendidas. Se o estado do marcador for desconhecido, não se presume sucesso nem falha, não se compensa e não se repete o consumo da mesma interação. A seção 11 detalha o tratamento; em nenhuma hipótese se cria uma política distinta.

Situações especiais:

- **Lease expirado com TTL vigente:** o lease expirado não autoriza compensação. Deve ser utilizado o processo de avaliação de expiração de lease já definido na ADR-014, sem restauração automática.
- **TTL expirado:** a interação é encerrada como `Expired`, invalidando a `continuation_reference`; a referência anterior não é restaurada.
- **Invocação possível:** se a invocação do Executor puder ter ocorrido, não se compensa automaticamente.

O marcador e a compensação aplicam-se às execuções retomadas, não às primeiras execuções sem interação persistida.

## 9. Política de esclarecimentos

`clarification_attempt` conta respostas válidas de esclarecimento consumidas, não execuções técnicas. Cada resposta válida consumida incrementa o contador em 1 durante o claim atômico; portanto, a primeira resposta válida resulta em 1, partindo do valor inicial 0. Lifecycle mantém o estado e o contador; Repository garante a atomicidade do incremento com o claim. Uma compensação válida reverte o incremento da tentativa compensada.

| Situação | Valor/efeito |
|---|---|
| Primeira execução | 0. |
| Cada resposta válida de esclarecimento consumida | Incrementa o contador em 1. |
| Nova interação independente | Reinicia em 0. |
| Retry técnico, falha de infraestrutura ou recuperação do mesmo claim | Não incrementa. |
| Resposta semanticamente inválida | Não incrementa. |
| Compensação válida | Reverte o incremento da tentativa compensada. |

Lifecycle é a fonte da verdade operacional. A Application Layer fornece ao adapter específico do Tool Engine um `ToolEngineExecutionContext` auxiliar com informações próprias da política de execução, incluindo `clarification_attempt`. Esse contexto auxiliar não altera o contrato geral `async execute(request: Request, context: Context) -> Result`, não adiciona o contador a `Request` nem a `Context` geral e não utiliza estado mutável compartilhado para transportar essas informações. O adapter da Application Layer implementa o Executor geral, obtém o contexto auxiliar específico da execução e chama o contrato especializado do Tool Engine. Orchestrator não conhece essa particularidade.

A estratégia responsável define se a resposta atende aos critérios de validade do esclarecimento, por meio da capacidade de pré-validação. A Application Layer coordena essa validação antes do consumo; respostas inválidas não são consumidas, não incrementam o contador e não invalidam a referência. Tentativas inválidas e proteção contra abuso ficam fora do Lifecycle. Cada etapa é identificada por um novo `clarification_id`; respostas associadas a etapas anteriores são rejeitadas. O limite de esclarecimentos válidos pertence à estratégia responsável. Criar uma nova etapa não incrementa novamente `clarification_attempt`.

Se, após uma resposta válida consumida, ainda faltarem informações e o limite da política tiver sido atingido, o Tool Engine não solicita outro esclarecimento e retorna `NegativeResult`, que encerra essa execução. Com base no estado e na política de esclarecimentos, o Lifecycle então aplica a transição terminal da interação persistida. `NegativeResult`, por si só, não determina o encerramento da interação.

## 10. TTL e Execution Lease

TTL limita o tempo em `AwaitingClarification`, independentemente do Execution Lease. É configurável, começa ao entrar nesse estado e renova ao criar nova etapa de esclarecimento; não renova ao terminar. A Application Layer fornece uma fonte de tempo controlada e injetável; timestamps persistidos usam UTC. A verificação ocorre sob demanda e a regra de expiração é `now >= expires_at`. A transição atômica para `Expired` invalida a `continuation_reference`. Expiração lógica não exige remoção física; retenção física segue política da infraestrutura ainda não definida.

Execution Lease aplica-se somente a interação persistida retomada e reivindicada; sua duração também é configurável. Sua expiração inicia avaliação de recuperação, não altera o TTL da interação nem comprova falha. Só se substitui/renova atomicamente e repete se for comprovadamente seguro, mantendo `InExecution`, claim e dados da mensagem original sem novo incremento. Operação externa insegura ou de resultado desconhecido leva a `RecoveryRequired`. Na dúvida sobre segurança, prevalece reconciliação; não se repetem automaticamente operações não idempotentes ou de resultado desconhecido.

A expiração do lease não autoriza compensação. Com lease expirado e TTL vigente, aplica-se a avaliação de expiração de lease da ADR-014. Com TTL expirado, a interação transita para `Expired` e a `continuation_reference` é invalidada, sem restauração.

## 11. Persistência e cenários de falha

Para as regras gerais de classificação, captura, propagação, conversão em `ControlledFailureResult`, fronteira externa e logging, consulte [Core Execution Contracts](09-core-execution-contracts.md). Esta seção registra somente os efeitos das falhas sobre o estado operacional do Interaction Lifecycle e da retomada.

A persistência inicial é seletiva: somente quando interação precisa aguardar esclarecimento. Não se persistem todas as mensagens ou execuções.

### Falha ao persistir o estado de continuidade ou `AwaitingClarification`

A falha ao persistir o estado de continuidade antes da criação do registro impede a criação da etapa e o envio da pergunta. A falha ao persistir `AwaitingClarification` também impede o envio da pergunta. O fluxo normal de resposta é interrompido e a falha conhecida é convertida pelo Decorator em `ControlledFailureResult`. A falha é registrada por observabilidade independente. Não solicitar informação que não possa ser preservada para continuidade. A política de limpeza de estados de continuidade órfãos permanece adiada.

### Falha ao persistir `Completed`

A resposta terminal original não é enviada como encerramento confirmado. Conforme [Resultados e exceções](09-core-execution-contracts.md#resultados-e-exceções) e a ADR-014, o fluxo é interrompido e produz `ControlledFailureResult` indicando que não foi possível confirmar a transição; o resultado do Decorator não passa novamente pelo mesmo Observer. A interação permanece sujeita à recuperação e transita para `RecoveryRequired` quando aplicável, sem presumir que foi persistida como `Completed`. A operação externa originária não é repetida automaticamente; a reconciliação segue a seção 13.

### Falha na retomada e marcador de início

A decisão depende de ser possível comprovar se o Executor começou, usando `execution_start_committed_at` como fronteira conservadora:

| Momento da falha | Ação sobre a interação reivindicada |
|---|---|
| Claim realizado, `execution_start_committed_at` comprovadamente ausente e Executor comprovadamente não invocado; lease e TTL válidos e identificadores/versão correspondentes | Compensar atomicamente e retornar a interação para `AwaitingClarification`. |
| `execution_start_committed_at` comprovadamente presente e resultado da execução incerto | Manter `InExecution` ou aplicar `RecoveryRequired` conforme a avaliação de recuperação; não compensar automaticamente. |
| `execution_start_committed_at` com estado desconhecido | Não presumir sucesso nem falha; não compensar e não repetir o consumo da mesma interação; aplicar recuperação ou reconciliação conservadora. |
| Não é possível determinar se o Executor começou | Tratar conservadoramente como potencialmente executada e manter `InExecution`, sujeita à avaliação posterior do Execution Lease e às regras de recuperação; não compensar automaticamente. |

A falha ao persistir `execution_start_committed_at` impede a invocação do Executor.

Falhas ocorridas depois do claim e antes da persistência de `execution_start_committed_at` — incluindo falha na reconstrução do `Context` e falha na preparação da execução antes de entregar o controle ao Orchestrator — não autorizam a invocação do Executor. Nesses casos, a interação já pode estar em `InExecution`, a `continuation_reference` da etapa atual já foi consumida e o marcador ainda não foi persistido.

A compensação pode ser considerada somente quando todas as condições abaixo forem atendidas:

1. O marcador `execution_start_committed_at` estiver comprovadamente ausente.
2. Existir comprovação de que o Executor não foi invocado.
3. O lease ainda for válido.
4. O TTL da interação não tiver expirado.
5. A versão e os identificadores utilizados na compensação ainda corresponderem ao estado atual.

Se o estado do marcador for desconhecido, não se presume sucesso nem falha, não se compensa e não se repete o consumo da mesma interação.

Quando essas condições forem atendidas, aplica-se a compensação atômica já definida na seção 8 e na ADR-020, restaurando a etapa anterior. Caso alguma condição não seja atendida, seguem-se as regras existentes de expiração, avaliação de lease ou recuperação. Não se realiza restauração automática em situação incerta. Essas situações não constituem nova política de compensação; são aplicação das decisões já aprovadas.

Não se presume que uma operação externa deixou de ocorrer apenas porque houve falha ou interrupção. Manter `InExecution` ou `RecoveryRequired` não autoriza repetir a operação; a decisão posterior segue as regras de lease, segurança demonstrável e reconciliação.

Transações de persistência são curtas e limitadas à consistência dos dados do Lifecycle. Nenhuma Tool ou Business Module é executado dentro de uma transação de persistência; não há transação distribuída entre o Lifecycle e operações externas. A Application Layer coordena essas etapas separadamente.

Se a persistência necessária antes da execução falhar, a operação externa não é iniciada. Se a falha ocorrer após o início da operação externa, não se presume sucesso nem falha e não há repetição automática; aplica-se a avaliação e reconciliação da seção 13. Se a persistência do resultado/transição falhar, a transição não é considerada confirmada, a interação retomada permanece no estado operacional não terminal aplicável e uma resposta terminal não é enviada como encerramento confirmado. Falhas de persistência são observáveis por mecanismo independente do armazenamento do Lifecycle.

## 12. Falhas de entrega pelo canal

Persistência e envio são operações independentes. Se a mensagem de esclarecimento não puder ser entregue:

- mantém-se `AwaitingClarification`;
- preserva-se o estado de continuidade;
- preservam-se as referências;
- não se cria uma nova interação;
- não se executa novamente a estratégia;
- permite-se uma nova tentativa de entrega idempotente.

Não há rollback nem nova execução. O envio pode ser repetido idempotentemente sem nova execução ou geração de referência. Não se cria interação nem referência nova para a mesma etapa por falha de entrega.

## 13. RecoveryRequired e reconciliação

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

## 14. Integração com componentes

| Componente | Relação |
|---|---|
| Application Layer | Mantém o estado de continuidade, valida referências, resolve a composição no Composition Catalog, coordena a pré-validação, o claim, a reconstrução de `Context`, o marcador de início e o `ApplicationOutput`. |
| Interaction Lifecycle | Mantém o estado operacional, `clarification_id`, transições, versão, TTL, lease, deduplicação, claim, compensação e expiração; não conhece conteúdo de estratégia. |
| Composition Catalog | Registra o Executor decorado, a capacidade de pré-validação e os recursos de reconstrução de contexto por chave lógica estável; verifica compatibilidade de versões. |
| Composition Root | Aplica os Decorators e compõe as implementações na inicialização da aplicação; não atua por retomada. |
| Orchestrator | Coordena por contratos; no modo de retomada, recebe o Executor resolvido e o `Context` preparado; não interpreta `Result` para administrar o Lifecycle, não executa Pipeline/Decision Engine e não conhece o Composition Catalog. |
| Decision Engine | Seleciona a estratégia apenas na execução inicial; não participa da retomada. |
| Executor Decorator | Envolve Executors e observa o resultado antes de retornar ao Orchestrator. |
| Typed Observer | Reconhece resultados relevantes e solicita transições síncronas; não coordena a retomada. |
| ResponseBuilder | Continua transformando `Result` em `Response`; não recebe estado de Lifecycle. |
| Adapter | Recebe `ApplicationOutput` com `Response`, acompanhada dos metadados de continuidade aplicáveis, ou `ApplicationMessage` e os adapta ao canal; não valida continuidade. |
| Tool Engine | Recebe contexto especializado de esclarecimentos; não controla continuidade geral. |
| Memory Provider | Continua responsável por memória conversacional, não estado operacional pendente. |

O ponto de composição dos Decorators, a estrutura concreta do estado de continuidade, a capacidade de pré-validação e o formato físico do contrato de saída permanecem conforme as decisões conceituais das ADRs; detalhes concretos são adiados para implementação.

## 15. Observabilidade e segurança

Operações do Lifecycle e da retomada devem ser observáveis, incluindo falhas de persistência, conflitos de claim, expiração de lease, incompatibilidade de composição, respostas semanticamente inválidas e necessidade de reconciliação. Quando disponíveis e aplicáveis, os registros dessas operações incluem `interaction_id` e `execution_id`, seguindo as regras gerais de logging e segurança do [contrato de execução](09-core-execution-contracts.md). A observabilidade permanece independente do armazenamento operacional.

A observabilidade não deve expor conteúdo de mensagens, credenciais, referências, payload normalizado, conteúdo da pergunta de esclarecimento ou outros dados sensíveis. A política detalhada de observabilidade e os mecanismos adicionais de proteção do `execution_reference` permanecem questões futuras.

## 16. Decisões adiadas

Permanecem pendentes as assinaturas das interfaces e os resultados físicos do Repository; schema físico e tecnologia de armazenamento do Lifecycle e do estado de continuidade; algoritmo, tamanho ou biblioteca específica para geração da `continuation_reference`; local e mecanismo concretos do estado de continuidade e da `execution_reference`; valores padrão e parâmetros operacionais de TTL e lease; retenção de dados após estados terminais e política de limpeza física; estratégia de workers, filas, eventos ou Outbox; recuperação automática/global; implementação do reenvio idempotente; e estrutura concreta do contrato `ApplicationOutput`, incluindo o formato de `ApplicationMessage`.

Também permanecem fora do escopo: token estrutural opaco para vincular validação e claim; persistência durável ou recuperação do payload normalizado após falhas; localização e persistência do conteúdo da pergunta de esclarecimento; estratégia de limpeza de estados de continuidade órfãos; ordem detalhada de exclusão e limpeza de registros; definição operacional de recuperação administrativa; mecanismo de controle de tentativas repetidas de validação; nomes e formatos concretos das versões; tratamento operacional completo de exceções do validador; política detalhada de observabilidade; e mecanismos adicionais de proteção do `execution_reference`.

A fonte de tempo, os timestamps UTC, a regra de expiração sob demanda, as propriedades de segurança do token e a semântica conservadora de `execution_start_committed_at` estão definidos conceitualmente neste documento e na ADR-020. Nenhuma alternativa física ou tecnológica é escolhida aqui.

## Referências

- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](../adr/ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-010 — Tools como capacidades](../adr/ADR-010-tools-as-capabilities.md)
- [ADR-002 — Arquitetura Hexagonal](../adr/ADR-002-hexagonal-architecture.md)
- [ADR-005 — Abstração de Provedores de Memória](../adr/ADR-005-memory-abstraction.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](../adr/ADR-012-context-as-execution-context.md)
- [ADR-013 — Porta de invocação técnica de Tools](../adr/ADR-013-tool-invocation-port.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
- [Tool Result Contract](10-tool-result-contract.md)
