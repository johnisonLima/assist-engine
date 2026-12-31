# AI Engine

Este documento registra as dependências permitidas e proibidas do AI Engine. A responsabilidade de conversão de `AIProviderResponse` em `Result` está na [ADR-025](../../../../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md); a execução assíncrona está na [ADR-024](../../../../adr/ADR-024-async-core-execution.md).

## Visão de fluxo e dependências

```mermaid
flowchart TD
    Orchestrator[Orchestrator async] -->|solicitação síncrona de seleção| Decision[Decision Engine síncrono]
    Decision -->|Executor selecionado| Orchestrator
    Orchestrator -->|await Executor.execute| AIEngine[AI Engine async]
    AIEngine -. "await retrieve, opcional (pendente)" .-> KnowledgePort[IKnowledgeRetriever async]
    KnowledgePort -. implementado por .-> KnowledgeAdapter["Knowledge Adapter"]
    KnowledgeAdapter --> KnowledgeIndex["Índice documental imutável"]
    AIEngine -->|constrói| Request[AIProviderRequest]
    Request -->|await generate| Port[IAIProvider async]
    Port -. implementado por .-> Adapter[AI Provider Adapter async]
    Adapter -->|SDK/API| External[Provider externo]
    External --> Adapter
    Adapter -->|AIProviderResponse| AIEngine
    AIEngine -->|converte| Result[Result]
    Result --> Orchestrator
    Orchestrator -->|chamada síncrona| Builder[ResponseBuilder]
    Builder --> Response[Response]
    Root[Composition Root] -. seleciona e instancia .-> Adapter
    Root -. injeta IAIProvider .-> AIEngine
    Root -. "injeta IKnowledgeRetriever opcional (pendente)" .-> AIEngine
```

O fluxo externo do provider é assíncrono. O Adapter implementa `IAIProvider`, retorna `AIProviderResponse` e não depende de `Result`. O AI Engine interpreta a resposta normalizada e produz `Result`. O Orchestrator aguarda o Executor e depois chama o ResponseBuilder síncrono. O Decision Engine seleciona a estratégia; o Orchestrator não seleciona o provider. O Composition Root escolhe e injeta a implementação de `IAIProvider`. A sequência é serial; async não indica concorrência ou paralelismo.

## Dependências permitidas

| Dependência | Tipo | Justificativa |
|---|---|---|
| `Executor` | Contrato assíncrono | Permite ao AI Engine executar a estratégia selecionada. |
| `IAIProvider` | Porta assíncrona | Acesso à capacidade de geração. |
| `IKnowledgeRetriever` | Porta assíncrona opcional | Recuperação somente leitura de evidências documentais. Aprovada pela ADR-029; integração pendente. |
| `KnowledgePolicy`, `KnowledgeMode` | Modelos do Core, em `core/ai/` | Modo e limites de uso de Knowledge, fornecidos junto com o Retriever. Aprovados pela ADR-029; não implementados. |
| `Request`, `Context`, `MemoryEntry`, `Result` | Modelos do Core | Entrada, histórico transportado pelo `Context` e saída da execução. |
| `AIProviderRequest`, `AIProviderResponse` e exceções da porta | Contratos do Core | Dados normalizados na fronteira de provider. |

O Composition Root seleciona, instancia e injeta o Adapter. Essa composição não é dependência do AI Engine e não se confunde com a decisão da estratégia.

## Knowledge

A dependência de `IKnowledgeRetriever` é opcional e está aprovada pela [ADR-029](../../../../adr/ADR-029-knowledge-integration-in-ai-engine.md). No Core, somente o AI Engine poderá consumir essa porta. A implementação concreta será injetada pela Composition Root; Knowledge Adapter e índice pertencem à infraestrutura. Knowledge é independente de Memory.

Quando a porta for fornecida, o AI Engine a consultará com a mensagem atual antes da geração, de forma sequencial, conforme as ADRs 028–032 e a [ADR-033 — Estratégia de Recuperação Textual](../../../../adr/ADR-033-textual-retrieval-strategy.md). Quando ausente, a projeção de mensagens permanecerá sem SYSTEM e sem fontes.

**Estado atual:** a porta e seus modelos existem no Core, e há um Retriever concreto na infraestrutura, mas o AI Engine ainda não os consome. No diagrama, as relações marcadas como pendentes ainda não existem no código.

## Dependências proibidas

O AI Engine não conhece Orchestrator, Decision Engine, Pipeline, ResponseBuilder, `IMemoryProvider`, `IMemoryRecorder`, outros Executors, canal, Adapter concreto, SDK, provider externo ou implementação concreta do Knowledge Retriever/índice. O Adapter não conhece `Result`, `Response`, variantes de resultado ou semântica de negócio.

## Responsabilidades

- AI Engine constrói `AIProviderRequest`, aguarda `IAIProvider`, interpreta `AIProviderResponse`, converte-a em `Result` e captura somente as exceções conhecidas do contrato.
- Adapter traduz contratos comuns para o provider e traduz erros conhecidos do SDK para as exceções da porta, preservando a causa.
- Orchestrator aguarda a estratégia selecionada e encaminha `Result`, sem interpretar suas variantes.
- ResponseBuilder recebe `Result` e utiliza somente `Result.content`.

## Limites da primeira implementação

Somente texto, uma geração por execução e resposta completa. Sem streaming, múltiplas gerações, fallback, parâmetros de geração comuns ou suporte multimodal. O modelo e as credenciais ficam na configuração do Adapter.

## Referências

- [AI Engine](../../09-ai-engine.md)
- [AI Provider Contracts](../../../11-ai-provider-contracts.md)
- [Core Execution Contracts](../../../09-core-execution-contracts.md)
- [ADR-004](../../../../adr/ADR-004-ai-provider.md)
- [ADR-021](../../../../adr/ADR-021-ai-provider-contract-ownership.md)
- [ADR-024](../../../../adr/ADR-024-async-core-execution.md)
- [ADR-025](../../../../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
