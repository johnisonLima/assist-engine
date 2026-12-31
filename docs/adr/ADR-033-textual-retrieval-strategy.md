# ADR-033 — Estratégia de Recuperação Textual

**Status:** Aceita  
**Data:** 2026-12-31

## Contexto

O MVP de RAG usa busca local, textual e determinística, sem embeddings, serviços externos ou banco vetorial. A ADR-028 define o contrato de recuperação, e a ADR-030, o ciclo de vida do índice, os limites e o desempate. Falta definir como o texto vira termos, o que conta como correspondência e como medir relevância.

O critério de correspondência afeta diretamente a ADR-031: no modo STRICT_GROUNDED, somente um resultado vazio impede a chamada ao LLM. Se palavras muito comuns ou um único termo genérico bastassem, quase toda consulta encontraria evidências, inclusive uma saudação.

## Decisão

A busca compara termos exatos após normalização. É lexical, não semântica: não interpreta o significado da consulta nem do documento. A estratégia pertence a `infrastructure/knowledge/` e não é exposta pelo contrato do Core.

### Normalização

A mesma transformação é aplicada aos documentos e às consultas:
- ignorar diferenças entre maiúsculas e minúsculas;
- ignorar acentos: decompor o texto em Unicode NFKD e remover as marcas de combinação;
- extrair como termos as sequências de letras e dígitos; qualquer outro caractere, inclusive hífen e sublinhado, separa termos;
- não aplicar stemming, lematização nem expansão de sinônimos.

A normalização serve somente à comparação. O conteúdo das evidências é devolvido como foi ingerido.

### Palavras comuns

Uma lista fixa de palavras é removida dos termos. Ela é interna ao código e não é configurável no MVP. Sem ela, palavras como “o”, “que” e “de” satisfariam a correspondência mínima em quase todo trecho.

A lista abrange artigos, preposições, pronomes, conjunções, verbos auxiliares e poucos verbos de pedido. Os verbos de pedido estão incluídos porque aparecem na formulação da pergunta, não em seu assunto: em “Como funciona o reembolso?”, somente “reembolso” identifica o que se procura. Saudações não estão incluídas, pois isso se aproximaria do classificador heurístico rejeitado na ADR-031.

Lista completa, na forma normalizada, sem acentos. Cada palavra aparece uma única vez, na primeira categoria aplicável:

| Categoria | Palavras |
|---|---|
| Artigos | a, as, o, os, um, uma, umas, uns |
| Preposições | ante, apos, ate, com, contra, de, desde, durante, em, entre, para, perante, por, pra, sem, sob, sobre |
| Contrações | ao, aos, da, daquela, daquelas, daquele, daqueles, daquilo, das, dela, delas, dele, deles, dessa, dessas, desse, desses, desta, destas, deste, destes, disso, disto, do, dos, na, naquela, naquelas, naquele, naqueles, naquilo, nas, nela, nelas, nele, neles, nessa, nessas, nesse, nesses, nesta, nestas, neste, nestes, nisso, nisto, no, nos, num, numa, pela, pelas, pelo, pelos |
| Pronomes pessoais | comigo, conosco, consigo, ela, elas, ele, eles, eu, lhe, lhes, me, mim, se, si, te, tu, voce, voces, vos |
| Pronomes possessivos | meu, meus, minha, minhas, nossa, nossas, nosso, nossos, seu, seus, sua, suas, teu, teus, tua, tuas |
| Pronomes demonstrativos | aquela, aquelas, aquele, aqueles, aquilo, essa, essas, esse, esses, esta, estas, este, estes, isso, isto |
| Pronomes relativos, interrogativos e indefinidos | algo, alguem, algum, alguma, algumas, alguns, cada, como, cuja, cujas, cujo, cujos, nada, nenhum, nenhuma, ninguem, onde, outra, outras, outro, outros, quais, quaisquer, qual, qualquer, quando, quanta, quantas, quanto, quantos, que, quem, toda, todas, todo, todos, tudo |
| Conjunções | contudo, e, embora, enquanto, entretanto, mas, nem, ou, pois, porem, porque, portanto, todavia |
| Verbos auxiliares: ser e estar | era, eram, estamos, estando, estao, estar, estava, estavam, esteja, estejam, esteve, estive, estiver, estiverem, estou, foi, for, foram, forem, sao, seja, sejam, sendo, ser, sera, serao, seria, seriam, sido, somos, sou |
| Verbos auxiliares: ter e haver | ha, haja, haver, havera, havia, houve, houver, tem, temos, tendo, tenha, tenham, tenho, ter, tera, terao, teria, teriam, teve, tido, tinha, tinham, tiver, tiveram, tiverem |
| Verbos auxiliares: ir, poder e dever | deva, devam, deve, devem, devemos, deveria, deveriam, devo, ir, pode, podem, podemos, poderia, poderiam, podia, possa, possam, posso, puder, puderem, vai, vamos, vao, vou |
| Verbos de pedido | explica, explicar, explique, funciona, funcionam, funcionar, gostaria, gostariamos, precisa, precisam, precisamos, precisar, preciso, quer, querem, queremos, queria, quero, sabe, saber, sei |

Esta tabela é a fonte normativa da lista; mudá-la exige atualizar esta ADR. Algumas formas ficaram de fora por coincidirem com assuntos prováveis: “estado”, “poder” e “dever”, que também são substantivos, e “ti”, igual à sigla TI.

### Correspondência mínima

Seja `n` a quantidade de termos distintos da consulta, após a normalização e a remoção das palavras comuns. Um trecho corresponde quando contém ao menos `min(2, n)` desses termos.

- Todos os termos distintos contam em `n`, mesmo os que não existem na base. Caso contrário, “Bom dia” voltaria a exigir um só termo quando “bom” não aparecesse nos documentos.
- Termos repetidos na consulta contam uma única vez.
- Os termos precisam estar no mesmo trecho.
- Com `n = 0`, não há correspondência.

Exemplos, com os trechos “O prazo de reembolso é de 30 dias” (T1) e “O atendimento funciona durante o dia” (T2):

| Consulta | Termos | Mínimo | Correspondência |
|---|---|---|---|
| Bom dia | bom, dia | 2 | Nenhuma |
| Reembolso? | reembolso | 1 | T1 |
| Qual o prazo de reembolso? | prazo, reembolso | 2 | T1 |
| Como funciona o reembolso? | reembolso | 1 | T1 |
| Comprei um produto com defeito, qual o prazo de reembolso? | comprei, produto, defeito, prazo, reembolso | 2 | T1 |
| O que é isso? | nenhum | — | Nenhuma |

### Relevância e ordenação

Os trechos correspondentes são ordenados por:
1. maior quantidade de termos distintos da consulta encontrados no trecho;
2. maior quantidade de ocorrências desses termos no trecho;
3. desempate da ADR-030.

Os dois primeiros critérios são contagens inteiras, sem ponto flutuante nem dependência do restante da base. A aplicação de `limit` e `max_content_length` segue a ADR-030.

### Campo pesquisado

Somente `KnowledgeEvidence.content` é pesquisado. `title` e `source` não são: como derivam do arquivo, fariam todos os trechos de um documento corresponderem.

## Alternativas consideradas

- Trecho exato da frase — rejeitada por exigir que o usuário repita o texto do documento.
- Um único termo como correspondência mínima — rejeitada por aceitar trechos irrelevantes, como o que contém só “dia” para “Bom dia”.
- Proporção mínima dos termos — rejeitada: metade não resolve consultas de dois termos, e proporções maiores eliminam bons trechos em perguntas longas.
- Um único termo com filtro de raridade — rejeitada por exigir um limiar e fazer o resultado variar com a base.
- Soma de ocorrências como critério principal — rejeitada porque um termo repetido superaria um trecho com todos os termos.
- TF-IDF ou BM25 — adiada; melhora a ordenação em bases grandes, mas usa ponto flutuante e parâmetros e torna a ordem menos explicável.
- SQLite FTS5 — rejeitada por depender da compilação do SQLite e exigir a neutralização de sua sintaxe de consulta.
- Stemming — adiada por exigir dependência ou regras próprias, com erros difíceis de prever.
- Lista de palavras comuns configurável — rejeitada no MVP por falta de necessidade demonstrada.

## Consequências

- A mesma base e a mesma consulta produzem sempre a mesma ordem, explicável por contagens.
- Há menos evidências irrelevantes e, em troca, mais resultados vazios quando a pergunta e o documento usam palavras diferentes.
- A estratégia pode ser substituída sem mudar o contrato do Core.

### Limitações conhecidas

- Sinônimos não são encontrados. Plurais e conjugações são termos diferentes: “prazos de reembolso” não encontra T1.
- A correspondência pode ser semanticamente fraca, e os termos podem estar em pontos distantes e sem relação dentro do trecho.
- Uma consulta com um só termo pesquisável aceita qualquer trecho que o contenha.
- Termos divididos entre dois trechos não se somam.
- Ignorar acentos confunde palavras distintas, como “avó” e “avô”.
- Siglas iguais a palavras comuns, como DAS, não são pesquisáveis.
- Advérbios, como “não”, “já” e “mais”, não estão na lista e contam como termos.
- A lista cobre somente o português. Idiomas sem espaços entre palavras não são bem atendidos.

## Decisões relacionadas

- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-030 — Ingestão e ciclo de vida do índice Knowledge.
- ADR-031 — Política de evidências e ausência de resultados.
- ADR-032 — Segurança e rastreabilidade de evidências RAG.
