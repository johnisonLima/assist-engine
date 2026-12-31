# Relatório de Formalização Arquitetural — Sprint 6, Parte 4

**Escopo:** registro documental das decisões de integração de Knowledge ao AIEngine  
**Data:** 2026-12-31  
**Branch:** `feature/rag`, com base no commit `654959890559e984fe37252c983ea5830f9099ca`  
**Situação:** revisão independente concluída; correções documentais aplicadas e conferidas; implementação não iniciada

## 1. Contexto e objetivo

As Partes 1 a 3 da Sprint 6 estão implementadas e aprovadas tecnicamente. A Parte 4 conectará o Retriever ao AIEngine. A análise anterior ao código encontrou sete pontos que as ADRs não definiam. Este trabalho registra as decisões aprovadas pelo responsável pelo projeto, sem alterar código nem testes.

## 2. Lacunas encontradas

| # | Lacuna | Efeito se não fosse decidida |
|---|---|---|
| D1 | Mensagem sem representação em UTF-8 | `KnowledgeRetrievalRequest` levanta `ValueError`, e a mensagem do usuário vira erro inesperado |
| D2 | Como o AIEngine recebe modo e limites | A ADR-029 previa somente o Retriever |
| D3 | Configuração e ativação | Nenhum nome de variável definido |
| D4 | Ordem das mensagens e escaping | Exigidos, mas sem formato |
| D5 | Formato e orçamento das fontes | Unidade e tratamento do excedente indefinidos; nome de arquivo com quebra de linha pode forjar itens |
| D6 | Fontes gravadas na memória | Títulos e origens voltam ao modelo em mensagem ASSISTANT, sem delimitação |
| D7 | Redação dos textos fixos | Somente o sentido estava definido |

Os efeitos de D1 e D6 e a aceitação do nome de arquivo de D5 foram observados em uma sondagem fora do repositório, em Python 3.10.12 e 3.12.3.

## 3. Decisões aprovadas

| # | Decisão | Registro |
|---|---|---|
| D1 | Verificação explícita antes da consulta; falha controlada `ai_unsupported_content`; somente com Knowledge habilitado | ADR-029 |
| D2 | `KnowledgePolicy` imutável, com `KnowledgeMode`, em `core/ai/`; fornecida junto com o Retriever ou ambos ausentes | ADR-029 |
| D3 | `compose_knowledge(environ)`, sete variáveis obrigatórias, sem valores padrão | ADR-029 |
| D4 | SYSTEM, histórico, evidências e pergunta; escaping de `&`, `<` e `>` | ADR-031 (ordem) e ADR-032 (bloco e escaping) |
| D5 | `- título (origem)`, itens inteiros, orçamento somente dos itens e linha de omissão | ADR-031 (formato) e ADR-032 (neutralização) |
| D6 | Política de memória mantida; exceção e risco residual registrados | ADR-032 |
| D7 | Cinco textos fixos no código | ADR-031 |

As alternativas rejeitadas estão nas próprias ADRs.

## 4. ADRs alteradas

- **ADR-029:** política, validação da mensagem, composição e variáveis.
- **ADR-031:** ordem das mensagens, textos e seção de fontes.
- **ADR-032:** bloco de evidências, escaping, neutralização e fontes no histórico.

As três mantêm o status e a data originais e receberam uma linha de atualização. As decisões anteriores foram detalhadas, com uma exceção explícita: a ADR-032 agora admite que fontes gravadas retornem no histórico fora do bloco delimitado (D6). O índice de ADRs não mudou, pois não registra atualizações.

## 5. Outros documentos

| Documento | Alteração |
|---|---|
| `docs/architecture/04-components/09-ai-engine.md` | Política, validação em UTF-8 e ordem das mensagens |
| `docs/architecture/11-ai-provider-contracts.md` | Ordem das mensagens e alcance de `ai_unsupported_content` |
| `docs/architecture/09-core-execution-contracts.md` | Frase que ainda dava o Retriever como pendente |
| `06-by-component/08-ai-engine.md`, em `docs/architecture/04-components/12-dependencies/` | Novos modelos e estado do Retriever no diagrama |
| `docs/architecture/07-project-structure.md`, `docs/project-status.md`, `docs/sprints/README.md` e `sprint-06-rag.md` | Parte 3 aprovada tecnicamente; Parte 4 formalizada e não implementada |
| `part-3-implementation-report.md` | Somente a linha de situação |

O `README.md` não foi alterado: as variáveis de Knowledge ainda não têm efeito.

## 6. Consistência entre contratos

Verificação feita pelo agente que redigiu os documentos; não substitui a revisão independente.

| Verificação | Resultado |
|---|---|
| ADRs 029, 031 e 032 entre si | Cada regra tem uma única fonte, e as demais a referenciam |
| ADR-025 | Códigos, conteúdos e interpretação preservados; `ai_unsupported_content` passa a cobrir também texto sem representação em UTF-8 |
| ADR-028 | Nenhum contrato Knowledge alterado; `limit` e `max_content_length` correspondem aos campos existentes |
| ADR-030 | Mesmas regras de limites, bootstrap e ausência de valores padrão |
| ADR-033 | Busca e ordenação inalteradas |
| ADR-027 e histórico | `Context.memory_entries` continua enviado integralmente, e a gravação não muda |
| Knowledge e Memory | Continuam independentes |
| Core e infraestrutura | `KnowledgePolicy` e `KnowledgeMode` ficam no Core; `compose_knowledge` fica no Composition Root |
| SYSTEM | Uma mensagem, na posição zero, sem dado externo |
| Textos fixos | Iguais aos aprovados, comparados por script; a redação completa consta somente na ADR-031 |
| Links internos | 657 verificados em `README.md` e `docs/`, nenhum quebrado |

## 7. Compatibilidade com Python 3.10

As decisões podem ser implementadas com dataclass imutável, `Enum`, `str.encode`, `str.translate` e `unicodedata`, disponíveis nessa versão. `StrEnum`, que exige Python 3.11, não é necessário. A compatibilidade do código será comprovada por testes na implementação.

## 8. Revisão independente e pontos resolvidos

A revisão independente das propostas P1–P4 confirmou a consistência arquitetural geral e recomendou ajustes documentais pontuais, sem reformulação da arquitetura. As propostas foram aprovadas com os ajustes registrados nas ADRs e documentos relacionados.

Foram incorporadas as seguintes confirmações:
1. `KnowledgePolicy` valida `mode`, `limit`, `max_content_length` e `max_sources_length`; os limites são inteiros positivos e `bool` é rejeitado. Tipos inválidos geram `TypeError`; valores menores que 1 geram `ValueError`.
2. Retriever e política são fornecidos juntos ou ambos ausentes; a combinação incompleta gera `ValueError`.
3. Com Knowledge habilitado, sempre que `IAIProvider` for invocado, existe exatamente uma mensagem SYSTEM na posição zero. `STRICT_GROUNDED` sem evidências não invoca o provider.
4. A resposta, o aviso e a seção de fontes são separados por uma linha em branco. O orçamento de cada fonte conta a linha renderizada completa, sem o separador `\n`.
5. Evidência que não possa ser representada em UTF-8 estrito viola a fronteira do Retriever: o AIEngine levanta `ValueError`, sem dados externos na mensagem nem na causa, e o erro propaga-se. Não é convertido em `knowledge.retrieval_failed`.
6. A neutralização de título e origem usa as categorias Unicode `Cc`, `Zl` e `Zp`, substituindo cada caractere por espaço.

A revisão também identificou alinhamentos documentais menores, agora registrados nas ADRs e nos documentos de acompanhamento. A seção 6 permanece como registro histórico da autoverificação feita pelo agente redator antes da revisão independente; ela não representa a revisão independente descrita nesta seção.

### Limitações conhecidas

1. Caracteres invisíveis de formatação que não pertençam às categorias `Cc`, `Zl` ou `Zp`, como caracteres de direção bidirecional, não são neutralizados e podem alterar a aparência de um nome.
2. A pergunta do usuário não passa por escaping e pode conter texto parecido com o bloco de evidências. A separação depende de ser outra mensagem.
3. O histórico integral, as evidências e as fontes aumentam o tamanho da requisição, sem controle da janela do modelo ([S5-01](../../sprints/sprint-05-memory-provider.md#s5-01)).

### Etapas posteriores

1. Implementação e testes da Parte 4, após aprovação documental e autorização.
2. Chamada real à OpenAI com o papel SYSTEM ([S5-03](../../sprints/sprint-05-memory-provider.md#s5-03)).

## 9. Estado do Git

Antes das correções documentais desta revisão, o estado foi conferido pelo Agent em 2026-12-31: `HEAD` e `origin/feature/rag` apontavam para `654959890559e984fe37252c983ea5830f9099ca`, com working tree limpo. Esse commit incorporou à ADR-031 a contagem da linha renderizada completa, sem `\n`, e a separação dos blocos por linha em branco.

As correções descritas neste relatório são alterações exclusivamente documentais na branch `feature/rag`. Nenhum arquivo de `system/` foi alterado e a suíte não foi executada, pois esta etapa não modifica código. A Parte 4 não está encerrada, e sua implementação não foi iniciada.
