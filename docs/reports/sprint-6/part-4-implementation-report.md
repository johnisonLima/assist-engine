# Relatório de Implementação — Sprint 6, Parte 4

**Escopo:** integração de Knowledge ao AI Engine e ao Composition Root  
**Data:** 2026-12-31  
**Branch:** `feature/rag`; implementação no commit `cb46681`, sobre `ff0938d`  
**Situação:** encerrada e aprovada em 2026-12-31, após parecer técnico independente favorável, conforme informado pelo responsável pelo projeto, e o [checklist de encerramento da Sprint](../../sprints/sprint-06-rag.md#checklist-de-encerramento)

## 1. Objetivo e escopo

Permitir que o AI Engine consulte a base documental antes de gerar respostas, conforme as ADRs 029, 030, 031 e 032. Sem Knowledge, o comportamento anterior é preservado.

Orchestrator, Pipeline, Decision Engine, `Result`, `Response`, Memory, contratos Knowledge, ingestão, índice, Retriever e Adapter OpenAI não foram alterados. Nenhuma dependência foi adicionada, e nenhuma ADR foi modificada.

## 2. Arquivos de código e testes

| Arquivo | Situação | Responsabilidade |
|---|---|---|
| `system/src/core/ai/knowledge_policy.py` | Criado | `KnowledgeMode` e `KnowledgePolicy`, com validação e sem valores padrão |
| `system/src/core/ai/knowledge_grounding.py` | Criado | Textos fixos, bloco de evidências com escaping, seção de fontes e verificação de UTF-8 |
| `system/src/core/ai/ai_engine.py` | Modificado | Dependências opcionais, sequência de consulta e geração, modos e falhas |
| `system/src/composition_root.py` | Modificado | `KnowledgeSubsystem`, `compose_knowledge` e parâmetro opcional `knowledge` em `compose_ai_engine` |
| `system/tests/core/ai/test_knowledge_policy.py` | Criado | Validações da política |
| `system/tests/core/ai/test_ai_engine_knowledge.py` | Criado | AI Engine com Knowledge |
| `system/tests/integration/test_rag_flow.py` | Criado | Composição, bootstrap e conversa sobre documentos reais |

Nenhum teste existente foi alterado, inclusive `test_whole_history_is_sent`.

## 3. Decisões aplicadas

- **Dependências:** Retriever e política são fornecidos juntos ou omitidos juntos; a combinação incompleta gera `ValueError`.
- **UTF-8:** a mensagem é verificada antes da consulta, somente com Knowledge. A verificação é própria, e não um `except` sobre a consulta, para que um `ValueError` inesperado do Retriever se propague.
- **Evidência sem representação em UTF-8:** gera `ValueError` sem dados externos na mensagem ou no encadeamento, e o provider não é chamado.
- **Escaping:** uma única passagem sobre título, origem e conteúdo. A pergunta e o histórico seguem sem modificação.
- **Fontes:** texto simples, sem escaping, com neutralização das categorias `Cc`, `Zl` e `Zp`. Um item que não cabe é omitido inteiro, e um item posterior menor ainda pode ser listado, porque a ADR-031 condiciona cada item somente ao orçamento restante.
- **Composição:** toda a configuração é validada antes do acesso aos documentos.

### Detalhes de implementação

- Espaços e quebras de linha ao final do texto gerado são removidos somente quando há aviso ou fontes, para garantir exatamente uma linha em branco.
- `KNOWLEDGE_MODE` aceita somente os dois nomes, com maiúsculas e sem variações.
- Números das variáveis são aceitos somente com dígitos decimais, sem sinal.

## 4. Testes

| Python | Antes | Depois | Reprovados | Ignorados |
|---|---|---|---|---|
| 3.10.12 | 1076 aprovados | 1249 aprovados | 0 | 1 |
| 3.12.3 | 1076 aprovados | 1249 aprovados | 0 | 1 |

A diferença corresponde aos 173 testes novos. O teste ignorado é o mesmo de antes: a chamada real à OpenAI, que não foi executada.

Também foram introduzidos 59 defeitos, um de cada vez, em cópias temporárias do código. Os testes detectaram todos.

## 5. Segurança e logging

- O único registro novo é o da falha conhecida de recuperação, com código, tipo da exceção, tipo da causa e `interaction_id`. O texto da exceção não é registrado nem exposto ao usuário.
- Os testes verificam que os logs do Assist Engine não contêm consulta, conteúdo, título, origem ou caminho.
- O escaping impede que um documento forje os delimitadores, mas não garante que o modelo ignore instruções contidas nele.

## 6. Isolamento arquitetural

O Core não importa infraestrutura, SDK nem Composition Root. No Core, somente `core/ai/` consome os contratos Knowledge. O AI Engine continua sem importar Memory.

## 7. Limitações e pendências

- **Chamada real:** o fluxo com SYSTEM e evidências não foi exercitado com a API da OpenAI ([S5-03](../../sprints/sprint-05-memory-provider.md#s5-03)).
- **Capacidade do modelo:** as evidências aumentam a requisição, e não há verificação do total enviado ([S5-01](../../sprints/sprint-05-memory-provider.md#s5-01)).
- **Fontes no histórico:** listas gravadas na memória voltam ao modelo sem escaping. É o risco residual aceito na ADR-032.
- **Histórico sem representação em UTF-8:** fora do escopo, conforme a [S5-09](../../sprints/sprint-05-memory-provider.md#s5-09).
- **Consulta:** usa somente a mensagem atual. Uma pergunta que dependa do turno anterior pode não encontrar evidências.
- **Execução:** não há canal de entrada; o fluxo é executado somente em testes.

## 8. Estado do Git

### 8.1. Ao final da implementação

Alterações somente no working tree, sobre `ff0938d344a345433da868e93faa4f05b11d4867`. O agente não fez commit nem push.

### 8.2. Publicação

Verificado em 2026-12-31, antes das alterações documentais do encerramento:

- **Commit:** `cb46681043fcfdc9eac03b72e7a7c999f3af20af`, feito pelo responsável pelo repositório, com 21 arquivos: os sete de código e testes da seção 2, este relatório e 13 documentos.
- **Branch remota:** `origin/feature/rag`, consultada diretamente no GitHub, apontava para o mesmo commit.
- **Working tree:** limpo.
