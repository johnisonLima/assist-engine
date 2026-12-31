# ADR-030 — Ingestão e Ciclo de Vida do Índice Knowledge

**Status:** Aceita  
**Data:** 2026-12-30  
**Atualização:** 2026-12-31 — regras de ingestão e chunking detalhadas antes da Parte 2 da Sprint 6

## Contexto

O MVP precisa construir uma base documental local, previsível e testável, sem introduzir serviço externo, atualização em runtime ou infraestrutura vetorial. O índice deve estar pronto antes de receber interações e permanecer estável durante seu uso.

## Decisão

A ingestão pertence a `infrastructure/knowledge/`. O MVP aceita somente arquivos TXT e Markdown, lidos com UTF-8 estrito. A construção do índice ocorre sincronamente durante o bootstrap e falha integralmente quando qualquer documento é inválido.

Regras de ingestão:
- diretório documental deve ser configurado explicitamente;
- aceitar somente extensões .txt e .md, sem diferenciar maiúsculas; arquivos com outras extensões são ignorados, e somente sua contagem é registrada;
- percorrer todas as subpastas reais abaixo da raiz; itens cujo nome começa por `.` são ignorados, inclusive antes da verificação de links;
- rejeitar todo link simbólico não oculto abaixo da raiz, qualquer que seja seu destino, inclusive o criado entre a descoberta e a abertura; a própria raiz pode ser um link;
- rejeitar item com extensão aceita que não seja arquivo regular;
- remover o BOM inicial e converter `CRLF` e `CR` em `LF`, sem outra alteração no conteúdo;
- rejeitar UTF-8 inválido, caractere NUL, arquivo vazio ou só com espaços, nome sem representação em UTF-8 e document_id duplicado;
- falha parcial aborta o bootstrap; não ignorar silenciosamente arquivos inválidos nem falhas de listagem;
- base com zero documentos é configuração inválida quando Knowledge estiver habilitado.

A abertura é feita por descritores, a partir da raiz e sem seguir links, para que uma troca concorrente por link não leve a leitura para fora da base.

A ingestão é suportada somente em Linux, único sistema em que essa proteção foi verificada. Os sistemas aprovados formam uma lista explícita, consultada antes de qualquer acesso a arquivos; os demais são recusados com erro, sem fallback. O macOS só pode ser incluído depois de a suíte de ingestão ser executada nele. O Windows exige outra solução técnica e nova decisão.

Falhas conhecidas de ingestão são representadas por `KnowledgeIngestionError`, da infraestrutura, com motivo sanitizado e, quando houver, caminho relativo à raiz, escapado. A mensagem não contém conteúdo documental nem caminho absoluto, e a exceção original não é preservada como causa nem como contexto. O caminho não é registrado nos logs da ingestão. Erros inesperados se propagam sem conversão.

O resultado da ingestão é uma tupla de `KnowledgeEvidence`, sem modelo próprio para chunks.

O índice publicado é imutável durante o atendimento. A leitura pode ser concorrente sem lock sobre estruturas imutáveis em memória. A execução de cada interação continua sequencial, conforme ADR-024.

Identidade:
- document_id deriva do caminho relativo canônico, normalizado com separador POSIX, em Unicode NFC e sem segmentos `..`;
- title é o nome do arquivo sem extensão, e source é igual a document_id; ambos são dados não confiáveis (ADR-032);
- chunk_id é `f"{document_id}#{position}"`;
- a estabilidade garantida vale para o snapshot e reinicializações sem alteração dos arquivos;
- hash/versionamento e identidade resistente a edição ficam adiados até atualização em runtime.

Chunking e limites:
- chunk_size, overlap, limit e max_content_length são configuração explícita e validados;
- não há valores padrão no código; chunk_size 1000 e overlap 100 são apenas sugestões;
- chunk_size é o máximo de `len(content)` de cada chunk e deve ser positivo; valores inteiros rejeitam bool;
- overlap é um máximo, entre 0 e `chunk_size // 2`; o efetivo pode ser menor, para evitar que um chunk comece no meio de uma palavra;
- chunk_size <= max_content_length;
- o corte ocorre na segunda metade da janela, na última quebra de parágrafo; na falta dela, na última quebra de linha, depois no último espaço e, por fim, no limite;
- as janelas cobrem o texto sem lacunas; as compostas só por espaços são descartadas, de modo que todo caractere não branco permanece em ao menos um chunk;
- position é contígua a partir de zero em cada documento e atribuída após o descarte;
- Retriever descarta chunks inteiros que ultrapassem o orçamento restante;
- max_content_length conta somente caracteres em evidence.content;
- ordenação de empate: (document_id, position, chunk_id).

## Alternativas consideradas

- Ingestão dinâmica durante requisição — rejeitada por latência e mutabilidade do índice.
- Ignorar arquivos inválidos — rejeitada por produzir índice parcial não evidente.
- Base vazia como RAG habilitado — rejeitada por ocultar erro de configuração.
- Aceitar links simbólicos com destino dentro da raiz — rejeitada; verificar o destino e abrir depois permite uma troca entre as duas operações.
- Fallback sem proteção em outros sistemas — rejeitada por reduzir a segurança de forma não evidente.
- Indexador no Core — rejeitado por não haver consumidor real no MVP.

## Consequências

- Falhas documentais são percebidas no bootstrap.
- O índice pode ser usado por múltiplas corrotinas sem mutação concorrente.
- Não há atualização ou remoção de documentos em runtime.
- A ingestão não funciona em macOS nem em Windows; o restante do projeto não é afetado.
- Hard links e pontos de montagem dentro da raiz não são detectados: quem pode escrever na raiz controla o que é ingerido.
- Mudanças no conteúdo podem mudar posições e chunk IDs; hash/versionamento permanece fora do escopo.

## Decisões relacionadas

- ADR-002 — Arquitetura Hexagonal.
- ADR-007 — Core agnóstico a domínios de negócio.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
- ADR-032 — Segurança e rastreabilidade de evidências RAG.
