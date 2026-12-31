# Relatório de Formalização Arquitetural — Sprint 6, Parte 4

**Escopo:** registro documental das decisões de integração de Knowledge ao AIEngine  
**Data:** 2026-12-31  
**Branch:** `feature/rag`; formalização original sobre o commit `193f978`, correções posteriores sobre `6549598` e `1484b80` (seção 9)  
**Situação:** formalização concluída; revisão independente realizada, com parecer APROVADA COM AJUSTES; os cinco ajustes documentais identificados foram aplicados e aguardam conferência, da qual depende a aprovação definitiva; implementação não iniciada (situação ao final desta etapa; a implementação posterior está no [relatório da implementação](part-4-implementation-report.md))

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
| `docs/reports/sprint-6/architectural-consolidation.md` | Alterado nas correções posteriores à formalização original (commit `931c581`): prevalência das ADRs, `KnowledgePolicy`, validação em UTF-8, mensagem SYSTEM, links simbólicos, overlap e ADR-033 |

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

### 9.1. Estado da cópia de trabalho antes da publicação da formalização

Registro feito em 2026-12-31 e restaurado da primeira versão deste relatório. Ele descreve o estado local durante a etapa de redação, antes da publicação da formalização:

- **Working tree:** somente os documentos das seções 4 e 5, exceto a consolidação, e este relatório, ainda sem commit.
- **HEAD local:** `feature/rag` estava em `193f97850b8f1b4f81041d683646b68030fb4532`. Nenhum commit foi criado pelo agente durante aquela etapa de redação.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, apontava para o mesmo commit.

Posteriormente, a formalização original foi publicada no commit `bba5ec5027d2a4beac6e24029fe907f4c314e7a0`, cujo pai é `193f97850b8f1b4f81041d683646b68030fb4532`. Portanto, a ausência de commit descrita acima se refere ao estado local da etapa de redação; o commit `bba5ec5` registra a publicação posterior das alterações, não contradiz aquele registro.

### 9.2. Commits da Parte 4

Conferidos no histórico da branch. Todos são de 2026-12-31 e somente documentais.

| Commit | Etapa | Arquivos |
|---|---|---|
| `bba5ec5` | Formalização original, com as sete decisões | ADRs 029, 031 e 032, documentos da seção 5, exceto a consolidação, e este relatório |
| `6549598` | Regra complementar: separação e contagem das fontes | ADR-031 |
| `3da4fb0` | Correção: validações de `KnowledgePolicy` e evidência inválida | ADR-029 |
| `4457676` | Correção: orçamento e condição das fontes | ADR-031 |
| `a4d4b8b` | Correção: neutralização por categorias Unicode | ADR-032 |
| `931c581` | Correção: consolidação arquitetural | `architectural-consolidation.md` |
| `74d0847` | Correção: relatório | Este relatório |
| `2f15ee0` | Correção: registro da Sprint | `sprint-06-rag.md` |
| `1251f9f` e `11d2094` | Correção: dependências do AI Engine | `09-ai-engine.md` |
| `d2a949b` | Correção: estado do projeto | `project-status.md` |
| `1484b80` | Correção: situação deste relatório | Este relatório |

### 9.3. Antes das correções da seção 8

Antes das correções documentais desta revisão, o estado foi conferido pelo Agent em 2026-12-31: `HEAD` e `origin/feature/rag` apontavam para `654959890559e984fe37252c983ea5830f9099ca`, com working tree limpo. Esse commit incorporou à ADR-031 a contagem da linha renderizada completa, sem `\n`, e a separação dos blocos por linha em branco.

As correções descritas na seção 8 são alterações exclusivamente documentais na branch `feature/rag`. Nenhum arquivo de `system/` foi alterado e a suíte não foi executada, pois esta etapa não modifica código. A Parte 4 não está encerrada, e sua implementação não foi iniciada.

### 9.4. Revisão final e ajustes da seção 10

- **Estado revisado:** commit `1484b802c9510ad71b7eeb8713608842bab50367`, na branch local e na remota, com working tree limpo antes dos ajustes.
- **Estado logo após a aplicação dos ajustes pelo agente:** os sete arquivos da seção 10 estavam modificados localmente, sem commit. Naquele momento, nenhum push havia sido feito. Esse registro é histórico e não descreve o estado posterior à publicação feita pelo responsável pelo repositório.

### 9.5. Esclarecimento da cronologia da formalização original

A conferência do commit `bba5ec5` confirma que ele foi criado posteriormente sobre `193f978` e publicou a formalização original. O registro da seção 9.1 descreve a cópia de trabalho antes dessa publicação; a tabela da seção 9.2 registra os commits efetivamente presentes no histórico da branch. As duas seções, portanto, documentam momentos distintos.


## 10. Revisão final e ajustes

Uma revisão final, solicitada pelo responsável pelo projeto como revisão independente, examinou a formalização no commit `1484b80`. O parecer foi **APROVADA COM AJUSTES**: nenhum bloqueador, três ajustes necessários e duas melhorias.

**Limite de independência:** a revisão foi conduzida pelo agente que redigiu a formalização original, o que consta do próprio parecer. As correções entre `6549598` e `1484b80` não foram redigidas por ele. É distinta da autoverificação da seção 6 e da revisão da seção 8.

A revisão concluiu que a regra de UTF-8 deve permanecer no AIEngine e que nenhuma ADR, contrato ou implementação das Sprints 1 a 5 precisa mudar. Durante ela, a suíte existente foi executada em um clone temporário, sem alteração de código: 1076 testes aprovados, nenhum reprovado e 1 ignorado, em Python 3.10.12 e em 3.12.3. O resultado não valida a Parte 4, que não tem código.

| ID | Arquivo | Ajuste |
|---|---|---|
| A1 | `project-status.md`, `docs/sprints/README.md` e `sprint-06-rag.md` | Estado único da Parte 4 |
| A2 | Este relatório | Consolidação na lista de arquivos e histórico dos commits |
| A3 | ADR-029 | `KnowledgePolicy` também opcional, com padrão `None` |
| O1 | ADR-031 | Aviso e fontes mutuamente exclusivos |
| O2 | ADR-032 | Alcance da garantia de UTF-8 |

Os ajustes foram aplicados pelo mesmo agente e aguardam conferência do responsável. A aprovação definitiva da formalização e a autorização para implementar dependem de decisão explícita e não foram dadas. A implementação da Parte 4 não foi iniciada.

O parágrafo anterior descreve a situação ao final dos ajustes. Depois dela, os ajustes foram publicados no commit `5db87fe`, e o responsável autorizou a implementação, registrada no [relatório da implementação](part-4-implementation-report.md).
