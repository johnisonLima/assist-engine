# ADR-014 — Ciclo de Vida das Interações (Interaction Lifecycle)

- **Status:** Aceita
- **Data:** 2026-12-02

## 1. Contexto

O Assist Engine precisa oferecer suporte a interações que não necessariamente terminam em uma única execução.

Determinadas estratégias de execução podem precisar solicitar informações adicionais ao usuário antes de concluir uma operação. Nesse cenário, a execução atual termina com um `NeedsInputResult`, e o sistema precisa aguardar uma nova mensagem para continuar o processamento.

Essa continuidade exige um mecanismo capaz de:

- Identificar uma interação que aguarda esclarecimento.
- Preservar seu estado operacional entre execuções.
- Validar se uma mensagem recebida pode continuar aquela interação.
- Impedir que duas execuções concorrentes consumam a mesma etapa.
- Controlar expiração e retomada de interações pendentes.
- Tratar falhas e situações em que não é possível determinar se uma operação foi concluída.

As abstrações já definidas não devem assumir essa responsabilidade:

- `Context` representa o contexto de uma execução, não memória ou estado persistente.
- `Memory Provider` é responsável pela memória conversacional, não pelo controle operacional de interações pendentes.
- `Tool Engine` executa estratégias baseadas em ferramentas, mas não deve controlar a continuidade geral das interações.
- `Orchestrator` coordena o fluxo de execução por contratos, sem interpretar as variantes de `Result`.

Portanto, é necessária uma responsabilidade específica para controlar o ciclo de vida das interações que precisam aguardar esclarecimentos.

## 2. Decisão arquitetural

Será introduzido o conceito de **Interaction Lifecycle**, uma responsabilidade da camada de aplicação dedicada ao gerenciamento do estado operacional das interações que precisam ser retomadas.

A responsabilidade será independente do Core de domínio, do Pipeline, do Memory Provider e do Tool Engine.

O gerenciamento será realizado por meio de persistência seletiva: uma interação somente será persistida quando uma execução produzir `NeedsInputResult` e precisar aguardar uma resposta.

O ciclo de vida será coordenado por um `Executor Decorator`, que observará os resultados de execução de maneira síncrona, por meio de um observador tipado.

O Interaction Lifecycle será responsável por:

- Gerenciar os estados das interações persistidas.
- Controlar a validade das referências de continuidade.
- Realizar claims atômicos para retomadas.
- Controlar TTL e Execution Lease.
- Garantir consumo único das mensagens de retomada.
- Coordenar a recuperação de interações persistidas em situações de incerteza.

## 3. Posicionamento e responsabilidades

O Interaction Lifecycle pertence à **Application Layer**.

Não será criado um `SessionManager` ou `ConversationManager` genérico. O objetivo é gerenciar especificamente o ciclo operacional das interações que aguardam continuidade.

### 3.1. Executor Decorator

Um `Executor Decorator` envolverá os Executors selecionáveis pela aplicação, preservando o contrato geral de execução:

```python
execute(request: Request, context: Context) -> Result
```

Sua responsabilidade será observar o resultado produzido pelo Executor antes de devolvê-lo ao Orchestrator.

O Decorator não deverá implementar regras de negócio nem interpretar diretamente os detalhes internos do Tool Engine.

### 3.2. Typed Observer

O Decorator utilizará um observador tipado para reconhecer os resultados relevantes ao ciclo de vida.

O observador deverá:

- Reconhecer `NeedsInputResult` e resultados terminais.
- Solicitar ao Interaction Lifecycle as transições correspondentes.
- Executar a observação de maneira síncrona.
- Não manter armazenamento próprio.
- Não construir respostas.
- Não implementar políticas específicas de negócio.

### 3.3. Interaction Lifecycle

O Interaction Lifecycle será responsável pela persistência e pelas transições de estado.

Não deverá executar Tools, selecionar Executors, construir Responses ou recuperar memória conversacional.

### 3.4. Orchestrator, ResponseBuilder e Adapter

O Orchestrator continuará coordenando a execução e encaminhando o `Result` ao ResponseBuilder.

O Orchestrator não deverá interpretar variantes de `Result` para gerenciar o ciclo de vida.

O ResponseBuilder continuará recebendo exclusivamente `Result` e produzindo `Response`.

A referência de continuidade será associada à resposta pela camada de aplicação, sem transferir essa responsabilidade ao ResponseBuilder ou alterar o contrato de `Response`.

Para isso, a camada de aplicação utilizará um **contrato de saída separado**, capaz de transportar:

- A `Response` construída pelo ResponseBuilder.
- Os metadados de continuidade necessários ao canal, quando existentes.

Esse contrato será entregue ao Adapter, que será responsável por encaminhar a resposta e sua referência de continuidade ao canal correspondente.

A estrutura concreta desse contrato será definida durante a implementação.

## 4. Contratos e identificadores

A arquitetura distinguirá os identificadores necessários para representar mensagens, conversas, interações e execuções.

| Identificador | Responsabilidade |
|---|---|
| `message_id` | Identificar uma mensagem individual. |
| `conversation_id` | Identificar uma conversa estável dentro de um canal. |
| `interaction_id` | Identificar uma interação lógica que pode atravessar várias execuções. |
| `execution_id` | Identificar uma execução individual do Core. |
| `continuation_reference` | Identificar uma etapa específica de continuidade. |

### 4.1. Request

O `Request` conterá a mensagem e os identificadores internos validados necessários ao processamento.

Conceitualmente:

- Message.
- conversation_id.
- interaction_id.
- execution_id.

O Request não deverá conter:

- Context.
- Histórico conversacional.
- Estado persistido da interação.
- continuation_reference recebido externamente.

A referência externa deverá ser validada antes de chegar ao fluxo de execução.

### 4.2. Context

O `Context` continuará representando exclusivamente o contexto de uma execução.

Não deverá armazenar estado operacional, contador de esclarecimentos ou informações persistidas de continuidade.

### 4.3. Identidade do participante

O `participant_id` deverá ser normalizado pela integração confiável do canal, nunca aceito diretamente como identidade confiável apenas por ter sido informado pelo usuário.

A aplicação deverá validar conjuntamente:

- continuation_reference.
- conversation_id.
- participant_id.

Somente após a validação será permitido realizar o claim da interação.

## 5. Política de esclarecimentos do Tool Engine

O gerenciamento de esclarecimentos possui uma particularidade: o Tool Engine pode precisar limitar quantas respostas adicionais serão consumidas antes de encerrar uma operação.

Essa política não deverá ser incorporada ao contrato geral de Executor.

Será introduzido conceitualmente um contexto auxiliar chamado `ToolEngineExecutionContext`.

Esse contexto será específico do Tool Engine e conterá o `clarification_attempt`, além de outras informações estritamente necessárias às suas políticas de execução.

### 5.1. Contador de esclarecimentos

O contador terá a seguinte semântica:

| Situação | clarification_attempt |
|---|---:|
| Primeira execução | 0 |
| Primeira resposta válida consumida | 1 |
| Segunda resposta válida consumida | 2 |
| Nova interação independente | 0 |
| Recuperação da mesma execução reivindicada | Não incrementa |

O contador representa a quantidade de respostas válidas de esclarecimento consumidas.

Tentativas técnicas, retries ou falhas de infraestrutura não deverão incrementá-lo.

Uma recuperação do mesmo claim também não será considerada um novo consumo.

### 5.2. Responsabilidade pelo contador

O Interaction Lifecycle será a fonte de verdade do estado operacional.

A aplicação fornecerá ao Tool Engine o `ToolEngineExecutionContext` necessário para aplicar sua política.

O Tool Engine não deverá manter um contador global ou estado compartilhado entre interações.

### 5.3. Adapter específico

Um adapter da camada de aplicação implementará o contrato geral de Executor para o Tool Engine.

Esse adapter será responsável por obter o contexto específico de execução e invocar o contrato especializado do Tool Engine.

Dessa maneira:

- O contrato geral de Executor permanece inalterado.
- O Orchestrator continua independente das particularidades do Tool Engine.
- Não é necessário utilizar estado mutável compartilhado.

### 5.4. Limite de esclarecimentos

Quando o limite de esclarecimentos for atingido e o Tool Engine não solicitar novas informações, deverá retornar `NegativeResult`.

Nesse contexto específico, `NegativeResult` significa que a estratégia não continuará solicitando esclarecimentos.

Esse resultado será terminal para a interação e provocará seu encerramento quando ela já estiver persistida.

## 6. Máquina de estados

O Interaction Lifecycle utilizará cinco estados:

| Estado | Descrição |
|---|---|
| `InExecution` | A interação está sendo processada. |
| `AwaitingClarification` | A interação aguarda uma resposta válida. |
| `Completed` | A interação foi encerrada. |
| `Expired` | A validade temporal da interação foi excedida. |
| `RecoveryRequired` | A interação precisa de reconciliação antes de continuar. |

### 6.1. Transições

| Estado de origem | Evento | Estado de destino |
|---|---|---|
| InExecution | NeedsInputResult | AwaitingClarification |
| InExecution | Resultado terminal de interação persistida | Completed |
| AwaitingClarification | Claim válido | InExecution |
| AwaitingClarification | TTL expirado | Expired |
| InExecution | Novo NeedsInputResult | AwaitingClarification |
| InExecution | Resultado terminal de interação persistida | Completed |
| InExecution | Lease expirado e execução comprovadamente segura para repetir | InExecution |
| InExecution | Lease expirado e execução insegura ou incerta | RecoveryRequired |
| RecoveryRequired | Operação externa confirmada como concluída | Completed |
| RecoveryRequired | Operação confirmada como não executada e segura para repetir | InExecution |

### 6.2. Primeira execução

A primeira execução de uma interação possui estado `InExecution` apenas durante seu processamento.

Esse estado não será persistido.

Se a primeira execução produzir um resultado terminal, nenhum registro persistente de interação será criado.

Se produzir `NeedsInputResult`, o Lifecycle deverá persistir a interação diretamente em `AwaitingClarification`.

### 6.3. Retomadas

Quando uma interação persistida em `AwaitingClarification` for retomada, o claim atômico alterará seu estado para `InExecution`.

Se a execução produzir outro `NeedsInputResult`, o estado retornará para `AwaitingClarification`.

Se produzir um resultado terminal, a interação será persistida como `Completed`.

### 6.4. Expiração

Quando o TTL de uma interação em `AwaitingClarification` vencer, ela deverá ser considerada expirada.

A transição para `Expired` poderá ser efetivada:

- Durante a validação de uma `continuation_reference` recebida.
- Por outro mecanismo da aplicação responsável por avaliar a expiração das interações.

Uma referência vinculada a uma interação expirada não poderá ser reivindicada.

A transição deverá ser protegida por controle de concorrência para impedir que uma interação expirada seja reivindicada simultaneamente.

### 6.5. Resultados terminais

São considerados terminais:

- `SuccessResult`.
- `NegativeResult`.
- `ControlledFailureResult`.

A transição para `Completed` aplica-se somente às interações que já possuem registro persistido.

Uma primeira execução terminal não deverá criar retroativamente um registro `Completed`.

## 7. Persistência e tratamento de falhas

A persistência será seletiva.

O Lifecycle não deverá criar registros para todas as mensagens ou execuções. A persistência inicial ocorrerá somente quando uma interação precisar aguardar esclarecimento.

### 7.1. Falha ao persistir AwaitingClarification

Se a persistência de `AwaitingClarification` falhar:

- A pergunta de esclarecimento não deverá ser enviada.
- O fluxo normal de resposta deverá ser interrompido.
- O Decorator deverá converter a falha conhecida em `ControlledFailureResult`.
- A falha deverá ser registrada por um mecanismo independente de observabilidade.

O sistema não deverá solicitar informações ao usuário sem conseguir preservar o estado necessário para continuar a interação.

### 7.2. Falha ao persistir Completed

Se a execução produzir um resultado terminal, mas a persistência de `Completed` falhar:

- A resposta terminal original não deverá ser enviada como se o encerramento estivesse confirmado.
- O Decorator deverá interromper o fluxo normal de resposta.
- Deverá retornar um `ControlledFailureResult` indicando a impossibilidade de confirmar o encerramento.
- A interação permanecerá sujeita ao processo de recuperação.

Esse `ControlledFailureResult` representa uma falha em confirmar a transição de estado. Ele não significa que a interação foi efetivamente persistida como `Completed`.

O resultado gerado pelo próprio Decorator não deverá passar novamente pelo mesmo Observer, evitando observação recursiva.

A operação externa que originou o resultado terminal não deverá ser repetida automaticamente.

### 7.3. Falhas de observabilidade

Falhas de persistência deverão ser registradas por um mecanismo independente do armazenamento do Interaction Lifecycle.

O registro não poderá depender exclusivamente do componente que apresentou a falha.

## 8. Concorrência, claim e deduplicação

O gerenciamento de retomadas deverá proteger o estado contra execuções concorrentes e mensagens duplicadas.

### 8.1. Claim atômico

A retomada deverá utilizar uma operação atômica de claim, com controle de versão ou mecanismo equivalente de compare-and-swap (CAS).

Somente uma execução poderá adquirir o claim de uma interação em determinado momento.

O mecanismo deverá impedir:

- Duas execuções simultâneas da mesma interação.
- Consumo duplicado da mesma mensagem de retomada.
- Incremento duplicado de `clarification_attempt`.
- Transições baseadas em estados desatualizados.

Transições inválidas deverão ser rejeitadas.

### 8.2. Deduplicação persistente

A garantia de deduplicação persistente será restrita às mensagens de retomada de interações já persistidas.

A deduplicação será vinculada atomicamente ao claim e utilizará `message_id` combinado com o escopo de canal e conversa.

Uma mensagem de retomada já consumida não poderá iniciar uma nova execução como se fosse um novo consumo.

Também não poderá incrementar novamente o contador de esclarecimentos ou produzir efeitos duplicados.

### 8.3. Recuperação do mesmo claim

A deduplicação não deverá impedir a recuperação de uma execução interrompida.

Quando o lease de um claim expirar, a aplicação deverá avaliar a situação antes de permitir qualquer retomada.

Se for comprovadamente seguro repetir a execução:

1. A aplicação deverá identificar o claim original e sua mensagem de retomada.
2. Deverá realizar a substituição atômica do lease.
3. A recuperação deverá utilizar o mesmo `message_id` e a mesma identidade de claim.
4. A mensagem não será considerada um novo consumo.
5. `clarification_attempt` permanecerá inalterado.
6. Um novo `execution_id` identificará a nova tentativa de execução.

Essa operação será uma recuperação do claim original, e não uma segunda aceitação da mensagem.

A aplicação deverá preservar ou conseguir recuperar os dados validados necessários para reconstruir a execução original.

Se esses dados não estiverem disponíveis, a execução não poderá ser reconstruída automaticamente. Nesse caso, deverá prevalecer a reconciliação conservadora, sem tratar a mensagem duplicada como uma nova resposta de esclarecimento.

### 8.4. Primeiras mensagens

O Interaction Lifecycle não oferecerá garantia de deduplicação persistente para mensagens da primeira execução.

Essa limitação decorre da decisão de manter a persistência seletiva, sem criar registros operacionais para todas as mensagens.

A idempotência de operações externas continuará sendo responsabilidade do componente que executa essas operações.

## 9. TTL e Execution Lease

O Lifecycle utilizará dois mecanismos temporais com finalidades distintas.

### 9.1. TTL

O TTL determinará por quanto tempo uma interação poderá permanecer aguardando esclarecimento.

Seu comportamento será:

- Iniciar quando a interação entrar em `AwaitingClarification`.
- Ser renovado quando uma retomada produzir outro `NeedsInputResult`.
- Não ser renovado quando a interação terminar.
- Ser configurável pela aplicação.

Quando o TTL expirar, a interação deverá passar para `Expired`.

A referência de continuidade correspondente deixará de ser válida.

A expiração lógica não exigirá remoção física imediata do registro. A retenção e a limpeza dos registros serão responsabilidades separadas.

### 9.2. Execution Lease

O Execution Lease será aplicável somente a interações persistidas que já foram retomadas e adquiriram um claim.

O lease representará o período de validade da posse da execução.

Sua duração será configurável.

### 9.3. Expiração do lease

A expiração do lease não será considerada prova de que a execução anterior falhou.

Ela deverá iniciar uma avaliação de recuperação.

Se for comprovadamente seguro repetir a operação, o sistema poderá substituir ou renovar atomicamente o lease, mantendo o estado `InExecution`.

A recuperação deverá reutilizar o claim e os dados da mensagem original, sem incrementar novamente `clarification_attempt`.

Se a operação for insegura ou seu resultado for incerto, a interação deverá passar para `RecoveryRequired`.

Quando não for possível demonstrar que a repetição é segura, deverá prevalecer a decisão conservadora de exigir reconciliação.

O sistema não deverá repetir automaticamente operações externas não idempotentes ou cujo resultado seja desconhecido.

## 10. Falha no envio da resposta pelo canal

A persistência do estado e o envio da resposta pelo canal são operações independentes.

Se uma interação for persistida como `AwaitingClarification`, mas o envio da pergunta falhar:

- O estado persistido deverá ser mantido.
- A interação não deverá ser revertida.
- A referência de continuidade deverá permanecer associada à etapa pendente.
- O envio poderá ser repetido de maneira idempotente.

Não deverá ser criada uma nova interação apenas porque a entrega da resposta falhou.

Não deverá ser gerada uma nova referência de continuidade para a mesma etapa apenas por causa de uma tentativa de entrega.

Essa decisão evita que uma falha de comunicação provoque perda do estado operacional ou duplicação de interações.

## 11. RecoveryRequired e reconciliação

O estado `RecoveryRequired` será utilizado exclusivamente para interações persistidas que já passaram por uma retomada.

Seu objetivo é impedir que uma operação de resultado desconhecido seja executada novamente sem uma avaliação de segurança.

### 11.1. Responsabilidade pela reconciliação

O componente ou Executor responsável pela operação externa deverá verificar o resultado da operação.

O Interaction Lifecycle será responsável por registrar a reconciliação e aplicar a transição correspondente.

### 11.2. Resultados possíveis

A reconciliação poderá produzir três resultados:

| Resultado da verificação | Ação |
|---|---|
| Operação confirmada como concluída | Transicionar para `Completed`. |
| Operação confirmada como não executada e segura para repetir | Transicionar para `InExecution`. |
| Resultado desconhecido | Permanecer em `RecoveryRequired`. |

### 11.3. Processo inicial

A reconciliação será explícita e inicialmente manual, coordenada pela camada de aplicação.

Não serão introduzidos nesta decisão:

- Workers automáticos de recuperação.
- Filas de reconciliação.
- Processamento assíncrono obrigatório.
- Mecanismos automáticos de repetição de operações incertas.

### 11.4. Limite da recuperação

O Interaction Lifecycle não oferecerá garantia de recuperação global para falhas ocorridas durante a primeira execução.

Se uma primeira execução for interrompida durante uma operação externa e seu resultado for desconhecido, não será criado retroativamente um registro `RecoveryRequired`.

A responsabilidade por idempotência e recuperação dessa operação continuará pertencendo ao componente que a executa.

## 12. Referências de continuidade

A `continuation_reference` será um identificador opaco utilizado pelo canal para indicar a etapa de interação que uma mensagem pretende continuar.

A referência não será considerada confiável apenas por ter sido recebida pelo Adapter.

### 12.1. Validação

Antes de permitir uma retomada, a aplicação deverá validar:

- Existência da referência.
- Associação com a conversa correta.
- Associação com o participante correto.
- Validade temporal.
- Estado atual da interação.
- Etapa de continuidade correspondente.
- Ausência de claim incompatível ou já consumido.

Referências inválidas deverão ser rejeitadas.

O sistema não deverá associar automaticamente mensagens inválidas a outra interação.

### 12.2. Referência por etapa

Cada etapa de esclarecimento terá uma referência própria.

O comportamento será:

1. Uma interação entra em `AwaitingClarification`.
2. Uma nova referência é gerada para aquela etapa.
3. A referência é associada aos metadados de saída da resposta enviada pelo canal.
4. Quando uma resposta válida é consumida, a referência anterior é invalidada.
5. Se outra etapa de esclarecimento for necessária, uma nova referência será gerada.

Respostas vinculadas a referências antigas deverão ser rejeitadas.

### 12.3. Formato

O formato concreto da referência será definido na implementação.

A arquitetura exige que ela seja opaca, validável e associada à etapa correta, mas não determina uma tecnologia ou estrutura específica.

## 13. Observabilidade

As operações do Interaction Lifecycle deverão permitir rastreabilidade sem expor dados sensíveis.

Os registros relevantes deverão incluir, quando disponíveis:

- `interaction_id`.
- `execution_id`.
- Operação executada.
- Código estável da falha.
- Resultado da transição.

Falhas de persistência, conflitos de claim, expiração de lease e necessidade de reconciliação deverão ser observáveis.

O registro de observabilidade deverá permanecer independente da persistência operacional.

Conteúdos de mensagens, credenciais, referências de continuidade e outros dados sensíveis não deverão ser incluídos indiscriminadamente nos logs.

## 14. Contratos conceituais

Esta decisão estabelece responsabilidades e comportamentos arquiteturais, não uma implementação definitiva de interfaces.

Os contratos conceituais indispensáveis são:

| Contrato ou conceito | Responsabilidade |
|---|---|
| Executor Decorator | Envolver Executors e observar resultados. |
| Typed Observer | Reconhecer resultados relevantes ao Lifecycle. |
| Interaction Lifecycle | Gerenciar estados e transições. |
| Interaction Repository | Abstrair a persistência do estado operacional. |
| ToolEngineExecutionContext | Transportar informações específicas de execução do Tool Engine. |
| Continuation Reference | Identificar uma etapa de continuidade. |
| Execution Lease | Controlar a posse temporária de uma execução retomada. |
| Application Output Contract | Transportar Response e metadados de continuidade até o Adapter. |

As interfaces, assinaturas, estruturas de dados e tecnologias concretas serão definidas durante a implementação.

Não deverão ser criadas abstrações adicionais sem uma necessidade identificada.

## 15. Relação com outras decisões arquiteturais

Esta ADR complementa as seguintes decisões:

- **ADR-002 — Hexagonal Architecture:** mantém a separação entre responsabilidades internas e infraestrutura externa, utilizando abstrações para persistência.
- **ADR-005 — Memory Provider:** delimita que a memória conversacional não é responsável pelo estado operacional das interações pendentes.
- **ADR-011 — Contract-based Orchestration:** preserva o Orchestrator como coordenador baseado em contratos, sem interpretação das variantes de `Result`.
- **ADR-012 — Context as Execution Context:** reforça que `Context` representa contexto de execução e não deve armazenar estado persistente de continuidade.
- **ADR-013 — ToolInvocationPort:** mantém a separação entre invocação técnica de Tools e gerenciamento do ciclo de vida das interações.

Esta ADR não altera o contrato geral de Executor, o contrato de `Result` ou a responsabilidade do ResponseBuilder.

## 16. Documentação relacionada

A adoção desta decisão exigirá alinhamento posterior dos documentos arquiteturais que tratam de mensagens, requisições e fluxo de execução.

Os documentos que deverão ser revisados são:

- `docs/architecture/05-message-model.md`
- `docs/architecture/03-request-flow.md`
- Documentação do Orchestrator.
- Documentação do ResponseBuilder.
- Documentação dos Adapters, quando aplicável.

Os ajustes deverão eliminar ambiguidades sobre:

- Identidade de conversa e interação.
- Diferença entre Request e Context.
- Estado operacional persistido.
- Continuidade entre execuções.
- Responsabilidade do Memory Provider.
- Observação de resultados pelo Executor Decorator.
- Transporte de metadados de continuidade até os canais.

A revisão desses documentos deverá preservar a distinção entre arquitetura-alvo e funcionalidades efetivamente implementadas.

## 17. Fora do escopo

Esta decisão não determina:

- Implementação imediata do Interaction Lifecycle.
- Implementação de SessionManager ou ConversationManager genéricos.
- Persistência obrigatória de todas as mensagens.
- Persistência do estado operacional dentro do Context.
- Gerenciamento de continuidade pelo Memory Provider.
- Gerenciamento de continuidade pelo Tool Engine.
- Alteração do contrato geral de Executor.
- Alteração do contrato do ResponseBuilder.
- Alteração do contrato de Response para transportar referências de continuidade.
- Execução assíncrona obrigatória.
- Filas, eventos ou padrão Outbox.
- Workers automáticos de recuperação.
- Reconciliação automática de operações externas.
- Garantia global de recuperação para primeiras execuções.
- Formato ou tecnologia específicos para continuation_reference.
- Estrutura concreta do Application Output Contract.
- Tecnologia específica de armazenamento.

Esses aspectos poderão ser avaliados em decisões futuras, caso exista necessidade concreta.

## 18. Consequências

### Positivas

- O ciclo de vida das interações possui responsabilidade própria e delimitada.
- A continuidade não depende de memória conversacional.
- O Context permanece imutável e restrito à execução.
- O Orchestrator permanece independente das particularidades do gerenciamento de interações.
- A persistência seletiva evita armazenar todas as mensagens e execuções.
- Claims atômicos protegem contra retomadas concorrentes.
- A deduplicação de retomadas evita consumo duplicado de mensagens.
- A recuperação de claims interrompidos não exige tratar a mesma mensagem como um novo consumo.
- TTL e Execution Lease possuem responsabilidades distintas.
- Operações externas incertas não são repetidas automaticamente.
- A arquitetura possui um caminho explícito para reconciliação.
- Os metadados de continuidade podem chegar ao Adapter sem alterar o contrato de Response.

### Custos e limitações

- A aplicação passa a coordenar uma responsabilidade adicional.
- Será necessário implementar persistência e controle de concorrência.
- O gerenciamento de referências de continuidade exige validação de identidade e escopo.
- A recuperação de interações retomadas exige mecanismos de reconciliação.
- A recuperação de claims exige preservar ou recuperar os dados necessários à execução original.
- A persistência seletiva não oferece deduplicação persistente para primeiras mensagens.
- A arquitetura não garante recuperação global de operações interrompidas durante a primeira execução.
- O envio de respostas e a persistência do estado permanecem operações independentes.

### Resultado

O Interaction Lifecycle estabelece um mecanismo explícito para controlar interações que precisam aguardar esclarecimentos, preservando a separação entre execução, memória conversacional, ferramentas e orquestração.

A solução adota persistência seletiva, observação síncrona de resultados, transições atômicas e recuperação conservadora, sem introduzir complexidade adicional que não seja necessária à continuidade das interações.