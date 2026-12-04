# ADR-016 — Política de Retry do Subsistema de Tools

- **Status:** Aceita
- **Data:** 2026-12-03

## Contexto

As ADRs-010 e 013 estabelecem que o retry pertence ao subsistema compartilhado de Tools, é desabilitado por padrão e deve respeitar a segurança da operação. A ADR-013 também permite que a configuração de uma etapa de ToolFlow prevaleça sobre a configuração da Tool quando aplicável, sem definir completamente a precedência ou o escopo das tentativas.

É necessário explicitar como a segurança da operação, a elegibilidade da falha e a configuração da política se combinam, mantendo o mesmo mecanismo para chamadas originadas pelo Tool Engine e pelo `ToolInvocationPort`.

## Decisão

### Responsabilidades

- A Tool declara as características de segurança de sua operação, inclusive se ela admite repetição segura.
- `ToolFailureResult.retryable` indica se a falha específica é elegível para uma nova tentativa. Essa elegibilidade é independente da segurança da operação.
- Uma falha marcada como `retryable` não comprova, por si só, que repetir a operação é seguro.
- Um mecanismo compartilhado do subsistema de Tools avalia as condições de retry e executa as tentativas para chamadas do Tool Engine e do `ToolInvocationPort`.
- O Tool Engine pode fornecer configuração de retry, mas não implementa mecanismo independente.
- O Tool Registry registra e disponibiliza Tools e seus metadados; não aplica políticas nem executa tentativas.
- Business Modules não implementam retry próprio.

### Condições para nova tentativa

Uma tentativa adicional somente pode ocorrer quando todas as condições abaixo forem satisfeitas:

1. A política efetiva de retry estiver habilitada.
2. A operação admitir repetição segura, conforme as características declaradas pela Tool e a avaliação do mecanismo compartilhado.
3. A falha específica estiver marcada como elegível para retry.
4. Nenhuma outra condição conhecida tornar a repetição insegura.

Retry permanece desabilitado por padrão. A declaração de segurança da Tool e a elegibilidade da falha são necessárias, mas não substituem a avaliação conjunta das condições. Falhas de validação e invocações inválidas não provocam retry. Exceções inesperadas não são consideradas automaticamente recuperáveis.

### Escopo em ToolFlows

Quando uma etapa de ToolFlow falhar, novas tentativas, se permitidas, limitam-se àquela etapa. Etapas anteriores concluídas não são executadas novamente. Se a etapa continuar falhando após as tentativas permitidas, a falha interrompe as etapas seguintes. Não há retry automático do ToolFlow inteiro.

### Precedência de configuração

A configuração efetiva segue esta precedência:

1. Configuração específica da etapa do ToolFlow.
2. Configuração da Tool.
3. Padrão: retry desabilitado.

A configuração mais específica prevalece para a política de retry, mas não pode tornar segura uma operação cuja segurança não esteja comprovada nem dispensar a elegibilidade da falha ou as demais condições desta decisão.

## Fora do escopo

Esta ADR não define:

- a representação concreta da declaração de segurança da Tool;
- a semântica detalhada e a tipagem definitiva de `ToolFailureResult.retryable`;
- a quantidade máxima de tentativas;
- intervalo, backoff ou prazo máximo de execução;
- a origem e o armazenamento das configurações;
- a representação do resultado após esgotar as tentativas;
- detalhes internos de implementação do mecanismo compartilhado.

O retry técnico de uma Tool não seleciona novamente uma estratégia pelo Decision Engine e não altera o contrato geral `Executor`. `ToolResult` continua distinto de `Result`.

## Consequências

### Positivas

- Segurança da operação não é confundida com a elegibilidade de uma falha específica.
- Tool Engine e `ToolInvocationPort` mantêm política e mecanismo de retry comuns.
- Uma falha em etapa de ToolFlow não repete etapas anteriores nem reinicia automaticamente o fluxo completo.
- O Tool Registry permanece separado da execução da política.

### Custos e limitações

- Os detalhes de configuração e execução listados em “Fora do escopo” precisam ser definidos antes de uma implementação completa.
- Uma etapa que falha encerra o ToolFlow após o esgotamento das tentativas; as etapas seguintes não são executadas.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-006 — Sistema de Tools](ADR-006-tool-system.md)
- [ADR-010 — Tools como capacidades](ADR-010-tools-as-capabilities.md)
- [ADR-013 — Porta de invocação técnica de Tools](ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)

Esta ADR complementa as ADRs-010 e 013. Suas decisões especificam a aplicação da política de retry sem substituir as responsabilidades e limites nelas estabelecidos.
