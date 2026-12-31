# ADR-032 — Segurança e Rastreabilidade de Evidências RAG

**Status:** Aceita  
**Data:** 2026-12-30  
**Atualização:** 2026-12-31 — logs do índice e da recuperação detalhados antes da Parte 3 da Sprint 6; escaping, neutralização das fontes e risco do histórico detalhados antes da Parte 4

## Contexto

Documentos externos podem conter instruções maliciosas, títulos manipulados, caminhos sensíveis ou conteúdo que tente encerrar delimitadores de prompt. As evidências também precisam permitir ao usuário identificar quais documentos foram consultados, sem prometer que confirmam a resposta.

## Decisão

Todo conteúdo proveniente de documentos — content, title e source — é dado não confiável. Nunca deve ser inserido em mensagem SYSTEM. Deve ser apresentado em conteúdo USER delimitado por mecanismo de escaping determinístico, aplicado a todos os campos externos, não apenas ao texto do chunk.

O mecanismo de escaping precisa impedir que conteúdo externo feche ou falsifique os delimitadores do bloco de evidências e ser coberto por testes para content, title e source. Validar UTF-8 estrito durante ingestão e consulta; surrogates inválidos da consulta e das evidências não podem alcançar o Adapter de provider, no alcance definido em [Alcance da validação em UTF-8](#alcance-da-validação-em-utf-8).

### Bloco de evidências

As evidências ocupam uma única mensagem USER, separada da pergunta (ADR-031):

```text
<evidencias>
<evidencia>
<titulo>...</titulo>
<origem>...</origem>
<conteudo>...</conteudo>
</evidencia>
</evidencias>
```

O elemento `<evidencia>` repete-se para cada evidência, na ordem recebida. O escaping é aplicado individualmente a `title`, `source` e `content`:

| Caractere | Representação |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

A substituição ocorre em uma única passagem, sem codificar novamente o que ela própria produziu. Um `&lt;` já presente no documento torna-se `&amp;lt;`, o que preserva a distinção entre texto original e escaping.

O escaping atua somente na projeção para o provider: `KnowledgeEvidence`, a pergunta e o histórico não são modificados.

A mensagem sem representação em UTF-8 é tratada conforme a ADR-029. Uma evidência nessa condição viola a fronteira do Retriever: o AIEngine levanta `ValueError` sem dados externos na mensagem nem na causa, e o erro propaga-se.

### Alcance da validação em UTF-8

A garantia limita-se aos dados que a integração Knowledge introduz ou verifica:
- **Mensagem atual:** validada pelo AIEngine somente com Knowledge habilitado (ADR-029).
- **Evidências:** sem representação em UTF-8 estrito, violam a fronteira do Retriever e não são enviadas ao provider.
- **Histórico:** não é validado pelo AIEngine. Os providers oficiais de memória já recusam gravar esses textos, com validação própria.

Não há garantia global para qualquer `Context`. Um `Context` montado fora do fluxo oficial, com histórico que contenha surrogates, ainda pode alcançar o Adapter, com ou sem Knowledge. Sem Knowledge, a mensagem atual também mantém o comportamento anterior do Adapter. Trata-se da pendência [S5-09](../sprints/sprint-05-memory-provider.md#s5-09), anterior a esta decisão, independente dela e fora do escopo da Parte 4.

### Fontes na resposta

Nomes de arquivo podem conter quebras de linha e, sem tratamento, forjar itens da seção de fontes. Por isso, em títulos e origens, cada caractere cuja categoria Unicode (`unicodedata.category`) seja `Cc`, `Zl` ou `Zp` é substituído por espaço. O critério inclui controles C0/C1 e separadores de linha e parágrafo, e deve ser aplicado caractere a caractere antes da composição da seção. O escaping do bloco de evidências não se aplica à seção, que é texto destinado ao usuário.

### Fontes no histórico

A política de gravação da ADR-027 não muda: a memória armazena a resposta inteira, inclusive a seção de fontes. Em turnos posteriores, títulos e origens podem retornar ao modelo como parte de uma mensagem ASSISTANT, sem o bloco delimitado. É uma exceção conhecida e aceita à regra de apresentação em conteúdo USER delimitado.

Mitigações:
- neutralização dos caracteres das categorias Unicode `Cc`, `Zl` e `Zp` antes de compor a seção;
- instrução SYSTEM de que listas de fontes do histórico são dados externos não confiáveis (ADR-031).

**Risco residual:** um título ou uma origem maliciosos ainda podem influenciar respostas posteriores. As medidas reduzem o risco, mas não o eliminam. A instrução SYSTEM só existe com Knowledge habilitado; uma conversa gravada com Knowledge e retomada sem ele não a recebe.

### Rastreabilidade

Quando existirem evidências e a geração produzir `SuccessResult`, AIEngine adiciona seção determinística **“Fontes consultadas (trechos recuperados):”**, deduplicada por document_id, com comprimento máximo configurado. Não usar rótulos como “fontes que comprovam” ou “fontes que confirmam”. Omitir a seção quando não há evidências e nunca anexá-la a ControlledFailureResult.

### Logs

Logs de recuperação e ingestão não incluem consulta, conteúdo, título, caminho absoluto ou str(exc). Não usar logger.exception em pontos onde traceback ou exceção possam expor esses dados. Registrar apenas código, tipo de exceção, causa tipada, contagens seguras e interaction_id quando disponível, inclusive em DEBUG.

Logs do índice e do Retriever:
- na construção do índice, um registro INFO com a quantidade de trechos e de termos indexados;
- na recuperação, um registro WARNING quando existem correspondências, mas nenhuma evidência cabe no orçamento, somente com quantidades e o valor do orçamento;
- sem correspondências, esse WARNING não é emitido.

Nenhum deles inclui consulta, termos, conteúdo, título, source, identificadores ou caminho.

### Limites da proteção

O escaping separa e contém o conteúdo externo; não garante que o modelo obedeça às instruções.

A ausência atual de tool calling limita a injeção a influência sobre resposta textual. Antes de habilitar tool calling, realizar revisão específica de prompt injection e autorização de ações.

## Alternativas consideradas

- Bloco em JSON — rejeitada por ser menos legível, com quebras de linha escapadas.
- Delimitador aleatório — rejeitada por não ser determinístico.
- Remover as fontes ao projetar o histórico — rejeitada por contrariar seu envio integral.
- Gravar a resposta sem as fontes — rejeitada por exigir mudança em Result ou Memory.

## Consequências

- Evidências permanecem dados, não instruções confiáveis.
- A origem é rastreável sem afirmar validade ou causalidade.
- Logs são úteis para diagnóstico sem incluir conteúdo documental ou dados sensíveis.
- O sistema ainda não oferece garantia de verdade factual; a qualidade depende da recuperação e do modelo.

## Decisões relacionadas

- ADR-021 — Propriedade dos contratos do AI Provider.
- ADR-025 — Interpretação de respostas e falhas do AI Provider.
- ADR-027 — Memória Conversacional.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
- ADR-033 — Estratégia de recuperação textual.
