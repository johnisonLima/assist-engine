# Adapter Layer

**Versão:** 1.0

**Status:** Estável

---

# Resumo

| Item          | Valor               |
| ------------- | ------------------- |
| Categoria     | Infraestrutura      |
| Tipo          | Componente          |
| Estado        | Estável             |
| Introduzido   | Architecture v1.0   |
| Depende de    | Communication Layer |
| Utilizado por | Application Layer  |

---

# 1. Objetivo

O Adapter Layer é responsável por converter mensagens entre os formatos específicos dos canais de comunicação e o modelo interno utilizado pelo Assist Engine.

Ele representa a fronteira onde informações externas deixam de possuir características específicas de suas plataformas de origem e passam a ser tratadas como objetos pertencentes ao domínio arquitetural do Assist Engine.

A partir desse ponto, nenhum componente do Core precisa conhecer detalhes de protocolos, SDKs, APIs ou formatos específicos de qualquer canal de comunicação.

---

# 2. Papel na Arquitetura

O Adapter Layer estabelece a separação entre a infraestrutura de comunicação e o núcleo do Assist Engine.

Na saída, o Adapter recebe `Response` e não conhece nem interpreta as variantes internas de `Result`, conforme a [ADR-023 — Contratos de execução e construção de Response](../../adr/ADR-023-execution-and-response-contracts.md).

```mermaid
flowchart LR

Communication[Communication Layer]

Adapter[Adapter Layer]

Application[Application Layer]

Communication --> Adapter --> Application
```

Toda requisição atravessa essa camada antes de chegar à Application Layer, que prepara o `Request` e inicia o fluxo do Core pelo Orchestrator. O ContextBuilder participa do fluxo sob coordenação do Orchestrator. O Adapter não prepara `Request` ou `Context`, não coordena o ContextBuilder nem aciona o Pipeline.

No retorno da resposta, o processo ocorre no sentido inverso.

```mermaid
flowchart LR

Application[Application Layer]

Adapter[Adapter Layer]

Communication[Communication Layer]

Application -->|ApplicationOutput| Adapter --> Communication
```

O Adapter Layer é o único componente autorizado a conhecer simultaneamente o formato externo e o formato interno das mensagens.

---

# 3. Responsabilidades

Compete exclusivamente ao Adapter Layer:

* converter mensagens recebidas para o modelo interno do Assist Engine;
* converter respostas internas para o formato esperado pelo canal de comunicação;
* adaptar ao canal as duas categorias transportadas por `ApplicationOutput`: `Response`, com os metadados de continuidade aplicáveis, e `ApplicationMessage`;
* abstrair diferenças entre plataformas externas;
* preservar informações relevantes da requisição original;
* transportar a `continuation_reference` e fornecer à Application Layer `channel_id`, `conversation_id`, `participant_id` normalizado por integração confiável e `source_message_id` da origem;
* garantir que o restante da arquitetura trabalhe sempre com modelos padronizados.

O Adapter Layer atua exclusivamente como tradutor entre dois mundos.

---

# 4. Fora do Escopo

O Adapter Layer nunca deve:

* interpretar intenções;
* executar regras de negócio;
* tomar decisões arquiteturais;
* consultar Inteligência Artificial;
* executar ferramentas;
* construir respostas;
* modificar a lógica de uma mensagem;
* validar regras do domínio;
* validar referências ou transições do Interaction Lifecycle;
* interpretar variantes internas de `Result` ou decidir se uma `ApplicationMessage` representa execução;
* acessar banco de dados.

Sua responsabilidade termina assim que a conversão entre modelos é concluída.

---

# 5. Entradas

O Adapter Layer recebe objetos produzidos pela Communication Layer.

Esses objetos podem representar qualquer tipo de evento suportado pelo canal de origem.

Exemplos:

* mensagens de texto;
* imagens;
* áudios;
* documentos;
* localização;
* interações em interfaces;
* eventos de sessão;
* webhooks.

Cada canal pode possuir sua própria estrutura de dados.

---

# 6. Saídas

Após a conversão, o Adapter Layer produz exclusivamente modelos internos pertencentes ao Assist Engine.

Esses modelos são independentes do canal de origem e podem ser utilizados por qualquer componente do Core.

Da mesma forma, durante o envio da resposta, o Adapter converte o modelo interno produzido pelo Response Builder para o formato esperado pela plataforma de destino.

O Adapter recebe da Application Layer o contrato `ApplicationOutput`, que transporta duas categorias distintas:

- `Response`, produzida exclusivamente pelo Response Builder, acompanhada dos metadados de continuidade quando existirem, incluindo a nova `continuation_reference` gerada para uma próxima etapa de esclarecimento; o Adapter adapta a resposta e os metadados ao canal;
- `ApplicationMessage`, produzida diretamente pela Application Layer, sem ser resultado de execução e sem passar pelo Response Builder, como a orientação para corrigir um esclarecimento semanticamente inválido; o Adapter a adapta ao canal.

O Adapter adapta as duas categorias sem conhecer as variantes internas de `Result` e sem interpretar o conteúdo de negócio. A estrutura concreta do contrato e o formato de `ApplicationMessage` permanecem abertos.

No fluxo de continuidade, o Adapter transporta a referência externa e os identificadores de origem à Application Layer. Não valida a `continuation_reference`, não consulta o Lifecycle, não acessa o estado de continuidade e não persiste estado. A Application Layer valida a associação da referência com canal, conversa e participante antes de encaminhar somente o `interaction_id` validado ao Core.

Quando a Application Layer indicar que uma mensagem de retomada é duplicada, o Adapter pode produzir uma resposta técnica específica do canal, se o contrato do canal permitir. A duplicidade não inicia nova execução nem gera resposta de negócio; o Adapter não decide estado nem reexecuta a solicitação.

---

# 7. Princípio da Normalização

A principal responsabilidade arquitetural do Adapter Layer é realizar a normalização das mensagens.

Independentemente de sua origem, toda requisição passa a possuir uma representação única dentro do Assist Engine.

```mermaid
flowchart TD

Whatsapp[WhatsApp]

Telegram[Telegram]

API[API HTTP]

CLI[CLI]

Discord[Discord]

Adapter[Adapter Layer]

Message[Message]

Whatsapp --> Adapter
Telegram --> Adapter
API --> Adapter
CLI --> Adapter
Discord --> Adapter

Adapter --> Message
```

Após essa etapa, o Core deixa de conhecer qualquer informação específica do canal de comunicação.

Para todos os componentes internos existe apenas uma mensagem padronizada.

Esse princípio garante independência tecnológica e reduz significativamente o acoplamento entre infraestrutura e domínio.

---

# 8. Dependências Permitidas

O Adapter Layer pode interagir com:

* Communication Layer;
* fronteira de entrada e saída da Application Layer, para entregar a mensagem normalizada e receber a saída preparada;
* contrato `ApplicationOutput`, incluindo `Response` e `ApplicationMessage`;
* modelos internos do Assist Engine;
* estruturas de dados específicas dos canais;
* contratos de conversão;
* bibliotecas necessárias para transformação de formatos.

Essa interação limita-se à passagem da mensagem normalizada para a entrada da Application Layer e ao recebimento da saída preparada para adaptação. Ela não dá ao Adapter conhecimento sobre a implementação interna da Application Layer, seus serviços ou componentes do Core.

---

# 9. Dependências Proibidas

O Adapter Layer não deve conhecer diretamente a implementação interna, os serviços ou os componentes do Core coordenados pela Application Layer, incluindo:

* Pipeline;
* Orchestrator;
* Decision Engine;
* Rule Engine;
* Tool Engine;
* AI Engine;
* Business Modules;
* Response Builder;
* regras de negócio;
* políticas de decisão;
* Composition Catalog;
* estado durável de continuidade e capacidade de pré-validação;
* regras semânticas de validação.

O Adapter interage com a Application Layer somente na fronteira de entrada e saída: entrega a mensagem normalizada e recebe a saída preparada. Não conhece como a Application Layer prepara o `Request` nem como o Orchestrator coordena ContextBuilder, Pipeline e os componentes de execução do Core.

---

# 10. Ciclo de Vida

O diagrama representa o ciclo completo da requisição. O Adapter participa na entrada e na saída, permanecendo fora do processamento interno.

```mermaid
sequenceDiagram

participant Communication

participant Adapter

participant Application
participant ContextBuilder
participant Pipeline
participant Orchestrator
participant DecisionEngine
participant Executor
participant ResponseBuilder

Communication->>Adapter: Evento externo

Adapter->>Application: Mensagem normalizada e dados de origem
Application->>Orchestrator: await process(request)
Orchestrator->>ContextBuilder: Solicita Context inicial
ContextBuilder-->>Orchestrator: Context inicial
Orchestrator->>Pipeline: Context inicial
Pipeline-->>Orchestrator: Context final

Orchestrator->>DecisionEngine: Solicita estratégia
DecisionEngine-->>Orchestrator: ExecutorSelection (Executor + Context)
Orchestrator->>Executor: await execute(Request, Context retornado)
Executor-->>Orchestrator: Result
Orchestrator->>ResponseBuilder: Result
ResponseBuilder-->>Orchestrator: Response
Orchestrator-->>Application: Response
Application->>Application: Associa metadados de continuidade
Application-->>Adapter: ApplicationOutput

Adapter-->>Communication: Resposta convertida
```

Durante todo o processamento interno do Assist Engine o Adapter permanece inativo.

---

# 11. Regras Arquiteturais

O Adapter Layer deve obedecer às seguintes regras:

* toda mensagem deve ser convertida antes de entrar no Core;
* nenhuma informação relevante do canal deve ser perdida durante a conversão;
* o modelo interno deve permanecer consistente independentemente da origem da requisição;
* nenhuma lógica de negócio deve ser implementada nesta camada;
* toda conversão deve ser determinística e reproduzível.

Essas regras garantem que o restante da arquitetura permaneça completamente desacoplado da infraestrutura de comunicação.

---

# 12. Relação com os Demais Componentes

O Adapter Layer ocupa uma posição singular na arquitetura.

Ele é o único componente autorizado a conhecer simultaneamente:

* o modelo de comunicação utilizado pelos canais externos;
* o modelo arquitetural utilizado pelo Assist Engine.

Nenhum outro componente possui essa responsabilidade.

Essa característica transforma o Adapter Layer em uma barreira de isolamento entre infraestrutura e Core.

---

# 13. Possíveis Evoluções

A arquitetura permite diversas evoluções sem alterar as responsabilidades do Adapter Layer.

Entre elas:

* novos adaptadores para diferentes canais;
* adaptação para múltiplas versões de APIs;
* suporte a novos formatos de mídia;
* serialização personalizada;
* compressão e descompressão de mensagens;
* adaptação para protocolos assíncronos;
* transformação automática entre versões de modelos.

Todas essas evoluções permanecem restritas ao processo de conversão entre formatos.

---

# 14. Considerações Finais

O Adapter Layer é o componente responsável por preservar a independência arquitetural do Assist Engine em relação aos canais de comunicação.

Ao transformar todas as mensagens em um modelo interno único, essa camada elimina a necessidade de que o Core conheça detalhes específicos de plataformas externas.

Esse isolamento permite que novos canais sejam incorporados ao sistema sem alterar sua lógica interna, mantendo a arquitetura modular, previsível e alinhada aos princípios estabelecidos na Architecture v1.0.
