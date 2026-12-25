# ADR-025 — Interpretação de respostas e falhas do AI Provider

**Status:** Aceita  
**Data:** 2026-12-25

## Contexto

A ADR-021 estabeleceu que `AIProviderResponse` é distinto de `Result`, mas deixou sua transformação sem definição. O contrato geral exige que cada Executor retorne `Result`. Também é necessário normalizar falhas técnicas do provider sem expor detalhes do SDK ao Core nem converter indiscriminadamente exceções inesperadas em resultados controlados.

## Alternativas consideradas

### 1. Adapter retorna `Result`

Essa alternativa faria a integração externa conhecer a classificação de execução do Core e atribuiria ao Adapter interpretação funcional. Ela conflita com a separação entre contrato do provider e contrato de Executor.

### 2. Criar `InterpretationPolicy` como dependência obrigatória

Uma política independente permitiria múltiplos mecanismos de interpretação, mas não há casos concretos nesta Sprint que exijam essa variação. Criá-la agora acrescentaria componente e contrato sem necessidade estabelecida.

### 3. AI Engine interpreta a resposta normalizada e produz `Result`

Mantém a tradução externa no Adapter e a semântica do resultado da estratégia no Executor AI Engine.

## Decisão

O AI Engine é responsável por converter `AIProviderResponse` em uma variante de `Result`. Ele recebe `Request` e `Context`, constrói `AIProviderRequest`, aguarda `IAIProvider.generate`, recebe a resposta normalizada, aplica o mapeamento abaixo e retorna `Result`.

| Condição | Resultado |
|---|---|
| `COMPLETED` com conteúdo textual cujo `strip()` não é vazio | `SuccessResult` com o texto retornado. |
| `COMPLETED` com `content is None` ou `content.strip() == ""` | `ControlledFailureResult(code="ai_empty_response")`. |
| `OUTPUT_LIMIT_REACHED` | `ControlledFailureResult`. |
| `CONTENT_FILTERED` | `ControlledFailureResult`. |
| `OTHER` | `ControlledFailureResult`, pois não representa conclusão normal reconhecida. |
| Exceção conhecida da fronteira `IAIProvider` | `ControlledFailureResult`. |
| Falha inesperada ou não reconhecida | Exceção propagada, preservando causa. |

Os códigos estáveis para respostas normalizadas sem sucesso são `ai_empty_response`, `ai_output_limit_reached`, `ai_content_filtered` e `ai_provider_other_finish_reason`, respectivamente. Portanto, `None`, string vazia e string composta exclusivamente por espaços resultam em `ai_empty_response`. Conteúdo de falha é mensagem segura e não deve expor dados internos do provider.

O critério `content.strip() != ""` coincide com a validação de `Result.content`, que rejeita conteúdo vazio ou composto somente por espaços conforme o contrato geral do Core.

O AI Engine não utiliza `NegativeResult` ou `NeedsInputResult` para classificar texto produzido pelo modelo. Uma recusa representada como texto numa geração `COMPLETED` é conteúdo textual normal e resulta em `SuccessResult`. O AI Engine não avalia adequação da resposta às regras de negócio.

O Adapter normaliza os erros conhecidos do SDK para as exceções agnósticas definidas em [AI Provider Contracts](../architecture/11-ai-provider-contracts.md), preservando a causa. O Adapter não conhece `Result` e não decide a semântica funcional da resposta. O AI Engine captura somente as exceções conhecidas, produz `ControlledFailureResult` com códigos estáveis e mensagens seguras e não captura `Exception` genericamente.

Conteúdo não textual recebido na mensagem de origem é rejeitado pelo AI Engine com `ControlledFailureResult` de código `ai_unsupported_content`; não há coerção, descarte ou perda silenciosa.

Não são introduzidos `Interpretation`, `InterpretationPolicy` ou `AIGenerationData`. A interpretação é responsabilidade interna do AI Engine. Uma abstração futura requer casos concretos que justifiquem estratégias distintas. `Result.data` mantém o contrato genérico existente e não recebe metadados de geração artificialmente.

## Justificativa

O AI Engine é o Executor e, por isso, conhece tanto a resposta comum da capacidade de provider quanto o resultado geral do Core. A conversão nesse limite mantém o Adapter independente de `Result` e impede que conteúdo ou semântica específicos da API externa contaminem o Core. A hierarquia de exceções separa falhas técnicas reconhecidas de defeitos ou condições inesperadas, que seguem a propagação geral de exceções da ADR-023.

## Limites de responsabilidade

- O AI Engine interpreta os campos normalizados e produz `Result`; não constrói `Response`.
- O Adapter traduz API e erros conhecidos do provider para contratos comuns; não interpreta o significado funcional nem cria `Result`.
- O Orchestrator aguarda o Executor assíncrono e encaminha `Result`; não interpreta sua variante.
- O ResponseBuilder usa somente `Result.content` para construir `Response`.

## Consequências

### Positivas

- A conversão de provider para Core possui um responsável explícito.
- O Adapter pode ser substituído sem alterar a classificação de `Result`.
- Falhas conhecidas têm códigos estáveis; as inesperadas preservam sua causa e propagam-se.
- Não se cria uma política ou estrutura de dados sem consumidor demonstrado.

### Custos e limitações

- O AI Engine precisa manter o mapeamento das categorias normalizadas e das exceções conhecidas.
- O contrato comum não preserva nesta versão modelo, tokens, custos ou metadados brutos de geração.
- As mensagens seguras dos resultados controlados precisam evitar detalhes internos e credenciais.

## Decisões relacionadas

- [ADR-004 — Abstração de Provedores de Inteligência Artificial](ADR-004-ai-provider.md)
- [ADR-009 — Utilizar Inteligência Artificial apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-021 — Propriedade dos contratos do AI Provider](ADR-021-ai-provider-contract-ownership.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [AI Provider Contracts](../architecture/11-ai-provider-contracts.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
