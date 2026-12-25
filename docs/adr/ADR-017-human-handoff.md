# ADR-017 — Human Handoff

**Status:** Aceita
**Data:** 2026-12-05

**Evolução:** A assinatura síncrona de Executor mostrada nesta ADR foi substituída pela assinatura assíncrona da [ADR-024](ADR-024-async-core-execution.md). A posição do Human Handoff como estratégia que implementa o contrato geral permanece vigente.

## Context

O Assist Engine prevê o encaminhamento de uma solicitação para atendimento humano como estratégia possível, mas a arquitetura ainda não formaliza as responsabilidades, referências entre canais, controle operacional e recuperação dessa transferência. Sem limites explícitos, o fluxo pode acoplar o Core a integrações específicas, confundir o estado do Handoff com o Interaction Lifecycle ou deixar transferências concorrentes e resultados incertos sem tratamento definido.

O Human Handoff precisa participar do fluxo existente de execução por contratos, preservar as semânticas de `Executor`, `Result` e Interaction Lifecycle e permitir integração com canais e destinos humanos substituíveis.

## Alternativas consideradas

**1. Tratar Human Handoff como comportamento interno do Orchestrator**

Essa opção colocaria lógica de transferência e dependências de integração no componente de coordenação.

**2. Representar Human Handoff como uma Tool ou como parte do Interaction Lifecycle**

Essa opção misturaria a estratégia de execução com uma capacidade técnica, ou incorporaria ao Lifecycle um controle operacional com finalidade e ciclo de vida próprios.

**3. Representar Human Handoff como estratégia `Executor`, integrada por portas e controle operacional próprio**

Essa opção reutiliza o contrato de execução existente, mantém a coordenação por contratos e separa a transferência do estado de continuidade do Interaction Lifecycle.

## Decisão

### Human Handoff como estratégia de execução

`HumanHandoff` implementa diretamente o contrato geral `Executor`, sem adaptador intermediário:

```text
async execute(request: Request, context: Context) -> Result
```

O Decision Engine seleciona Human Handoff como estratégia por meio do contrato `Executor`. O Orchestrator coordena a execução selecionada e encaminha o `Result` pelo fluxo existente, sem conhecer a implementação concreta de `HumanHandoff` ou interpretar variantes de `Result` para administrar a transferência.

Human Handoff termina a execução atual conforme as semânticas do resultado produzido. A transferência não modifica o contrato de `Executor`, não introduz uma variante de `Result` e não atribui ao Executor a coordenação global da aplicação.

### Limites de integração

`HumanHandoff` coordena a estratégia e o processo de transferência. `HumanHandoffPort` define o contrato para solicitar a operação de transferência externa. A implementação concreta desse contrato realiza a operação na plataforma correspondente e permanece fora do Core. `HumanHandoff` depende do contrato, não da implementação concreta.

`HandoffReferencePort` é a abstração responsável pelas referências externas de transferência: sua emissão, validação e associação segura ao registro correspondente de Handoff. A referência permite que uma interação iniciada em um canal seja vinculada ao atendimento humano, inclusive quando o canal de destino difere do canal de origem. Ela não expõe identificadores internos nem substitui a validação das identidades de conversa, participante e canal aplicáveis.

As referências de Handoff são conceitualmente opacas e não devem conceder acesso além da transferência a que pertencem. Propriedades de uso único, validade, concorrência e tratamento de referência inválida, expirada ou consumida devem ser preservadas pela arquitetura. Algoritmo, formato físico e tecnologia de armazenamento não são determinados por esta decisão.

As referências de Handoff são distintas de `continuation_reference`, que pertence ao Interaction Lifecycle e à retomada de uma etapa de esclarecimento. Uma referência não é reutilizada como a outra.

### Comunicação com o controle operacional

Como decisão complementar aprovada em 2026-12-06, `HandoffOperationalControlPort` estabelece a comunicação entre `HumanHandoff` e o componente de controle operacional da integração do canal. `HumanHandoff` consome o contrato para solicitar a preparação operacional da transferência e comunicar o resultado da operação externa; o componente de controle operacional o implementa. O contrato é independente de `HumanHandoffPort` e `HandoffReferencePort`: não executa a transferência externa nem gerencia referências.

O componente de controle operacional permanece como única autoridade sobre a suspensão e liberação da automação e sobre a persistência dos estados operacionais. A definição do contrato integra a capacidade necessária a `HumanHandoff`; sua implementação e o estado operacional permanecem fora do Core, do Adapter Layer e do Interaction Lifecycle. Métodos, assinaturas, tipos de retorno, protocolo e detalhes de falha permanecem por definir.

### Configuração dos destinos

O catálogo centralizado de destinos humanos é responsabilidade da Application Layer e fica fora do Core. A configuração associa uma regra de encaminhamento ao destino apropriado e permite que o canal de destino seja diferente do canal de origem. A integração resolve a entrega por meio das abstrações pertinentes; o Core não depende de cadastro, protocolo ou canal concreto.

A arquitetura define a responsabilidade e a separação da configuração, mas não escolhe tecnologia de armazenamento, formato físico ou ferramenta administrativa.

### Controle operacional e persistência

O estado operacional do Human Handoff é independente do Interaction Lifecycle. Ele registra e controla a transferência, incluindo sua associação às identidades relevantes, o bloqueio de processamento automatizado enquanto a transferência estiver ativa, a concorrência e a recuperação de resultados incertos. Esse controle não é armazenado no `Context`, no Memory Provider ou no estado do Interaction Lifecycle.

O controle operacional e os registros necessários à recuperação devem ser duráveis. A operação precisa preservar exclusão de concorrência para impedir transferências duplicadas ou processamento automatizado conflitante. Ao iniciar uma transferência, novos processamentos automatizados são suspensos; as demais execuções já admitidas para a conversa devem terminar antes de a transferência externa começar. A execução atual de `HumanHandoff`, que coordena a preparação e a transferência, não integra o conjunto a drenar, mas sua exclusão não dispensa a drenagem de outras execuções concorrentes. A forma de identificar ou transportar essa distinção permanece por definir. A intenção de transferência, identificada como `TransferPending`, deve ser persistida antes da operação externa. Se essa persistência falhar, a operação externa não começa. Por `HandoffOperationalControlPort`, `HumanHandoff` solicita a preparação e, após a operação via `HumanHandoffPort`, comunica o resultado ao controle operacional. A implementação do controle confirma se a transferência pode prosseguir e persiste o estado correspondente; mantém ou libera o bloqueio conforme as regras desta decisão.

A implementação do controle operacional também é responsável por garantir idempotência e exclusão de concorrência para as solicitações de preparação e os registros de resultado. Repetições não podem provocar transferências duplicadas, estados inconsistentes ou transições indevidas; resultados incertos ou conflitantes mantêm o bloqueio até recuperação ou reconciliação segura. Chaves, identificadores e protocolos para essas garantias não são definidos por esta decisão.

A suspensão permanece vigente até que uma conclusão ou liberação seja confirmada pelas regras aplicáveis. Se a transferência for confirmada externamente, mas a atualização interna falhar, o bloqueio permanece. Timeout ou ausência de resposta, isoladamente, não comprova que seja seguro liberar o bloqueio.

Falhas conhecidas e resultados incertos são distinguidos. Uma falha conhecida é tratada conforme o resultado controlado apropriado ao contrato de `Executor`; exceções inesperadas permanecem exceções e seguem as regras gerais de execução. Transferências confirmadas externamente ou cujo resultado seja incerto não são repetidas automaticamente. Se não for possível determinar se uma transferência externa ocorreu, o estado permanece recuperável e não se presume que seja seguro repetir a operação ou liberar o processamento automatizado; é necessária verificação e reconciliação explícitas.

O Interaction Lifecycle mantém suas responsabilidades atuais de continuidade, claim, Execution Lease e recuperação de interações persistidas. Uma lease expirada continua sem comprovar falha. A coordenação entre os dois controles não transfere o estado operacional de Handoff ao Lifecycle nem altera as transições já definidas pela ADR-014.

### Auditoria administrativa

Ações administrativas de reconciliação de transferência incerta, liberação segura do processamento automatizado, autorização explícita de retomada futura e alteração da configuração de destinos geram registros auditáveis, duráveis e append-only. Os registros preservam informação suficiente para identificar a ação, o alvo afetado, seu resultado, quando ocorreu, o responsável identificado pela ação e a justificativa quando aplicável, sem registrar credenciais ou referências sensíveis indiscriminadamente.

O mecanismo de auditoria administrativa é separado do estado e das transições do Interaction Lifecycle. A arquitetura não introduz um mecanismo de autenticação ou autorização por esta decisão, nem escolhe tecnologia, esquema físico ou política de retenção.

## Fora do escopo

Esta decisão não define:

- assinaturas, tipos de retorno e detalhes de falha de `HandoffOperationalControlPort`;
- implementação concreta de `HumanHandoffPort`, `HandoffReferencePort` ou `HandoffOperationalControlPort`;
- tecnologia de persistência, formato de configuração, protocolo ou fornecedor de integração;
- algoritmo, tamanho ou biblioteca criptográfica para referências;
- parâmetros operacionais de espera, validade, lease ou retentativa;
- execução assíncrona obrigatória, filas, eventos, Outbox ou workers;
- implementação de autenticação ou autorização administrativa;
- detalhes físicos de auditoria, retenção ou consulta dos registros;
- uma estratégia automática de reconciliação ou recuperação global;
- funcionalidades futuras de supervisão, métricas ou administração além das ações explicitamente previstas.

A decisão arquitetural não afirma que Human Handoff, seus ports, armazenamento, integrações ou auditoria estejam implementados.

## Consequências

### Positivas

- Human Handoff participa do fluxo do Core pelo contrato de `Executor` existente.
- Decision Engine e Orchestrator preservam suas responsabilidades e não dependem de integrações concretas.
- Referências externas, destinos e integrações permanecem desacoplados dos identificadores internos e dos contratos do Core.
- Controle operacional, recuperação e auditoria administrativa ficam separados do Interaction Lifecycle.
- A arquitetura pode integrar destinos em canais distintos sem introduzir dependência de canal no Core.

### Custos e limitações

- A aplicação precisa compor `HumanHandoff`, seus ports, configuração de destinos e implementações externas, incluindo o controle operacional na integração do canal.
- Persistência durável, concorrência e recuperação precisam ser implementadas antes de depender do Handoff em produção.
- A operação em estado incerto exige reconciliação explícita e pode manter suspenso o processamento automatizado até haver evidência segura para prosseguir.
- A decisão define garantias e responsabilidades, mas deixa tecnologias e parâmetros operacionais para decisões de implementação.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](ADR-015-business-modules-as-executors.md)
- [ADR-016 — Política de Retry do Subsistema de Tools](ADR-016-tool-retry-policy.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
- [Request Flow](../architecture/03-request-flow.md)

Esta ADR registra as decisões arquiteturais do Human Handoff. A especificação complementar detalhará estados, fluxos e contratos sem substituir as fontes de verdade dos contratos de execução e do Interaction Lifecycle.
