# ADR-020 — Retomada de esclarecimentos e pré-validação semântica

**Status:** Aceita
**Data:** 2026-12-06

**Evolução:** As referências nesta ADR à assinatura síncrona do contrato geral de Executor foram substituídas pela assinatura assíncrona da [ADR-024](ADR-024-async-core-execution.md). As responsabilidades de retomada, pré-validação, Application Layer e Lifecycle permanecem vigentes; o Orchestrator aguarda a execução do Executor.

## Contexto

A ADR-014 estabeleceu o Interaction Lifecycle como responsabilidade da Application Layer para preservar a continuidade de interações que aguardam esclarecimentos, incluindo claim atômico, TTL, Execution Lease, deduplicação e recuperação conservadora. A decisão, porém, não determinou como a execução retomada recupera a estratégia original, como a resposta recebida é validada semanticamente antes do consumo, onde reside o estado necessário à reconstrução da execução e como uma mensagem que não resulta de execução pode ser entregue sem violar a exclusividade do ResponseBuilder na produção de `Response`.

Sem essas definições, a retomada poderia reexecutar Pipeline e Decision Engine, selecionar uma estratégia diferente da original, consumir uma referência antes de saber se a resposta é semanticamente válida, tratar uma falha anterior à invocação do Executor como execução incerta ou transferir ao Lifecycle responsabilidades sobre conteúdo de estratégia e regras semânticas.

É necessário estabelecer essas decisões preservando o contrato geral `async execute(request: Request, context: Context) -> Result`, a separação entre Core e Application Layer, a independência de estratégias, a autoridade do Lifecycle sobre o estado operacional e a regra de que somente o ResponseBuilder produz `Response`.

## Alternativas consideradas

**1. Reexecutar Pipeline e Decision Engine na retomada**

Essa alternativa foi rejeitada porque a retomada deve continuar a execução original, não iniciar uma nova seleção. Reexecutar a decisão poderia escolher outra estratégia, repetir enriquecimentos e acoplar a retomada ao fluxo de execução inicial.

**2. Manter o estado de continuidade no `Context`, no Lifecycle ou no Memory Provider**

Essa alternativa foi rejeitada porque `Context` representa uma única execução e não é estado persistido; o Lifecycle não deve conhecer conteúdo de estratégia; e o Memory Provider permanece responsável pela memória conversacional, não pela continuidade operacional.

**3. Consumir a referência e incrementar a tentativa antes da validação semântica**

Essa alternativa foi rejeitada porque uma resposta semanticamente inválida não deve consumir a interação, iniciar execução, incrementar `clarification_attempt` ou criar deduplicação de claim.

**4. Aplicar Decorators ou resolver a estratégia por nome de classe a cada retomada**

Essa alternativa foi rejeitada porque a composição deve ser estável. O Composition Root aplica os Decorators na composição da aplicação, e o catálogo deve usar uma chave lógica estável, não nomes de classes Python como identificadores persistentes.

**5. Introduzir um `Result` artificial ou reutilizar o ResponseBuilder para mensagens da Application Layer**

Essa alternativa foi rejeitada porque `Result` representa o resultado de uma execução e somente o ResponseBuilder produz `Response`. Mensagens produzidas pela Application Layer, como a orientação para corrigir um esclarecimento inválido, precisam de um contrato de saída próprio.

## Decisão

### 1. Pré-validação semântica obrigatória e condicional

Toda estratégia que possa retornar `NeedsInputResult` deve oferecer uma capacidade de pré-validação semântica. Essa capacidade:

- é independente do contrato geral de `Executor`;
- determina se a resposta recebida é semanticamente válida para a etapa atual;
- pode produzir dados normalizados e orientações para uma nova tentativa;
- não executa a estratégia;
- não produz efeitos colaterais;
- não consome a interação;
- não altera o estado do Lifecycle.

A Application Layer verifica a disponibilidade e a compatibilidade dessa capacidade antes de permitir a continuidade. Se ela estiver ausente ou incompatível, não deve ocorrer consumo da referência nem execução. As regras semânticas permanecem sob responsabilidade da estratégia.

### 2. Estado durável de continuidade

A Application Layer mantém um estado durável de continuidade com somente os dados necessários para:

- recuperar a estratégia original;
- identificar a etapa pendente;
- reconstruir o contexto necessário à execução retomada.

Esse estado não duplica `Request`, `Context`, histórico de mensagens ou estruturas que já possuam responsabilidades próprias. O Lifecycle mantém apenas uma referência opaca para localizá-lo.

### 3. Referências distintas

A retomada utiliza duas referências com responsabilidades diferentes:

| Referência | Natureza e responsabilidade |
|---|---|
| `continuation_reference` | Referência externa, opaca e utilizável como credencial de continuidade. É associada à etapa atual, validada pela Application Layer, tem sua associação/hash mantida pelo Lifecycle, é consumida pelo claim e, em compensação válida, é restaurada atomicamente para a mesma etapa. |
| `execution_reference` | Referência interna e opaca para o estado de continuidade. É criada e administrada pela Application Layer, associada à interação enquanto existir continuidade, não é exposta ao canal, não é consumida pelo claim e permanece associada durante a execução retomada e a compensação. |

Nenhuma delas se confunde com `interaction_id`, `clarification_id`, `execution_id` ou `lease_id`.

O `InteractionRecord` mantém o `execution_reference`, o `clarification_id` e a associação/hash da `continuation_reference` correspondente à etapa atual. A Application Layer valida a credencial recebida; o Lifecycle administra essa associação, valida a referência no claim, incluindo sua correspondência com a etapa, consome-a e a restaura em uma compensação válida. O valor original da `continuation_reference` não precisa ser armazenado em texto aberto; apenas sua associação/hash é mantida. O estado durável de continuidade permanece sob responsabilidade da Application Layer.

### 4. Ordem de criação da etapa de esclarecimento

A criação do estado de continuidade ocorre antes da gravação do registro no Lifecycle:

1. A Application Layer cria e persiste o estado de continuidade.
2. Obtém o `execution_reference`.
3. Solicita ao Lifecycle a criação ou atualização do registro.
4. O Lifecycle gera e mantém o `clarification_id`.
5. O `InteractionRecord` associa `execution_reference`, `clarification_id` e a associação/hash da `continuation_reference` correspondente à etapa atual.

O estado de continuidade não precisa armazenar o `clarification_id`. A responsabilidade de gerar e administrar esse identificador permanece exclusivamente com o Lifecycle. O `InteractionRecord`, administrado pelo Lifecycle, mantém a associação/hash da `continuation_reference` da etapa atual; a referência é validada no claim, incluindo sua correspondência com a etapa, e é consumida e restaurada em compensação válida. O valor original da referência não precisa ser armazenado em texto aberto. O estado durável de continuidade permanece sob responsabilidade da Application Layer. Não se introduz uma terceira gravação apenas para sincronizar os identificadores.

### 5. Fluxo explícito de retomada

A execução inicial e a retomada possuem caminhos distintos.

```text
Execução inicial:
Adapter
  → Application Layer
  → Pipeline
  → Orchestrator
  → Decision Engine
  → Executor selecionado
  → Result
  → Typed Observer
  → Orchestrator
  → ResponseBuilder
  → ApplicationOutput
  → Adapter
```

```text
Execução retomada:
Adapter
  → Application Layer
      → validação da continuation_reference
      → recuperação do estado de continuidade
      → resolução da composição original no Composition Catalog
      → verificação de compatibilidade da composição
      → pré-validação semântica com a capacidade da composição
      → solicitação de claim atômico
      → reconstrução do Context com os recursos da composição
      → persistência e confirmação de execution_start_committed_at
      → entrega do Executor decorado e do Context preparado
  → Orchestrator
  → Executor
  → Result
  → Typed Observer
  → Orchestrator
  → ResponseBuilder
  → ApplicationOutput
  → Adapter
```

Nos dois fluxos, o `ApplicationOutput` antecede o Adapter. Ele transporta a `Response`, produzida exclusivamente pelo ResponseBuilder a partir de `Result`, ou a `ApplicationMessage`, produzida diretamente pela Application Layer, conforme a seção 12. O Adapter adapta as duas categorias.

Na retomada, a ordem é obrigatória: a composição é resolvida e verificada antes da pré-validação; a pré-validação depende da capacidade disponibilizada pela composição; uma composição ausente ou incompatível não consome a interação; a reconstrução do `Context` ocorre somente depois do claim; e o marcador é persistido e confirmado antes de qualquer invocação do Executor.

- o Pipeline não é executado novamente;
- o Decision Engine não é executado novamente;
- nenhuma estratégia alternativa é selecionada;
- a composição original é resolvida pelo Composition Catalog e verificada antes da pré-validação;
- a pré-validação semântica usa a capacidade disponibilizada pela composição;
- o claim atômico é solicitado após a validação;
- o `Context` é reconstruído com os recursos da composição somente depois do claim;
- o marcador é persistido e confirmado antes de qualquer invocação do Executor;
- o Orchestrator recebe o Executor decorado e o contexto preparado;
- o Orchestrator não conhece nem depende do Composition Catalog.

O contrato geral do Executor permanece com os mesmos argumentos independentes e retorno `Result`, usando a operação assíncrona `async execute(request: Request, context: Context) -> Result` conforme a ADR-024. Não se introduzem dependências específicas de retomada no contrato geral do Core.

### 6. Composition Catalog e Decorators

O Composition Catalog registra o Executor já decorado, acompanhado dos recursos necessários à retomada, incluindo:

- a capacidade de pré-validação semântica;
- os recursos para reconstrução do contexto, quando necessários;
- o identificador lógico estável da estratégia.

O Composition Root aplica os Decorators durante a composição da aplicação. Decorators não são aplicados dinamicamente a cada retomada. A Application Layer resolve o Executor decorado pelo Composition Catalog. O Typed Observer continua observando os resultados antes do ResponseBuilder. A coordenação da persistência do estado de continuidade e das operações do Lifecycle permanece na Application Layer; o Typed Observer não assume armazenamento, políticas de negócio ou coordenação do fluxo de retomada.

### 7. Claim atômico e snapshot

A retomada utiliza um snapshot imutável que contém, no mínimo:

- `interaction_id`;
- `clarification_id`;
- versão do registro;
- `clarification_attempt`;
- `expires_at`;
- `execution_reference`.

O claim valida atomicamente o estado `AwaitingClarification`, a versão esperada, o `clarification_id`, a validade do TTL, a identidade e a deduplicação da mensagem de origem e as condições necessárias para adquirir o lease.

Quando confirmado, o claim:

- consome a `continuation_reference` da etapa atual;
- registra o consumo da mensagem;
- incrementa `clarification_attempt` uma única vez;
- transita a interação para `InExecution`;
- adquire o lease;
- registra os identificadores necessários;
- atualiza a versão.

O `execution_reference` permanece associado. O Lifecycle não interpreta o conteúdo semântico da validação.

A confirmação do claim é obrigatória. Se a Application Layer não souber se o claim foi efetivado, o estado é desconhecido: não se presume sucesso nem falha, não se realiza compensação e não se inicia outro consumo da mesma interação. Aplica-se o tratamento conservador da seção 9.1.

### 8. Vinculação da validação e payload normalizado

O resultado da pré-validação permanece vinculado ao snapshot e à mensagem de origem, considerando `interaction_id`, `clarification_id`, versão validada, mensagem de origem, validade da resposta e payload normalizado quando aplicável. Somente uma validação positiva, correspondente à mesma etapa, versão e mensagem, pode autorizar o claim. A Application Layer preserva essa associação; o Lifecycle continua verificando somente suas condições transacionais.

Quando a pré-validação produzir payload normalizado, a Application Layer o preserva e o fornece à estratégia após o claim. A estratégia utiliza o payload validado em vez de reinterpretar a mensagem original. O payload permanece em um contexto específico da estratégia, sem ser incorporado ao `Request` ou ao `Context` geral.

### 9. Marcador `execution_start_committed_at`

O campo `execution_start_committed_at` registra o compromisso durável de iniciar a execução; não comprova que o Executor efetivamente começou.

Invariante: nenhuma invocação do Executor pode ocorrer antes da persistência e confirmação desse marcador.

- Marcador comprovadamente ausente: a invocação ainda não poderia ter ocorrido. A compensação pode ser considerada, respeitando lease e TTL e as demais condições da seção 10.
- Marcador comprovadamente presente: a invocação pode ter ocorrido. Não se realiza compensação automática.
- Estado do marcador desconhecido: não se presume sucesso nem falha; não se realiza compensação nem se repete o consumo. A interação é encaminhada para recuperação ou reconciliação conservadora.
- Resultado da execução incerto após marcador comprovadamente presente: aplica-se `RecoveryRequired`.

O marcador se aplica às execuções retomadas, não às primeiras execuções sem interação persistida.

#### 9.1 Incerteza de operações críticas de persistência

Operações críticas da retomada não podem ser consideradas bem-sucedidas ou malsucedidas sem confirmação. Isso se aplica, no mínimo, ao claim atômico e à persistência de `execution_start_committed_at`.

| Condição | Comportamento |
|---|---|
| Sucesso ou ausência confirmados | Aplicar o tratamento correspondente à condição efetivamente confirmada. |
| Estado desconhecido | Não presumir sucesso ou falha; não realizar compensação nem repetir o consumo. Encaminhar para recuperação ou reconciliação conservadora. |

Para o marcador, distinguem-se três condições: comprovadamente ausente, comprovadamente presente e estado desconhecido. A compensação continua permitida somente quando todas as condições da seção 10 forem satisfeitas.

A mesma regra se aplica ao claim atômico. Se a Application Layer não souber se o claim foi efetivado, não deve presumir que falhou nem iniciar outro consumo da mesma interação; o caso segue para recuperação ou reconciliação conservadora, preservando as regras existentes de `RecoveryRequired`, lease, TTL e deduplicação.

Falhas ocorridas depois do claim e antes da persistência do marcador — incluindo falha na reconstrução do `Context` e falha na preparação da execução antes de entregar o controle ao Orchestrator — não autorizam a invocação do Executor. A interação já pode estar em `InExecution`, a `continuation_reference` da etapa atual já foi consumida e o marcador ainda não foi persistido. A compensação pode ser considerada somente quando o marcador estiver comprovadamente ausente, o Executor comprovadamente não tiver sido invocado, o lease e o TTL ainda forem válidos e a versão e os identificadores corresponderem ao estado atual. Caso alguma condição não seja atendida, aplicam-se as regras existentes de expiração, avaliação de lease ou recuperação, sem restauração automática em situação incerta. Essas situações não constituem uma nova política de compensação.

Falhas anteriores ao claim, como composição ausente ou incompatível, impedem a continuidade e não consomem a interação.

### 10. Compensação do claim

A compensação só é permitida quando:

- o marcador `execution_start_committed_at` está comprovadamente ausente;
- está comprovado que o Executor não foi invocado;
- o lease ainda está válido;
- o TTL da interação ainda não expirou;
- os identificadores e a versão esperada correspondem ao claim compensado.

A compensação ocorre atomicamente e:

- restaura `AwaitingClarification`;
- restaura a mesma `continuation_reference` da mesma etapa e sua associação/hash;
- mantém o `execution_reference`;
- reverte o incremento de `clarification_attempt`;
- remove a deduplicação vinculada à tentativa compensada;
- libera o lease;
- atualiza a versão.

Situações especiais:

- **Lease expirado com TTL vigente:** o lease expirado não autoriza compensação. Aplica-se o processo de avaliação de expiração de lease já definido na ADR-014, sem restauração automática.
- **TTL expirado:** a interação é encerrada como `Expired`, invalidando a `continuation_reference`; a referência anterior não é restaurada.
- **Estado do marcador desconhecido:** não autoriza compensação; aplica-se o tratamento conservador da seção 9.1.
- **Invocação possível:** se a invocação do Executor puder ter ocorrido, não se compensa automaticamente.

### 11. Respostas semanticamente inválidas

Uma resposta semanticamente inválida:

- não consome a `continuation_reference`;
- não executa o Executor;
- não incrementa `clarification_attempt`;
- não altera o estado `AwaitingClarification`;
- não cria deduplicação de claim;
- não passa pelo ResponseBuilder como se fosse resultado de execução.

A estratégia fornece a orientação semântica necessária e a Application Layer coordena o retorno dessa orientação.

### 12. Contrato de saída `ApplicationOutput`

Permanece a regra de que somente o ResponseBuilder produz `Response`. O contrato `ApplicationOutput` transporta duas categorias distintas:

- **`Response`:** produzida exclusivamente pelo ResponseBuilder a partir de `Result`. Pode ser acompanhada de metadados de continuidade quando necessário. Esses metadados incluem, por exemplo, a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento. O Adapter recebe a resposta e seus metadados e os adapta ao canal.
- **`ApplicationMessage`:** produzida diretamente pela Application Layer. Não é resultado de execução, não passa pelo ResponseBuilder e não cria um `Result` artificial. É utilizada para mensagens próprias da Application Layer, como a orientação para corrigir um esclarecimento semanticamente inválido. O Adapter a adapta ao canal.

O Adapter adapta as duas categorias sem precisar conhecer as variantes internas de `Result`. O formato concreto de `ApplicationMessage` pode permanecer aberto, desde que a separação de responsabilidades seja preservada.

### 13. Compatibilidade do catálogo e das versões

O Composition Catalog mapeia uma chave lógica estável para uma composição coerente de recursos: Executor decorado, capacidade de pré-validação e recursos de reconstrução de contexto. Nomes de classes Python não são usados como identificadores persistentes de estratégia.

O estado de continuidade identifica sua versão de schema e a versão do contrato da estratégia. O catálogo verifica a compatibilidade antes de permitir a retomada. Uma migração só pode ocorrer se estiver explicitamente suportada e preservar a semântica dos dados. Se a composição estiver ausente ou incompatível, a interação não é consumida e nenhuma estratégia alternativa é executada.

Distinguem-se claramente:

- a versão otimista do `InteractionRecord`;
- a versão do schema do estado de continuidade;
- a versão do contrato da estratégia.

### 14. Falhas de entrega

A persistência da interação é independente da entrega da mensagem ao canal. Se a mensagem de esclarecimento não puder ser entregue:

- o estado `AwaitingClarification` é mantido;
- o estado de continuidade é preservado;
- as referências são preservadas;
- nenhuma nova interação é criada;
- a estratégia não é executada novamente;
- uma nova tentativa de entrega idempotente é permitida.

## Justificativa

A pré-validação separada do Executor permite rejeitar respostas semanticamente inválidas sem consumir a interação, sem incrementar tentativas e sem executar a estratégia. A vinculação da validação ao snapshot e à mensagem de origem impede que uma validação antiga autorize um claim novo.

O estado durável de continuidade na Application Layer preserva a estratégia, a etapa e os recursos de reconstrução sem transformar `Context`, Lifecycle ou Memory Provider em repositórios de conteúdo de negócio. A separação entre `continuation_reference` e `execution_reference` mantém a credencial externa distinta do handle interno e impede que o claim consuma o estado necessário à retomada.

O caminho próprio de retomada evita nova seleção de estratégia e reexecução do Pipeline, preservando a continuidade da execução original. O Composition Catalog com chave lógica estável e versões explícitas permite verificar compatibilidade sem depender de nomes de classes ou de decoradores aplicados dinamicamente.

O marcador `execution_start_committed_at` e as regras de compensação estabelecem uma fronteira conservadora entre falhas anteriores à invocação e resultados potencialmente executados. O contrato `ApplicationOutput` permite entregar mensagens da Application Layer sem violar a exclusividade do ResponseBuilder na produção de `Response`.

## Limites de responsabilidade

| Responsável | Responsabilidade |
|---|---|
| Application Layer | Mantém o estado durável de continuidade, valida a `continuation_reference`, coordena a pré-validação, preserva a vinculação e o payload normalizado, realiza ou solicita o claim, reconstrói o `Context`, resolve o Executor decorado no Composition Catalog, coordena a persistência do marcador e a saída `ApplicationOutput`. |
| Interaction Lifecycle | Mantém o estado operacional, gera e administra `clarification_id`, aplica transições, controla versão, TTL, lease, deduplicação, claim, compensação e expiração. Não conhece estratégias concretas, Decision Engine, Composition Catalog, conteúdo da pergunta, payload normalizado, regras semânticas ou políticas de limite de tentativas. |
| Composition Catalog | Mapeia a chave lógica estável para o Executor decorado, a capacidade de pré-validação e os recursos de reconstrução de contexto, verificando compatibilidade de versões. |
| Composition Root | Aplica os Decorators e compõe as implementações na inicialização da aplicação. |
| Orchestrator | Coordena a execução recebida. No modo de retomada, recebe o Executor já resolvido e o `Context` preparado; não executa Pipeline nem Decision Engine e não conhece o Composition Catalog. |
| Decision Engine | Seleciona a estratégia apenas na execução inicial. Não participa da retomada e não seleciona estratégia alternativa. |
| Executor | Implementa `async execute(request: Request, context: Context) -> Result` e as regras semânticas de sua estratégia. O contrato geral assíncrono segue a ADR-024; esta ADR não introduz dependências específicas de retomada nele. |
| Typed Observer | Observa o `Result` antes do ResponseBuilder, preservando sua responsabilidade de observação, sem assumir persistência ou coordenação da retomada. |
| ResponseBuilder | Produz `Response` exclusivamente a partir de `Result`. |
| Adapter | Adapta ao canal `Response`, com os metadados de continuidade aplicáveis, e `ApplicationMessage`, sem conhecer variantes internas de `Result` nem validar continuidade. |

## Fora do escopo

Esta decisão não define:

- token estrutural opaco para vincular validação e claim;
- persistência durável ou recuperação do payload normalizado após falhas;
- localização e persistência do conteúdo da pergunta de esclarecimento;
- estratégia de limpeza de estados de continuidade órfãos;
- ordem detalhada de exclusão e limpeza de registros;
- definição operacional de recuperação administrativa;
- mecanismo de controle de tentativas repetidas de validação;
- nomes e formatos concretos de todas as versões;
- tratamento operacional completo de exceções do validador;
- política detalhada de observabilidade;
- mecanismos adicionais de proteção do `execution_reference`;
- assinaturas, interfaces e tipos concretos;
- schema físico, tecnologia de armazenamento, parâmetros de TTL e lease e política de retenção;
- algoritmo, tamanho ou biblioteca de geração da `continuation_reference`;
- implementação do reenvio idempotente e formato concreto de `ApplicationMessage`;
- execução assíncrona obrigatória, filas, eventos, Outbox ou workers automáticos;
- implementação imediata de qualquer componente descrito nesta ADR.

Esses pontos permanecem questões futuras e não devem ser preenchidos por inferência.

## Consequências

### Positivas

- A retomada preserva a estratégia original e não depende de nova decisão.
- Respostas inválidas não consomem a interação nem incrementam tentativas.
- O estado de continuidade permanece na Application Layer, fora do Core, do `Context` e do Memory Provider.
- O Lifecycle mantém autoridade sobre o estado operacional sem conhecer regras semânticas.
- A distinção entre referência externa e handle interno reduz o risco de consumo indevido.
- O marcador e a compensação tornam explícita a fronteira entre falha anterior e execução potencial.
- `ApplicationOutput` preserva a exclusividade do ResponseBuilder na produção de `Response`.
- A compatibilidade de versões evita retomadas com composições incompatíveis.

### Custos e limitações

- A Application Layer assume responsabilidade adicional de persistência, validação, reconstrução de contexto e coordenação da retomada.
- O Composition Catalog e o estado de continuidade precisam ser implementados e mantidos de forma consistente.
- A estratégia precisa fornecer a capacidade de pré-validação sempre que puder retornar `NeedsInputResult`.
- A compensação exige coordenação atômica entre referência, tentativa, deduplicação, lease e versão.
- Persistem questões operacionais e de implementação listadas fora do escopo.

Esta ADR registra decisões arquiteturais e não afirma que a retomada, a pré-validação, o Composition Catalog, o estado de continuidade ou o contrato `ApplicationOutput` estejam implementados.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-005 — Abstração de Provedores de Memória](ADR-005-memory-abstraction.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-012 — Contexto como Contexto de Execução](ADR-012-context-as-execution-context.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](ADR-015-business-modules-as-executors.md)
- [Request Flow](../architecture/03-request-flow.md)
- [Extension Points](../architecture/06-extension-points.md)
- [Interaction Lifecycle](../architecture/08-interaction-lifecycle.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
