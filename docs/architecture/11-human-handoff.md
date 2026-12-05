# Human Handoff

**Status:** Aprovada; implementação pendente  
**Escopo:** estratégia de transferência para atendimento humano

Este documento especifica o Human Handoff como arquitetura-alvo. Não afirma que os contratos, o controle operacional, o catálogo, as integrações ou as ações administrativas estejam implementados.

## 1. Objetivo e escopo

Human Handoff transfere a responsabilidade de atendimento de uma interação automatizada para um destino de atendimento humano. A transferência é uma operação que altera quem deve receber e processar mensagens subsequentes; não é apenas uma decisão de roteamento ou a escolha de outro canal para uma resposta automatizada.

A primeira versão estabelece a estratégia de execução, as portas de integração, o catálogo de destinos, a associação segura entre a conversa original e o atendimento humano, o controle operacional durável, a suspensão de processamento automatizado, a recuperação conservadora e a auditoria das ações administrativas previstas.

As decisões específicas estão registradas em [ADR-017 — Human Handoff](../adr/ADR-017-human-handoff.md). Este documento detalha sua aplicação arquitetural sem substituir os contratos gerais de execução ou as decisões do Interaction Lifecycle.

## 2. Posicionamento arquitetural

`HumanHandoff` implementa diretamente o contrato geral `Executor`, sem adaptador intermediário:

```text
execute(request: Request, context: Context) -> Result
```

O Decision Engine seleciona Human Handoff como a estratégia para uma requisição. O Orchestrator coordena genericamente a execução selecionada por `Executor` e encaminha seu `Result` no fluxo existente. Ele não coordena detalhes da transferência, não conhece a implementação concreta da estratégia e não interpreta variantes de `Result` para administrar o Handoff.

Human Handoff é uma estratégia de execução do Core. Não é uma Tool, pois não representa uma capacidade técnica individual invocada pelo Tool Engine ou por `ToolInvocationPort`; não é um ToolFlow, que compõe etapas de Tools; e não é um PipelineStep, cuja responsabilidade é preparar tecnicamente a requisição antes da execução.

`HumanHandoff` coordena a estratégia e o processo de transferência. A Application Layer mantém o catálogo centralizado de destinos, mas não é proprietária do controle operacional. Esse controle pertence a um componente próprio da integração do canal, separado do Adapter Layer. Ports expressam as capacidades necessárias; integrações concretas realizam operações em plataformas externas. Essas integrações não são dependências do Core.

Durante o processo, `HumanHandoff` coordena a estratégia e solicita a operação externa por `HumanHandoffPort`; o componente de controle operacional aplica as condições de suspensão, drenagem, persistência, bloqueio e recuperação. Essas responsabilidades precisam comunicar-se o suficiente para preservar a ordem e as condições de segurança especificadas. O mecanismo concreto de comunicação e composição entre elas permanece indefinido nesta versão e será definido em uma decisão futura de implementação. Isso não cria um novo Port ou altera o contrato geral de `Executor`.

## 3. Componentes e responsabilidades

| Elemento | Responsabilidade |
|---|---|
| `HumanHandoff` | Implementa `Executor`, coordena a estratégia e a sequência do processo de transferência, interpreta os resultados conhecidos da operação e produz o `Result` correspondente. Não coordena o fluxo global da aplicação. |
| `HumanHandoffPort` | Define o contrato para solicitar a operação externa de transferência ao destino resolvido. Não coordena a estratégia nem o processo operacional. |
| Implementação concreta de `HumanHandoffPort` | Realiza a operação solicitada na plataforma correspondente e retorna o resultado conforme o contrato. É detalhe de integração fora do Core. |
| `HandoffReferencePort` | Gera e valida referências externas, consome-as atomicamente quando usadas, recupera a associação e a vincula ao registro original de Handoff, conforme o fluxo aplicável. |
| Application Layer | Mantém o catálogo centralizado de destinos e trata a saída da estratégia conforme os contratos gerais. Não é proprietária do controle operacional do Handoff. |
| Componente de controle operacional da integração do canal | Componente próprio, separado do Adapter Layer. Suspende a admissão de novos processamentos automatizados, controla e aguarda a drenagem dos processamentos já iniciados, mantém bloqueada a conversa após transferência confirmada ou incerta, controla e persiste duravelmente o estado operacional e coordena sua recuperação e reconciliação conforme as decisões aprovadas. Não se define aqui seu nome, interface ou implementação concreta. |
| Integração do canal | Transporta mensagens e referências entre o canal e a aplicação, normaliza as identidades fornecidas pelo canal e aplica os comportamentos de entrega suportados por aquele canal. |
| Adapter Layer | Converte mensagens e respostas entre os modelos internos e os formatos dos canais. É separado do componente de controle operacional e não é proprietário do estado da transferência. |

Não se definem componentes concretos adicionais para catálogo, notificação ou administração. O componente de controle operacional é parte própria da integração do canal; seu nome, interface, composição e tecnologia de armazenamento permanecem indefinidos.

`HumanHandoff` coordena a estratégia; o componente de controle operacional mantém o estado e aplica as condições operacionais. A implementação concreta solicita a transferência externa por `HumanHandoffPort`. A comunicação e a composição entre essas responsabilidades são necessárias para cumprir a sequência definida, mas seu mecanismo será definido em uma decisão futura de implementação.

## 4. Configuração dos destinos humanos

O catálogo centralizado de destinos é responsabilidade da Application Layer e fica fora do Core. A configuração determina quais canais de origem permitem Handoff e associa cada origem e regra de encaminhamento ao destino humano apropriado. Um destino pode ser compartilhado por mais de uma origem. O destino pode pertencer a canal diferente do canal de origem.

A configuração valida que as referências a canais e destinos estejam definidas e habilitadas. A aplicação valida novamente a existência e a disponibilidade configurada do destino durante a transferência, pois a configuração pode ter mudado desde sua consulta. Destino inexistente ou indisponível resulta em `NegativeResult`, conforme a tabela de resultados.

A disponibilidade da primeira versão é determinada pela configuração. Não há verificação em tempo real da presença de atendentes, da capacidade da fila ou da aceitação por uma pessoa. Assim, confirmação da transferência significa que a operação de encaminhamento foi confirmada pela integração, não que um atendente aceitou ou concluiu o atendimento.

A tecnologia de armazenamento, o formato físico da configuração e a ferramenta de administração não são definidos aqui.

## 5. Identidade e referências de Handoff

A associação da transferência preserva, quando aplicáveis, as identidades distintas de canal, conversa, participante e interação:

| Identificador | Uso na associação |
|---|---|
| `channel_id` | Identifica o canal de origem ou, quando diferente, o canal de destino no contexto da transferência. |
| `conversation_id` | Identifica a conversa no canal correspondente. |
| `participant_id` | Identifica o participante conforme normalizado pela integração confiável do canal. |
| `interaction_id` | Identifica a interação do Interaction Lifecycle somente quando aplicável e previamente validada pela Application Layer. |

Em uma transferência que permanece no mesmo canal, utiliza-se a identidade existente da conversa, associada aos identificadores de origem validados. Em uma transferência entre canais, a correlação com a conversa original usa uma referência externa opaca, temporária e de uso único. A referência não expõe identificadores internos e só permite recuperar a associação de Handoff a que pertence.

`HandoffReferencePort` é responsável por:

- gerar a referência externa e associá-la ao registro original de Handoff;
- validar a referência e sua validade antes de aceitar seu uso;
- consumir o uso único atomicamente, impedindo que solicitações concorrentes estabeleçam mais de uma associação;
- recuperar, após validação e consumo bem-sucedidos, a associação original vinculada à referência.

Uma referência inválida, expirada ou já consumida não autoriza acesso à interação original nem cria nova associação. A referência de Handoff é distinta da `continuation_reference`: esta pertence ao Interaction Lifecycle, é validada com conversa e participante e permite retomar uma etapa de esclarecimento. Uma referência não substitui nem reutiliza a outra.

Algoritmo criptográfico, tamanho, formato físico e tecnologia de armazenamento das referências permanecem fora do escopo desta especificação.

## 6. Estado operacional da transferência

O estado operacional do Handoff é independente do Interaction Lifecycle. Os estados definidos são:

| Estado | Significado |
|---|---|
| `TransferPending` | A intenção de transferir foi persistida; a operação externa ainda não tem resultado confirmado. |
| `Transferred` | A operação externa de encaminhamento foi confirmada. Isso não significa aceitação nem conclusão do atendimento por um atendente. |
| `TransferFailed` | O resultado conhecido confirma que a operação de transferência falhou. A suspensão só pode ser liberada quando isso for seguro e a atualização interna correspondente estiver confirmada. |
| `TransferUncertain` | Não é possível determinar se a operação externa ocorreu. A transferência requer verificação e reconciliação explícitas. |

O estado representa o resultado operacional da transferência, não o envio de mensagem ao usuário. A notificação possui estado separado:

| Estado da notificação | Significado |
|---|---|
| Pendente | A notificação ainda não foi confirmada como enviada. |
| Enviada | O envio da notificação foi confirmado. |
| Falha | O envio falhou ou não pôde ser confirmado. |

Uma falha de notificação não desfaz nem altera, por si só, o estado da transferência. A notificação pode ser tratada independentemente.

As transições persistem de forma durável e respeitam as regras de concorrência. Esta especificação não adiciona outros estados nem determina a representação física ou os métodos do armazenamento.

## 7. Fluxo de transferência

A sequência de transferência é:

1. O Decision Engine seleciona `HumanHandoff` como estratégia `Executor`.
2. O componente de controle operacional da integração do canal suspende a admissão de novos processamentos automatizados para a conversa afetada.
3. Esse componente controla a drenagem dos processamentos automatizados já iniciados e aguarda sua conclusão.
4. Se não for possível confirmar a conclusão dentro do limite configurado, o bloqueio permanece e a operação externa de transferência não começa.
5. Após a conclusão dos processamentos ativos, o componente de controle operacional persiste a intenção `TransferPending`. Falha nessa persistência impede o início da operação externa.
6. Somente após a persistência bem-sucedida, `HumanHandoff` solicita a operação por `HumanHandoffPort`.
7. A implementação concreta realiza a operação na plataforma correspondente e retorna seu resultado.
8. O componente de controle operacional persiste o resultado como `Transferred`, `TransferFailed` ou `TransferUncertain`, conforme seja conhecido. Se a confirmação externa ocorrer, mas a atualização interna falhar, esse componente mantém o bloqueio e a transferência requer reconciliação.

```mermaid
sequenceDiagram
    participant DE as Decision Engine
    participant ORCH as Orchestrator
    participant HH as HumanHandoff
    participant CTRL as Controle operacional da integracao do canal
    participant PORT as HumanHandoffPort
    participant INT as Implementacao da integracao
    participant EXT as Plataforma externa

    DE-->>ORCH: seleciona HumanHandoff pela estrategia Executor
    ORCH->>HH: encaminha a execucao pelo contrato Executor
    Note over HH,CTRL: HumanHandoff coordena a estrategia; CTRL controla o estado operacional. A comunicacao e composicao entre eles sao necessarias, mas o mecanismo concreto nao esta definido.
    CTRL->>CTRL: suspende novos processamentos automatizados
    CTRL->>CTRL: drena processamentos ja iniciados
    alt conclusao nao confirmada no limite configurado
        CTRL->>CTRL: mantem bloqueio; nao inicia transferencia
    else processamentos concluidos
        CTRL->>CTRL: persiste TransferPending
        alt falha de persistencia
            CTRL->>CTRL: mantem bloqueio; nao inicia transferencia
        else persistencia confirmada
            HH->>PORT: solicita operacao de transferencia pelo contrato
            PORT->>INT: delega a operacao externa
            INT->>EXT: realiza transferencia
            EXT-->>INT: resultado da operacao
            INT-->>PORT: resultado da integracao
            PORT-->>HH: retorna resultado conhecido ou incerto
            Note over HH,CTRL: O resultado e coordenado com a atualizacao operacional; nao se presume metodo ou contrato adicional entre HH e CTRL.
            alt atualizacao interna confirmada
                CTRL->>CTRL: persiste estado correspondente
            else transferencia externa confirmada e atualizacao falha
                CTRL->>CTRL: mantem bloqueio para reconciliacao
            end
            HH-->>ORCH: retorna Result ou propaga excecao
        end
    end
```

O diagrama descreve responsabilidades e ordem lógica, não define chamadas de método, mecanismo de comunicação ou composição entre `HumanHandoff` e o componente de controle operacional, tecnologia de persistência ou mecanismo de espera. Essa comunicação e composição serão definidas em decisão futura de implementação, sem comprometer as garantias arquiteturais. Uma transferência confirmada ou incerta não é repetida automaticamente.

## 8. Resultados e contratos de execução

Human Handoff preserva o contrato geral de `Executor` e as semânticas existentes de `Result`. O resultado da transferência é mapeado para a estratégia da seguinte forma:

| Resultado da transferência | Resultado do Executor |
|---|---|
| Transferência confirmada pela integração | `SuccessResult` |
| Destino inexistente ou indisponível segundo a configuração | `NegativeResult` |
| Rejeição explícita ou falha técnica conhecida | `ControlledFailureResult` |
| Exceção inesperada ou resultado incerto | Propagação da exceção, preservando a causa original e o bloqueio quando necessário |

`SuccessResult` confirma somente a operação técnica de encaminhamento. Não confirma que um atendente aceitou a solicitação ou concluiu o atendimento. `NegativeResult` representa um resultado negativo válido e controlado, não uma falha técnica. `ControlledFailureResult` representa falha conhecida explicitamente tratada; não substitui exceções inesperadas nem é usado para converter um resultado incerto em falha conhecida.

O `Result` é encaminhado pelo Orchestrator ao ResponseBuilder conforme o fluxo existente. O estado operacional da transferência e os metadados de notificação não são adicionados ao contrato geral de `Result` por esta especificação. `ToolResult` mantém seu significado técnico próprio e não é usado para representar o resultado estratégico do Human Handoff.

## 9. Bloqueio e comportamento dos canais

Após a transferência ser confirmada, novas mensagens associadas à interação não iniciam processamento automatizado. Quando o canal e a integração suportarem encaminhamento de mensagens, elas podem ser entregues ao atendimento humano conforme a configuração. O Adapter mantém a responsabilidade de converter mensagens e respeitar as particularidades do canal; não decide o estado operacional da transferência.

A aplicação pode enviar uma mensagem informativa ao usuário. O envio é independente do estado da transferência, e falha na notificação não desfaz uma transferência confirmada. A aplicação evita notificações repetitivas por meio do estado próprio da notificação, sem alterar o contrato geral de `Response` ou `Result`.

O encerramento do atendimento humano não reativa automaticamente o processamento pelo bot. Reativação automática está fora do escopo inicial.

## 10. Falhas, incerteza e recuperação

### Falha conhecida

Quando a integração confirma uma rejeição ou falha conhecida, o estado operacional é atualizado para `TransferFailed`. A falha é registrada e representada segundo o mapeamento de `Result`. A suspensão temporária pode ser liberada e o processamento automatizado pode continuar somente quando a falha e o estado persistido demonstrarem que isso é seguro. Exceções inesperadas não são classificadas automaticamente como falhas conhecidas.

### Transferência confirmada

Quando a plataforma externa confirma a transferência, o estado é atualizado para `Transferred` e o bloqueio permanece. A operação não é repetida. Se a atualização interna falhar após a confirmação externa, a suspensão permanece; a divergência requer verificação e reconciliação explícitas.

### Resultado incerto

Timeout, interrupção ou ausência de resposta não comprovam que a transferência falhou. O estado é `TransferUncertain` quando a incerteza é persistida; o bloqueio permanece, a operação não é repetida automaticamente e é necessária verificação explícita na plataforma externa seguida de reconciliação. O processamento automatizado só pode ser liberado quando houver evidência segura e a liberação for persistida.

Reconciliação não altera as responsabilidades do Interaction Lifecycle. Execution Lease e atomic claim continuam pertencendo ao Lifecycle e conservam suas regras: lease expirada não prova falha nem autoriza por si só a liberação do bloqueio de Handoff.

## 11. Reconciliação e auditoria administrativa

As seguintes ações administrativas produzem registros duráveis e append-only:

- reconciliação de transferência incerta;
- liberação do processamento automatizado quando comprovadamente segura;
- autorização explícita para retomada futura;
- alteração da configuração dos destinos humanos.

Cada registro preserva, no mínimo, a ação, o alvo afetado, o responsável identificado, a data e hora, o resultado e a justificativa quando aplicável. Credenciais, tokens e referências sensíveis não são registrados indiscriminadamente.

O mecanismo de auditoria é separado do estado e das transições do Interaction Lifecycle. Esta arquitetura não define mecanismos de autenticação ou autorização, tecnologia de persistência, formato físico, consulta ou retenção dos registros.

## 12. Limites e decisões futuras

O escopo inicial não inclui:

- presença de atendentes em tempo real;
- filas ou workers;
- reconciliação automática;
- tecnologia de persistência;
- algoritmo criptográfico ou biblioteca para referências;
- parâmetros operacionais definitivos, incluindo limites de espera e validade;
- interface administrativa;
- reativação automática do bot;
- integrações específicas com plataformas.

A arquitetura define as garantias de persistência prévia, concorrência, bloqueio e recuperação conservadora, mas não determina a implementação física. Funcionalidades listadas como fora do escopo não são presumidas como existentes ou aprovadas para implementação sem decisão correspondente.

## Referências

- [ADR-017 — Human Handoff](../adr/ADR-017-human-handoff.md)
- [ADR-002 — Arquitetura Hexagonal](../adr/ADR-002-hexagonal-architecture.md)
- [ADR-011 — Orquestração baseada em contratos](../adr/ADR-011-contract-based-orchestration.md)
- [ADR-014 — Ciclo de Vida das Interações](../adr/ADR-014-interaction-lifecycle.md)
- [Request Flow](03-request-flow.md)
- [Interaction Lifecycle](08-interaction-lifecycle.md)
- [Core Execution Contracts](09-core-execution-contracts.md)
- [Extension Points](06-extension-points.md)
- [Adapter Layer](04-components/03-adapter-layer.md)
- [Orchestrator](04-components/05-orchestrator.md)
- [Decision Engine](04-components/06-decision-engine.md)
- [Dependency Matrix](04-components/12-dependencies/05-dependency-matrix.md)
- [Contract-Based Communication](04-components/12-dependencies/07-contract-based-communication.md)
