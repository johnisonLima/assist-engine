# Relatório de Formalização Arquitetural — Sprint 6, Parte 4

**Escopo:** registro documental das decisões de integração de Knowledge ao AIEngine  
**Data:** 2026-12-31  
**Branch:** `feature/rag`, sobre o commit `193f978`  
**Situação:** formalização concluída; aguarda revisão independente; implementação não iniciada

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

## 8. Pontos pendentes

### Precisam de confirmação antes do código

1. **Separação entre a resposta e o aviso ou as fontes.** Nenhum separador foi definido. Recomendação: uma linha em branco.
2. **O que conta como item no orçamento.** Recomendação: a linha inteira, com `- `, título e origem, sem contar a quebra de linha.

### Detalhe a conferir na revisão

3. **Evidência sem representação em UTF-8.** A ADR-032 registra `ValueError` sem dados externos, propagado. A regra constava da recomendação apresentada para D1, mas não foi repetida no texto da aprovação.

### Limitações conhecidas

4. Caracteres invisíveis de formatação, como os que invertem a direção do texto, não são caracteres de controle nem separadores de linha. Eles não são neutralizados nas fontes e podem alterar a aparência de um nome.
5. A pergunta do usuário não passa por escaping e pode conter texto parecido com o bloco de evidências. A separação depende de ser outra mensagem.
6. O histórico integral, as evidências e as fontes aumentam o tamanho da requisição, sem controle da janela do modelo ([S5-01](../../sprints/sprint-05-memory-provider.md#s5-01)).

### Etapas posteriores

7. Implementação e testes da Parte 4, após revisão e autorização.
8. Chamada real à OpenAI com o papel SYSTEM ([S5-03](../../sprints/sprint-05-memory-provider.md#s5-03)).

## 9. Estado do Git

Verificado em 2026-12-31, ao final da etapa:

- **Working tree:** somente os documentos das seções 4 e 5 e este relatório, sem commit.
- **Commits locais:** `feature/rag` está em `193f97850b8f1b4f81041d683646b68030fb4532`. Nenhum commit foi criado nesta etapa.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, aponta para o mesmo commit. Nenhum push foi feito.

Nenhum arquivo de `system/` foi alterado. A suíte não foi executada, porque a etapa é exclusivamente documental. A Parte 4 não está encerrada, e sua implementação não foi iniciada.
