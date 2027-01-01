# ADR-034 — Data Access Boundary and Provider Architecture

**Status:** Aceita  
**Data:** 2026-12-31

Esta ADR registra uma decisão aprovada antes da implementação. Nenhum contrato, Provider ou Tool descrito aqui existe no código na data acima.

## Contexto

A Sprint 7 pergunta se o domínio consegue acessar dados sem depender da tecnologia. O planejamento original previa um `IDataProvider`, um primeiro Provider, repositórios e mapeamentos, sem definir a relação entre eles nem um caso de uso.

A análise arquitetural da Sprint encontrou o seguinte cenário:

- Memory e Knowledge já isolam a tecnologia por portas especializadas, com adapters em `infrastructure/`.
- Não há porta, modelo ou adapter para dados de aplicação, nem consumidor que precise deles.
- `IDataProvider` e repositórios, mantidos juntos, seriam duas abstrações para a mesma função.
- Os documentos citam "consultar banco de dados" como exemplo de Tool, mas não definem a fronteira entre a Tool e o acesso aos dados.
- A matriz de dependências não prevê um contrato de dados e não admite relações sem decisão que as estabeleça.

É preciso definir quem possui o contrato de acesso a dados, quem o consome, quem o implementa e onde cada parte reside.

## Restrições arquiteturais

- O Core não conhece entidades, regras nem terminologia de domínio (ADR-007). Um contrato de dados de domínio não pode residir em `core/`.
- Bancos de dados são adapters atrás de portas (ADR-002).
- Tools são capacidades técnicas sem regra de negócio e retornam `ToolResult` (ADRs 006 e 010).
- Retry de Tools pertence exclusivamente ao subsistema de Tools (ADR-016).
- Operações de I/O são assíncronas, sem concorrência implícita (ADR-024).
- `IMemoryProvider` representa memória conversacional (ADRs 005 e 027), e `IKnowledgeRetriever`, evidências documentais (ADR-028). Nenhuma das duas é porta de dados de aplicação.
- Uma abstração exige necessidade e consumidor identificados.

## Decisão

### Papéis

| Termo | Significado nesta arquitetura |
|---|---|
| **Data Provider** | Papel arquitetural de quem fornece dados por uma porta. Não é uma interface genérica: não será criado `IDataProvider`. |
| **Repository** | A porta específica de acesso aos dados de um domínio. Cada porta representa uma capacidade de acesso a dados e contém somente as operações que seu consumidor utiliza. |
| **Provider concreto** | O adapter que exerce o papel de Data Provider, implementando um Repository com uma tecnologia. |

Entre o Repository e o Provider concreto não há outra camada de abstração.

`InteractionRepository` (ADR-014) permanece porta da Application Layer para o estado operacional das interações. A coincidência de nome não o inclui nesta decisão.

### Caso de referência

O primeiro caso é **consultar pedido por ID**. Ele serve exclusivamente para validar a arquitetura e não introduz um domínio de pedidos no produto. Sua presença no repositório não autoriza ampliar o modelo ou a porta além dessa consulta.

### Localização

| Elemento | Local |
|---|---|
| Modelos, Repository e exceção da fronteira | `system/src/modules/<domínio>/` |
| Providers concretos | `system/src/infrastructure/data/` |
| Tool concreta | `system/src/infrastructure/tools/` |
| Conexão SQLite compartilhada | módulo interno de `system/src/infrastructure/` |
| Composição | `system/src/composition_root.py` |

Um pacote em `modules/<domínio>/` não é, por si só, um Business Module. Business Module continua sendo a estratégia de domínio que implementa `Executor` (ADR-015). No caso de referência, o pacote contém somente o modelo e os contratos.

### Consumo

Uma Tool concreta recebe o Repository por injeção e o consome. A Tool:

- traduz os parâmetros recebidos para a chamada da porta e o retorno para `ToolResult`;
- não contém SQL, não conhece o Provider concreto nem a tecnologia;
- não aplica regra de negócio.

Se a consulta passar a exigir regra de negócio, a responsabilidade migra para um Business Module, conforme as ADRs 010 e 015. A regra não é acomodada na Tool, no `ParameterAdapter` nem no `ToolResultConverter`.

### Operações e falhas

- As operações desta Sprint são assíncronas e somente de leitura.
- A ausência do registro é um retorno normal e distinto de falha. A Tool a representa como sucesso técnico, de forma explícita nos dados, respeitando o significado de `data=None` no [Tool Result Contract](../architecture/10-tool-result-contract.md).
- Falha operacional conhecida é representada por uma exceção própria da fronteira, que pertence ao módulo do domínio. O Provider converte nela os erros da tecnologia, inclusive os de registro armazenado inválido. A mensagem não contém os dados consultados.
- A Tool converte essa exceção em `ToolFailureResult`. Exceções inesperadas se propagam.
- Repository e Provider não fazem retry. A Tool declara a segurança e a elegibilidade previstas na ADR-016.

### Mapeamento

| Conversão | Responsável |
|---|---|
| Registro armazenado → modelo do domínio | Provider concreto |
| Modelo do domínio → dados de `ToolResult` | Tool |
| `ToolResult` → `Result` | `ToolResultConverter` do Binding |

Linhas, cursores, conexões, SQL e exceções da tecnologia não atravessam o Repository. Não há DTO intermediário entre o registro e o modelo.

### Primeiros Providers

- **SQLite**, com `aiosqlite`, dependência já existente.
- **InMemory**, para testes.

Ambos implementam o mesmo Repository e obedecem ao mesmo contrato. A configuração dos dados é própria e independente da configuração da memória conversacional.

### Conexão SQLite

A lógica de conexão que hoje pertence ao `SQLiteMemoryProvider` será extraída para um módulo interno de infraestrutura e usada pelos dois adapters. A extração:

- preserva o comportamento do Memory Provider, incluindo a criação do arquivo e da tabela no primeiro uso;
- mantém o encerramento completo da conexão e o repasse do cancelamento;
- mantém a omissão dos parâmetros SQL nos logs;
- não carrega SQL, esquema nem modelo de nenhum dos adapters.

O módulo é detalhe da infraestrutura, não uma porta.

### Esquema

O esquema de dados é preexistente. O Provider de dados não cria arquivo, tabela nem estrutura: arquivo ou tabela ausente é falha operacional conhecida. O módulo de conexão precisa permitir essa abertura sem criação, sem alterar o uso feito pela memória.

Os testes preparam a estrutura por fixtures. Não há ferramenta de migração.

## Alternativas consideradas

### 1. `IDataProvider` genérico, com CRUD ou consulta

**Não adotada.** Ofereceria uma única interface e seguiria o nome do planejamento, mas perderia a tipagem do domínio e tenderia a expor filtros, linguagem de consulta e transações da persistência. Não há consumidor que precise dessa generalidade.

### 2. `IDataProvider` genérico combinado com repositórios

**Não adotada.** Manteria duas abstrações para o mesmo acesso, sem responsabilidade própria para a camada adicional.

### 3. Contrato técnico comum de conexão ou transação

**Não adotada.** Exporia persistência aos consumidores. O reaproveitamento necessário fica em um módulo interno da infraestrutura.

### 4. Portas específicas por domínio

**Adotada.** São tipadas, contêm somente o que o consumidor usa e seguem o precedente de Memory e Knowledge.

### 5. Tool com acesso direto ao banco

**Não adotada.** Reduziria o número de componentes, mas prenderia a capacidade à tecnologia: trocar a persistência exigiria reescrever a Tool.

### 6. Business Module como primeiro consumidor

**Não adotada para o caso de referência.** Uma consulta por identificador não contém regra de negócio. Além disso, a política geral que selecionaria o módulo entre as demais estratégias está pendente. É o caminho correto quando houver regra de domínio.

### 7. Porta em `core/`

**Não adotada.** Levaria terminologia de domínio ao Core, contra a ADR-007.

### 8. Reutilizar `IMemoryProvider`

**Não adotada.** Misturaria memória conversacional e dados de aplicação, como já rejeitado para Knowledge na ADR-028.

### 9. PostgreSQL ou SQLAlchemy no primeiro Provider

**Não adotada.** Introduziria dependência e infraestrutura sem necessidade demonstrada. SQLite já permite validar a fronteira com uma tecnologia real.

### 10. Duplicar a conexão ou usar uma conexão simples no novo adapter

**Não adotada.** Duplicar exigiria corrigir o mesmo código sensível em dois lugares; uma conexão simples poderia reintroduzir as falhas de cancelamento já corrigidas na Sprint 5.

### 11. Criação do esquema pelo Provider ou por ferramenta de migração

**Não adotada.** Um Provider de leitura não deve criar estrutura. Uma ferramenta de migração não tem necessidade demonstrada enquanto o esquema não evolui.

## Justificativa

A porta específica atende às restrições sem abstração especulativa: o consumidor recebe tipos do domínio, e o contrato cresce somente quando um consumidor precisa. Posicioná-la em `modules/<domínio>/` mantém o domínio como dono da necessidade e a infraestrutura como dependente dela, o que preserva a inversão de dependências da ADR-002 fora do Core.

A Tool já percorre o fluxo existente — intenção, Binding, Tool Engine e `Result` — sem alteração no Core. O caso de referência valida, assim, a fronteira de dados sem depender da política geral de seleção.

Dois Providers sob o mesmo contrato permitem verificar a substituição na prática, em vez de apenas declará-la.

## Fronteiras de dependência

```text
infrastructure/tools  ──→  modules/<domínio>  ←──  infrastructure/data
        │                                                  │
        ▼                                                  ▼
core/tools (contratos)                      conexão SQLite interna → aiosqlite

composition_root  ──→  conecta todos
```

As setas indicam dependência, não o fluxo de execução.

| Elemento | Pode depender de | Não pode depender de |
|---|---|---|
| Core | Seus próprios contratos | `modules/`, `infrastructure/`, tecnologia de persistência |
| `modules/<domínio>/` | Biblioteca padrão e contratos do Core necessários | `infrastructure/`, tecnologia de persistência, outros domínios |
| Tool concreta | Contratos de Tools e o Repository, com seus modelos e exceção | Provider concreto, conexão, tecnologia de persistência |
| Provider concreto | Repository, modelos e exceção do domínio; tecnologia | Tools, Memory, Knowledge, outros Providers |
| Composition Root | Implementações concretas e contratos que compõe | — |

O Tool Engine não ganha dependências: continua conhecendo somente contratos de Tools.

A troca do Provider ocorre na Composition Root e não exige alterações no domínio, na Tool nem no Core.

## Responsabilidades dos componentes

| Componente | Responsável por | Não responsável por |
|---|---|---|
| Modelo do domínio | Representar o dado de forma imutável e validar suas invariantes | Formato armazenado ou de apresentação |
| Repository | Definir as operações, os retornos e a falha da fronteira | Tecnologia, conexão, retry |
| Provider concreto | Consultar, mapear registros e converter erros da tecnologia | Regra de negócio, conteúdo da resposta |
| Tool concreta | Consumir o Repository e produzir `ToolResult` | Regra de negócio, SQL, `Result` |
| `ToolResultConverter` | Converter o resultado técnico em `Result` | Consultar dados |
| Business Module, quando existir | Aplicar regras de domínio e produzir `Result` | Implementar infraestrutura |
| Conexão SQLite interna | Abrir, encerrar e proteger a conexão | SQL, esquema, modelos |
| Composition Root | Ler a configuração, construir e injetar | Executar consultas |

## Estratégia de testes

- **Contrato:** uma única suíte, aplicada aos Providers InMemory e SQLite, cobre registro encontrado, registro ausente e argumentos inválidos.
- **SQLite:** mapeamento, registro inválido, arquivo ou tabela ausente sem criação de estrutura, banco bloqueado, cancelamento e ausência de dados nos logs, com esquema preparado por fixtures.
- **Conexão compartilhada:** os testes existentes do Memory Provider permanecem sem remoção nem enfraquecimento de cenários.
- **Tool:** testada com um substituto do Repository, incluindo ausência, falha conhecida e propagação de falha inesperada.
- **Isolamento:** o Core não importa `modules/`; `modules/` não importa infraestrutura nem persistência; a Tool não importa Providers concretos.
- **Integração:** fluxo da mensagem à resposta com o Decision Engine e o Tool Engine reais, executado com os dois Providers sem alterar o consumidor.

## Consequências

### Positivas

- O domínio e a Tool não conhecem a tecnologia de persistência.
- O contrato contém somente operações com consumidor.
- O Core permanece inalterado e agnóstico.
- A substituição do Provider é verificável por testes.
- O tratamento de cancelamento do SQLite fica em um único lugar.

### Custos e limitações

- Cada domínio exige sua própria porta e seus adapters.
- `modules/` é um novo diretório de primeiro nível em `system/src/`.
- A extração da conexão altera um componente estável da memória e exige cuidado com regressões.
- O caso de referência é demonstrativo: a porta pode não representar as necessidades de um domínio real.
- O esquema preexistente precisa ser documentado e preparado fora do Provider.
- SQLite é local, sem coordenação distribuída, como já registrado na ADR-027.

## Fora do escopo

- Escrita, atualização, exclusão, transações e Unit of Work.
- Ferramenta de migração e versionamento de esquema.
- `IDataProvider` genérico, consultas dinâmicas, paginação e ORM.
- PostgreSQL ou outra tecnologia de persistência.
- Autorização de acesso aos dados e proteção em repouso. Ambas exigem decisão antes do uso com dados reais.
- Implementação de Business Module e política geral de seleção entre estratégias.
- `InteractionRepository` e Interaction Lifecycle.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-005 — Abstração de Provedores de Memória](ADR-005-memory-abstraction.md)
- [ADR-006 — Sistema de Tools](ADR-006-tool-system.md)
- [ADR-007 — O Core não possui conhecimento sobre domínios de negócio](ADR-007-business-agnostic-core.md)
- [ADR-010 — Tools as Capabilities](ADR-010-tools-as-capabilities.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-013 — Porta de invocação técnica de Tools](ADR-013-tool-invocation-port.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-015 — Business Modules como estratégias de execução](ADR-015-business-modules-as-executors.md)
- [ADR-016 — Política de Retry do Subsistema de Tools](ADR-016-tool-retry-policy.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
- [ADR-028 — Contrato e Fronteira da Capacidade Knowledge](ADR-028-knowledge-retrieval-contracts.md)
- [Matriz Geral de Dependências](../architecture/04-components/12-dependencies/05-dependency-matrix.md)
