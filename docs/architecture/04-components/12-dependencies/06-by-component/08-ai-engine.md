# AI Engine

Este documento registra as dependências permitidas e proibidas do AI Engine. A responsabilidade de conversão de `AIProviderResponse` em `Result` está na [ADR-025](../../../../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md); a execução assíncrona está na [ADR-024](../../../../adr/ADR-024-async-core-execution.md).

## Visão de fluxo e dependências

```mermaid
flowchart TD
    Orchestrator[Orchestrator async] -->|solicitação síncrona de seleção| Decision[Decision Engine síncrono]
    Decision -->|Executor selecionado| Orchestrator
    Orchestrator -->|await Executor.execute| AIEngine[AI Engine async]
    AIEngine -->|await retrieve| KnowledgePort[IKnowledgeRetriever async]
KnowledgePort -. implementado por .-> KnowledgeAdapter[Knowledge Adapter]
KnowledgeAdapter --> KnowledgeIndex[Índice documental imutável]
AIEngine -->|await retrieve| KnowledgePort[IKnowledgeRetriever async]
KnowledgePort -. implementado por .-> KnowledgeAdapter[Knowledge Adapter]
KnowledgeAdapter --> KnowledgeIndex[Índice documental imutável]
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
Root -. injeta IKnowledgeRetriever opcional .-> AIEngine
Root -. injeta IKnowledgeRetriever opcional .-> AIEngine
```

Quando configurado, o AIEngine consulta IKnowledgeRetriever antes da geração, de forma sequencial. Knowledge Adapter e índice são infraestrutura; o Core conhece somente o contrato. Quando configurado, o AIEngine consulta IKnowledgeRetriever antes da geração, de forma sequencial. Knowledge Adapter e índice são infraestrutura; o Core conhece somente o contrato. O fluxo externo do provider é assíncrono. O Adapter implementa `IAIProvider`, retorna `AIProviderResponse` e não depende de `Result`. O AI Engine interpreta a resposta normalizada e produz `Result`. O Orchestrator aguarda o Executor e depois chama o ResponseBuilder síncrono. O Decision Engine seleciona a estratégia; o Orchestrator não seleciona o provider. O Composition Root escolhe e injeta a implementação de `IAIProvider`. A sequência é serial; async não indica concorrência ou paralelismo.

## Dependências permitidas

| Dependência | Tipo | Justificativa |
|---|---|---|
| `Executor` | Contrato assíncrono | Permite ao AI Engine executar a estratégia selecionada. |
| `IAIProvider` | Porta assíncrona | Acesso à capacidade de geração. |
| `IKnowledgeRetriever` | Porta assíncrona opcional | Recuperação somente leitura de evidências documentais. |
| `Request`, `Context`, `MemoryEntry`, `Result` | Modelos do Core | Entrada, histórico transportado pelo `Context` e saída da execução. |
| `AIProviderRequest`, `AIProviderResponse` e exceções da porta | Contratos do Core | Dados normalizados na fronteira de provider. |

O Composition Root seleciona, instancia e injeta o Adapter. Essa composição não é dependência do AI Engine e não se confunde com a decisão da estratégia.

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


## Knowledge

A dependência de Knowledge é opcional. Quando ausente, a projeção de mensagens permanece sem SYSTEM e sem fontes. Quando presente, o AIEngine consulta a porta com a mensagem atual e coordena a geração de acordo com as ADRs 028–032. Memory permanece independente.


## Knowledge

A dependência de Knowledge é opcional. Quando ausente, a projeção de mensagens permanece sem SYSTEM e sem fontes. Quando presente, o AIEngine consulta a porta com a mensagem atual e coordena a geração de acordo com as ADRs 028–032. Memory permanece independente.
