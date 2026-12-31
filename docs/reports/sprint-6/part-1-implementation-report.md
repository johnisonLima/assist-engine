# Relatório de Implementação — Sprint 6, Parte 1

**Escopo:** contratos Knowledge e evolução do contrato AI Provider  
**Data:** 2026-12-31  
**Branch:** `feature/rag`; implementação inicial no commit `e79b329`, sobre `c23f381`; ajustes da revisão no commit `798ff57`  
**Situação:** encerrada e aprovada, após os ajustes da primeira revisão independente

As seções 1 a 9 registram a implementação inicial. A [seção 10](#10-ajustes-após-a-revisão-independente) registra os ajustes posteriores e prevalece onde houver diferença.

## 1. Resumo

Foram implementados:

- os contratos de recuperação de conhecimento em `core/knowledge/`: três modelos imutáveis, a porta `IKnowledgeRetriever` e a exceção `KnowledgeRetrievalError`;
- o papel `SYSTEM` no contrato do AI Provider, com as regras de cardinalidade e posição;
- o mapeamento explícito dos três papéis no `OpenAIProvider`, com falha para papel desconhecido.

O objetivo da parte foi alcançado: as próximas etapas dispõem dos contratos, e nenhum comportamento existente mudou. A suíte completa passa em Python 3.10 e 3.12. Nenhum componente consome ainda os contratos Knowledge nem envia mensagens SYSTEM.

## 2. Arquivos

### Criados

| Arquivo | Conteúdo |
|---|---|
| `system/src/core/knowledge/__init__.py` | Pacote, vazio como os demais do Core. |
| `system/src/core/knowledge/knowledge_retriever.py` | Porta e modelos, no mesmo arranjo de `core/ai/ai_provider.py`. |
| `system/src/core/knowledge/exceptions.py` | `KnowledgeRetrievalError`. |
| `system/tests/core/knowledge/test_knowledge_retriever.py` | Testes dos contratos Knowledge. |
| `docs/reports/sprint-6/part-1-implementation-report.md` | Este relatório. |

### Alterados

| Arquivo | Alteração |
|---|---|
| `system/src/core/ai/ai_provider.py` | `AIProviderMessageRole.SYSTEM` e três validações em `AIProviderRequest`. |
| `system/src/infrastructure/ai/openai_provider.py` | Mapeamento explícito dos papéis e falha para papel desconhecido. |
| `system/tests/core/ai/test_ai_provider.py` | Testes do papel SYSTEM e de sua ausência em `MessageRole`. |
| `system/tests/infrastructure/ai/test_openai_provider.py` | Testes de mapeamento e de papel desconhecido; o auxiliar `generate` passou a aceitar um request opcional. |
| `system/tests/core/test_core_isolation.py` | Dois testes de isolamento de Knowledge. |
| `docs/architecture/07-project-structure.md` | Novo pacote e seus testes; correção da frase que dizia que o contrato de RAG não estava aprovado. |
| `docs/architecture/11-ai-provider-contracts.md` | Registro de que o papel SYSTEM está implementado. As regras não mudaram. |
| `docs/project-status.md` | Estado da Sprint 6, dos contratos e resultado da suíte. |
| `docs/sprints/README.md` e `docs/sprints/sprint-06-rag.md` | Estado "Em andamento" e registro da Parte 1. Nenhum critério de aceitação foi marcado. |

## 3. Contratos Knowledge

Os modelos são dataclasses `frozen=True` com validação em `__post_init__`, como os demais do projeto. Tipo incorreto levanta `TypeError`; valor inválido levanta `ValueError`. Nenhum campo tem valor padrão.

| Modelo | Campos | Validações |
|---|---|---|
| `KnowledgeEvidence` | `chunk_id`, `document_id`, `title`, `source`, `content` (`str`); `position` (`int`) | Textos não vazios após `strip`. `position` inteiro, maior ou igual a zero, sem `bool`. |
| `KnowledgeRetrievalRequest` | `query` (`str`); `limit`, `max_content_length` (`int`) | `query` não vazia após `strip` e codificável em UTF-8. Limites inteiros positivos, sem `bool`. |
| `KnowledgeRetrievalResult` | `evidences: tuple[KnowledgeEvidence, ...]` | Normaliza para `tuple`; todos os itens devem ser `KnowledgeEvidence`; mesmo `document_id` exige mesmos `title` e `source`. Coleção vazia é válida. |

- **Imutabilidade:** a normalização para `tuple` isola o resultado da lista de origem.
- **Valores preservados:** os textos são validados com `strip`, mas armazenados como recebidos.
- **Privacidade:** as mensagens de erro citam o campo, nunca o valor. O erro de UTF-8 é levantado fora do `except`, porque a `UnicodeEncodeError` carrega a consulta completa. É o mesmo cuidado já adotado nos Memory Providers.
- **`IKnowledgeRetriever`:** classe abstrata com uma única operação, `async retrieve(request: KnowledgeRetrievalRequest) -> KnowledgeRetrievalResult`.
- **`KnowledgeRetrievalError`:** herda diretamente de `Exception`, sem campos adicionais. Ausência de evidências é um resultado vazio, não essa exceção. O tratamento pertence à integração com o AI Engine.

## 4. AI Provider

`AIProviderMessageRole` contém `SYSTEM`, `USER` e `ASSISTANT`. `MessageRole`, `MemoryEntry`, `Request` e `Context` não foram alterados.

`AIProviderRequest` manteve as validações anteriores e passou a rejeitar, com `ValueError`:

1. mais de uma mensagem SYSTEM;
2. SYSTEM fora da primeira posição;
3. request sem mensagem diferente de SYSTEM.

O único Adapter existente é o `OpenAIProvider`:

| Papel interno | Papel enviado |
|---|---|
| `SYSTEM` | `system` |
| `USER` | `user` |
| `ASSISTANT` | `assistant` |

O retorno final que convertia qualquer outro papel em `assistant` foi removido. Um papel desconhecido levanta `ValueError` antes da chamada externa.

## 5. Testes

Ambientes virtuais isolados, fora do repositório, com as dependências do `pyproject.toml` (openai 3.77.0, aiosqlite 0.22.1, pytest 9.2.0). Comandos executados a partir de `system/`:

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider
```

```bash
PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests/core/knowledge tests/core/ai/test_ai_provider.py tests/infrastructure/ai/test_openai_provider.py tests/core/test_core_isolation.py
```

| Execução | Python | Aprovados | Reprovados | Ignorados |
|---|---|---|---|---|
| Suíte completa, antes das alterações | 3.10.12 e 3.12.3 | 775 | 0 | 1 |
| Suíte completa, depois das alterações | 3.10.12 e 3.12.3 | 870 | 0 | 1 |
| Quatro alvos criados ou alterados | 3.10.12 e 3.12.3 | 164 | 0 | 0 |
| Somente `tests/core/knowledge` | 3.10.12 | 80 | 0 | 0 |

Foram acrescentados 95 testes: 80 dos contratos Knowledge e 15 nos arquivos existentes. O teste ignorado é o opcional com chamada real à OpenAI, que exige credenciais. Nenhum teste existente foi removido, e `test_whole_history_is_sent` passa sem alteração.

Como verificação complementar, 15 defeitos foram introduzidos, um por vez, em cópias temporárias do código, como aceitar `bool`, permitir SYSTEM duplicada ou restaurar a conversão genérica para `assistant`. Os testes detectaram todos.

## 6. Isolamento arquitetural

| Verificação | Meio |
|---|---|
| O Core não importa infraestrutura nem SDKs | Teste existente, que percorre todo o Core e já inclui o novo pacote. |
| Knowledge não depende de Memory, AI Engine ou outra camada do Core | Novo teste: `core/knowledge/` só pode importar a si mesmo e a biblioteca padrão. |
| Sem dependência circular | Decorre da regra anterior: o pacote não depende de nenhuma outra camada. Em um processo limpo, importar os contratos carregou somente `core` e `core.knowledge`. |
| Quem pode conhecer Knowledge | Novo teste: no Core, somente `core/ai/` poderá importar os contratos, conforme as dependências proibidas aprovadas. Hoje ninguém os importa. |

## 7. Compatibilidade

A suíte completa, incluindo infraestrutura e integração, foi executada com um interpretador Python 3.10.12, a versão mínima do projeto. O código usa `Enum`, não `StrEnum`, e nenhum recurso posterior à versão 3.10. `typing.assert_never`, por exemplo, foi evitado por exigir 3.11. A verificação continua manual (S5-12).

## 8. Divergências e pendências

### Divergências na documentação

Situação na implementação inicial. As quatro primeiras foram corrigidas depois (seção 10.3):

1. `09-core-execution-contracts.md`, seção 3, afirma que RAG é "uma capacidade futura, sem contrato aprovado para integração", o que contradiz as ADRs 028 e 029.
2. `04-components/09-ai-engine.md` descreve a integração com Knowledge no presente, embora ela não exista no código. O estado real está em `project-status.md`.
3. O mesmo documento diz, nas seções 12 e 13, que o AI Engine depende "exclusivamente" de `IAIProvider`, mas lista `IKnowledgeRetriever` nas seções 7 e 8.
4. Há trechos duplicados sobre Knowledge em `05-dependency-matrix.md`, `09-forbidden-dependencies.md` (duas seções 9.12) e `06-by-component/08-ai-engine.md`, inclusive no diagrama deste último.
5. `07-project-structure.md` dizia que o contrato de RAG não estava aprovado. Corrigido, por ser afetado diretamente por esta parte.

### Decisões que exigiram interpretação

1. **Nomes dos limites:** `limit` e `max_content_length`, conforme a consolidação, seção 4.3.
2. **Localização:** porta e modelos em um único módulo, como no AI Provider.
3. **Papel desconhecido:** `ValueError`, e não `AIProviderRequestError`. Esta representa uma recusa do provedor e viraria falha controlada no AI Engine; um papel sem mapeamento é erro de programação e deve se propagar (ADR-025).
4. **Coleção não iterável em `evidences`:** levanta o `TypeError` nativo de `tuple()`, como já ocorre em `AIProviderRequest`.

### Limitações

- `KnowledgeEvidence` não valida UTF-8. A especificação exige essa validação só para a consulta; para documentos, a consolidação a atribui à ingestão.
- `KnowledgeRetrievalResult` não rejeita `chunk_id` repetido (resolvido na seção 10.1) e não verifica os limites do request, que não conhece. Respeitá-los cabe ao Retriever.
- A representação textual (`repr`) dos modelos inclui a consulta e o conteúdo. Eles não devem ser registrados em logs.
- A aceitação do papel `system` pela API real da OpenAI não foi verificada; os testes usam o SDK real sobre transporte simulado (S5-03).

### Questões para a revisão arquitetural

Ambas foram respondidas pela revisão (seções 10.1 e 10.2).

1. **Consulta inválida em UTF-8 na integração:** uma mensagem do usuário com surrogate isolado fará `KnowledgeRetrievalRequest` levantar `ValueError`. Pelas regras atuais, a exceção se propaga, porque só `KnowledgeRetrievalError` é convertida. Convém decidir antes da integração se esse caso deve produzir falha controlada. Ele se relaciona à pendência S5-09.
2. **`chunk_id` repetido em um resultado:** confirmar se deve continuar aceito pelo contrato.

### Pontos para a Parte 2

- Garantir `title` e `source` únicos por documento, ou o resultado será rejeitado.
- Validar UTF-8 estrito nos documentos durante a ingestão.
- Iniciar `position` em zero, coerente com `chunk_id = f"{document_id}#{position}"`.
- Contabilizar `max_content_length` somente sobre `len(evidence.content)`, descartando chunks inteiros.
- Traduzir falhas conhecidas para `KnowledgeRetrievalError` sem incluir consulta, conteúdo ou caminhos na mensagem.

## 9. Confirmação de escopo

- Nenhuma ingestão foi implementada.
- Nenhum índice foi implementado.
- Nenhuma busca foi implementada, nem implementação concreta de `IKnowledgeRetriever`.
- O AI Engine não foi integrado ao Knowledge; `ai_engine.py` não foi alterado.
- Orchestrator, Decision Engine, Pipeline, Memory e Composition Root não foram alterados.
- Nenhuma decisão arquitetural foi modificada; nenhuma ADR foi alterada.
- Não houve commit, push, Pull Request nem mudança de branch. A Parte 2 não foi iniciada.

## 10. Ajustes após a revisão independente

A revisão considerou correta a direção da implementação e pediu ajustes pontuais, aplicados em 2026-12-31.

### 10.1. Unicidade de `chunk_id`

`KnowledgeRetrievalResult` passou a rejeitar, com `ValueError`, evidências com o mesmo `chunk_id`, consecutivas ou não. A ordem original e a normalização para `tuple` foram preservadas, e a mensagem de erro não contém o identificador. A regra foi formalizada na [ADR-028](../../adr/ADR-028-knowledge-retrieval-contracts.md); nenhuma outra decisão dela mudou.

Foram acrescentados quatro casos de teste: identificadores únicos aceitos na ordem original, duplicidade consecutiva, duplicidade não consecutiva e duplicidade entre documentos diferentes.

Dois testes anteriores usavam o mesmo `chunk_id` para documentos diferentes, o que a nova regra proíbe. Seus dados receberam identificadores distintos. O que verifica a divergência de `title` e `source` também passou a conferir a mensagem, para não ser satisfeito pela regra nova.

### 10.2. Consulta sem representação em UTF-8

A decisão de integração foi **deliberadamente adiada para a Parte 4**, quando o AI Engine consumir o Retriever. Até lá:

- `KnowledgeRetrievalRequest` continua rejeitando a consulta com `ValueError`;
- esse erro não é convertido em `KnowledgeRetrievalError`, cuja semântica não mudou;
- não há captura genérica nem novo código de falha.

Isso é coerente com as ADRs 029 e 031, que convertem somente `KnowledgeRetrievalError`, e com a ADR-032, que exige validar a consulta em UTF-8 estrito.

### 10.3. Documentação corrigida

| Arquivo | Correção |
|---|---|
| `docs/architecture/09-core-execution-contracts.md` | Contratos Knowledge aprovados e implementados; Retriever concreto e integração pendentes. Inclui o estado na tabela da seção 8 e registra que evidências não integram o `Context`. |
| `docs/architecture/04-components/09-ai-engine.md` | Nova subseção que separa a arquitetura aprovada da implementação atual; descrições de Knowledge deixam de afirmar comportamento existente; seções 12 e 13 deixam de contradizer a dependência opcional. |
| `05-dependency-matrix.md` | Duas seções repetidas removidas; conteúdo consolidado junto à matriz, com o estado atual. |
| `09-forbidden-dependencies.md` | Seção repetida removida. A seção única passou a ser a 9.11, e as Considerações Finais, a 9.12. |
| `06-by-component/08-ai-engine.md` | Diagrama, parágrafo e seção repetidos removidos; relações ainda inexistentes marcadas como pendentes. |
| `docs/architecture/02-architecture-v1.md` | A seção 7.7 passou a informar que a integração não está implementada. |
| `06-by-component/05-decision-engine.md` e `04-components/06-decision-engine.md` | RAG deixou de constar como capacidade futura sem contrato e como mecanismo de recuperação de memória. A proibição de o Decision Engine conhecê-lo foi mantida. |
| `docs/project-status.md`, `docs/sprints/README.md` e `docs/sprints/sprint-06-rag.md` | Situação da Parte 1 e resultado atual da suíte. |

Os três últimos grupos não foram apontados pela revisão; as correções decorrem da verificação de consistência. As ADRs 029 a 032 foram conferidas e não precisaram de alteração.

### 10.4. Testes

Mesmos ambientes e comando da seção 5, com o código final:

| Execução | Python 3.10.12 | Python 3.12.3 |
|---|---|---|
| Suíte completa | 874 aprovados, 0 reprovados, 1 ignorado | 874 aprovados, 0 reprovados, 1 ignorado |
| `tests/core/knowledge` | 84 aprovados | 84 aprovados |
| Isolamento do Core e `test_whole_history_is_sent` | 6 aprovados | 6 aprovados |

O teste ignorado continua sendo o opcional com chamada real à OpenAI. Nenhum teste foi removido, e `test_whole_history_is_sent` não foi alterado.

### 10.5. Estado do Git

Estado verificado em 2026-12-31, antes da atualização documental que registrou esta seção:

- A implementação inicial foi publicada no commit `e79b329`, depois da entrega original. Por isso a afirmação da seção 9 sobre ausência de commit vale somente para aquele momento.
- Os ajustes da revisão independente, descritos nesta seção 10, foram publicados no commit `798ff57`.
- `798ff57` era o commit atual da branch `feature/rag`, no repositório local e no GitHub.
- O working tree estava limpo, sem alterações pendentes desta entrega, como também confirmado pelo responsável pelo repositório.

Os commits foram feitos pelo responsável pelo repositório.

### 10.6. Pendências

- Aprovação arquitetural final da Parte 1: concedida depois destes ajustes; a Parte 1 está encerrada.
- Decisão sobre a consulta sem representação em UTF-8, na Parte 4.
- Chamada real à OpenAI, inclusive com o papel `system` (S5-03).

O escopo declarado na seção 9 permanece válido: não há ingestão, chunking, índice, busca nem integração ao AI Engine.
