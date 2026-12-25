# Message Model

## Objetivo

O Message Model define o conjunto de modelos canônicos utilizados pelo Core do Assist Engine para representar informações durante o processamento de uma requisição.

Seu objetivo é estabelecer uma linguagem comum entre todos os componentes da arquitetura, garantindo que a comunicação ocorra de forma consistente, independente do canal de origem, do provedor de Inteligência Artificial ou do domínio da aplicação.

Os modelos apresentados neste documento representam conceitos arquiteturais e não estruturas específicas de implementação.

---

# Visão Geral

Toda requisição percorre o Assist Engine utilizando um conjunto reduzido de modelos padronizados.

```mermaid
flowchart LR

Channel["Canal"]

Message

Request

Context

Executor["Executor selecionado"]

Result["Result"]

Orchestrator

ResponseBuilder["Response Builder"]

Response

ChannelResponse["Resposta do Canal"]

Channel --> Message

Message --> Request

Request --> Executor

Context --> Executor

Executor --> Result

Result --> Orchestrator

Orchestrator --> ResponseBuilder

ResponseBuilder --> Response

Response --> ChannelResponse
```

Essa padronização permite que todos os componentes do Core compartilhem a mesma representação dos dados.

---

# Modelos Fundamentais

## Message

Representa a mensagem recebida de um canal de comunicação.

É o primeiro modelo canônico utilizado pelo Assist Engine e elimina diferenças entre plataformas como Web, WhatsApp, Telegram, Instagram ou qualquer outro canal suportado.

A partir desse momento, o Core deixa de conhecer o canal de origem.

`Message.id` identifica internamente a entidade Message. É distinto de `source_message_id`, o identificador original da mensagem fornecido pelo canal e utilizado pela Application Layer / Interaction Lifecycle na deduplicação de retomadas. A chave de deduplicação é composta por `channel_id + conversation_id + source_message_id`; nenhum desses identificadores de origem substitui `Message.id` ou integra `Request`.

---

## Request

Representa a solicitação que será processada pelo Core.

É preparada a partir da `Message` com as informações necessárias à execução. Sua estrutura mínima contém `message: Message`, obrigatório, e `interaction_id: str | None`, opcional e somente presente quando houver uma interação previamente validada pela Application Layer. O identificador é opaco ao Core, não vazio quando presente e distinto de `Message.id`. O Executor recebe `Request` e `Context` como argumentos independentes; `Request` não contém `Context`. O contrato principal está em [Core Execution Contracts](09-core-execution-contracts.md).

`Request` não contém `conversation_id`, `execution_id`, identificador de deduplicação, campo genérico `metadata`, `request_id`, `correlation_id`, `trace_id`, timestamps, `participant_id`, `continuation_reference`, histórico conversacional ou estado persistido. A Application Layer valida a referência externa fornecida pelo Adapter e encaminha somente o `interaction_id` validado. O contrato principal detalha esses limites.

---

## Context

Representa o contexto de uma única execução do Core e é recebido pelo Executor separadamente de `Request`.

`Context` é imutável. Um componente que precise alterá-lo produz uma nova instância; se não houver alteração necessária, pode retornar a mesma instância.

`Context` não armazena memória conversacional nem estado operacional persistido do Interaction Lifecycle. Memória e continuidade permanecem responsabilidades próprias, externas a esse modelo.

---

## Result

`Result` é o contrato do resultado controlado produzido por uma estratégia de execução do Core.

Não se confunde com `ToolResult`, que representa o resultado técnico de uma Tool individual. O Tool Engine interpreta `ToolResult` e consolida um `Result`; um Business Module que invoca uma Tool pela porta interpreta `ToolResult` e produz seu próprio `Result`.

As especificações principais estão em [Core Execution Contracts](09-core-execution-contracts.md), formalizado na [ADR-023 — Contratos de execução e construção de Response](../adr/ADR-023-execution-and-response-contracts.md), e [Tool Result Contract](10-tool-result-contract.md); este documento não duplica seus detalhes.

---

## Response

Representa a resposta oficial produzida pelo Core.

É construída exclusivamente pelo Response Builder a partir de um Result e constitui o contrato de saída da arquitetura.

Após sua construção, a Response pode ser convertida para qualquer formato específico de canal pelo Adapter Layer.

---

# Modelos Complementares

Além dos modelos fundamentais, o Assist Engine poderá utilizar modelos auxiliares especializados.

Entre eles:

| Modelo      | Finalidade                                                          |
| ----------- | ------------------------------------------------------------------- |
| Session     | Representação da sessão de conversação.                             |
| Metadata    | Informações adicionais utilizadas durante o processamento.          |
| Attachment  | Representação padronizada de arquivos e mídias.                     |
| ToolCall    | Solicitação de execução de uma Tool.                                |
| ToolResult  | Resultado técnico produzido por uma Tool, distinto de `Result`.     |
| MemoryEntry | Representação de informações persistidas na memória conversacional. |

Esses modelos complementam o fluxo principal sem alterar seus contratos fundamentais.

O modelo auxiliar `Metadata` desta tabela é uma possibilidade de modelo complementar para informações do processamento. Ele não estabelece uma propriedade `Result.metadata`: sua existência, obrigatoriedade e estrutura permanecem pendentes, conforme [Core Execution Contracts](09-core-execution-contracts.md).

---

# Princípios do Message Model

Todos os modelos do Core devem obedecer aos seguintes princípios:

* independência do canal de comunicação;
* independência do domínio de negócio;
* independência do provedor de IA;
* comunicação por contratos;
* simplicidade e responsabilidade única;
* reutilização entre componentes.

Esses princípios garantem que o modelo permaneça estável mesmo com a evolução da arquitetura.

---

# Evolução do Modelo

Novos modelos poderão ser incorporados ao Assist Engine sempre que representarem um novo conceito arquitetural.

Entretanto, os modelos fundamentais (`Message`, `Request`, `Context`, `Result` e `Response`) constituem a base da comunicação interna do Core e devem permanecer estáveis ao longo da evolução da plataforma.

Alterações nesses modelos exigem avaliação arquitetural, pois podem impactar múltiplos componentes do sistema.

---

# Considerações Finais

O Message Model estabelece uma linguagem comum para toda a arquitetura do Assist Engine.

Ao definir modelos canônicos independentes de tecnologias, canais e implementações específicas, a arquitetura reduz o acoplamento entre seus componentes e simplifica a comunicação ao longo do fluxo de processamento.

Esses modelos constituem a base sobre a qual serão construídos os contratos, as interfaces e as implementações do Core, servindo como referência para toda a evolução da plataforma.
