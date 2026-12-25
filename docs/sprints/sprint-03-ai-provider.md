# Sprint 3 — AI Provider

- **Fase:** 2 — Inteligência Artificial
- **Estado:** Concluída
- **Conclusão registrada em:** 2026-12-25
- **Pergunta orientadora:** O AI Engine consegue executar assincronamente uma requisição como Executor, usando um provider injetado e integrando seu `Result` ao fluxo coordenado pelo Orchestrator?

## Objetivo

Implementar a primeira integração entre o Core e um provider de IA, com a OpenAI como primeiro Adapter, mantendo o Core independente do SDK utilizado.

## Missões

- Contratos e semântica do AI Engine.
- AI Engine como Executor assíncrono.
- Contrato assíncrono de `IAIProvider`.
- Adapter OpenAI com o SDK assíncrono.
- Composition Root.
- Orchestrator assíncrono, com seleção de Executor por contrato.
- ResponseBuilder integrado ao fluxo.

As missões detalhadas e a rastreabilidade das decisões estão no [planejamento das Sprints](README.md#sprint-3--ai-provider).

**Restrições:** sem Decision Engine concreto, histórico conversacional, streaming, múltiplas gerações ou fallback entre providers.

## Entrega esperada

O AI Engine executa uma requisição como Executor assíncrono, utilizando um `IAIProvider` injetado pelo Composition Root, converte a resposta normalizada do provider em `Result` e integra-se ao fluxo de execução assíncrono coordenado pelo Orchestrator.

## Resultado alcançado

O AI Engine implementa o contrato assíncrono de `Executor` e recebe `IAIProvider` por injeção de dependência. Ele projeta `Request.message` na requisição ao provider, converte a resposta normalizada em `Result` e transforma as falhas conhecidas em `ControlledFailureResult`, conforme a [ADR-025](../adr/ADR-025-ai-engine-response-interpretation-and-provider-failures.md). Exceções inesperadas propagam-se.

O Adapter `OpenAIProvider` usa o SDK oficial de forma assíncrona e traduz requisições, respostas e erros conhecidos para os contratos do Core. O Composition Root lê a configuração e monta as dependências. O Orchestrator coordena o fluxo assíncrono, da construção do `Context` à `Response`, conforme as ADRs [024](../adr/ADR-024-async-core-execution.md) e [026](../adr/ADR-026-executor-selection-contract.md).

Conforme o planejamento, o Decision Engine real não faz parte desta entrega: o fluxo integrado é exercitado nos testes com um seletor de Executor simulado. Por isso, `system/src/main.py` ainda não executa o fluxo completo.

## Testes e revisão

Em 2026-12-25, a suíte completa foi executada no ambiente virtual do projeto, sem credenciais da OpenAI e também com a rede bloqueada: 147 testes aprovados, 1 ignorado e nenhum reprovado. O teste ignorado é o opcional, com chamada real à OpenAI.

A revisão independente aprovou a entrega com duas ressalvas, ambas resolvidas sem mudança no código de produção, nos contratos ou nas ADRs:

- **ACH-01:** `httpx2`, importado diretamente pelos testes do Adapter, foi declarado nas dependências de desenvolvimento.
- **ACH-02:** o teste de integração deixou de acessar o atributo privado `_provider` e passou a verificar a injeção pelo comportamento do fluxo.

## Checklist de encerramento

- [x] Contratos e exceções do AI Provider implementados.
- [x] AI Engine implementado como Executor assíncrono, com `IAIProvider` injetado.
- [x] Conversão de respostas e falhas conhecidas em `Result` conforme a ADR-025.
- [x] Adapter OpenAI implementado com o SDK oficial assíncrono.
- [x] Dependências montadas pelo Composition Root.
- [x] Orchestrator assíncrono, com seleção síncrona do Executor por contrato.
- [x] ResponseBuilder síncrono integrado ao fluxo.
- [x] Fluxo integrado validado com seletor de Executor simulado.
- [x] Testes automatizados dos contratos, componentes e integração aprovados.
- [x] Ressalvas da revisão independente resolvidas.
- [x] Configuração e documentação atualizadas.

## Validação externa pendente

A chamada real à API da OpenAI ainda não foi executada, pois depende de credenciais e créditos disponíveis. Essa validação é externa às entregas da Sprint e não representa falha dos testes automatizados. O teste permanece disponível com `ASSIST_ENGINE_LIVE_TESTS=1`, conforme as instruções do [README](../../README.md#execução-e-testes).
