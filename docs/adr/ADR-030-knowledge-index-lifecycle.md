# ADR-030 — Ingestão e Ciclo de Vida do Índice Knowledge

**Status:** Aceita  
**Data:** 2026-12-30

## Contexto

O MVP precisa construir uma base documental local, previsível e testável, sem introduzir serviço externo, atualização em runtime ou infraestrutura vetorial. O índice deve estar pronto antes de receber interações e permanecer estável durante seu uso.

## Decisão

A ingestão pertence a `infrastructure/knowledge/`. O MVP aceita somente arquivos TXT e Markdown, lidos com UTF-8 estrito. A construção do índice ocorre sincronamente durante o bootstrap e falha integralmente quando qualquer documento é inválido.

Regras de ingestão:
- diretório documental deve ser configurado explicitamente;
- aceitar somente extensões .txt e .md;
- validar caminho canônico dentro da raiz configurada;
- rejeitar path traversal e symlinks cujo destino escape da raiz;
- não percorrer diretórios não previstos;
- rejeitar arquivos vazios, conteúdo inválido e document_id duplicado;
- falha parcial aborta o bootstrap; não ignorar silenciosamente arquivos inválidos;
- base com zero documentos é configuração inválida quando Knowledge estiver habilitado.

O índice publicado é imutável durante o atendimento. A leitura pode ser concorrente sem lock sobre estruturas imutáveis em memória. A execução de cada interação continua sequencial, conforme ADR-024.

Identidade:
- document_id deriva do caminho relativo canônico, normalizado com separador POSIX e sem segmentos `..`;
- chunk_id é `f"{document_id}#{position}"`;
- a estabilidade garantida vale para o snapshot e reinicializações sem alteração dos arquivos;
- hash/versionamento e identidade resistente a edição ficam adiados até atualização em runtime.

Chunking e limites:
- chunk_size, overlap, limit e max_content_length são configuração explícita e validados;
- overlap deve ser não negativo; valores inteiros rejeitam bool;
- chunk_size <= max_content_length;
- parágrafos maiores são divididos deterministicamente sem perda de texto;
- Retriever descarta chunks inteiros que ultrapassem o orçamento restante;
- max_content_length conta somente caracteres em evidence.content;
- ordenação de empate: (document_id, position, chunk_id).

## Alternativas consideradas

- Ingestão dinâmica durante requisição — rejeitada por latência e mutabilidade do índice.
- Ignorar arquivos inválidos — rejeitada por produzir índice parcial não evidente.
- Base vazia como RAG habilitado — rejeitada por ocultar erro de configuração.
- Indexador no Core — rejeitado por não haver consumidor real no MVP.

## Consequências

- Falhas documentais são percebidas no bootstrap.
- O índice pode ser usado por múltiplas corrotinas sem mutação concorrente.
- Não há atualização ou remoção de documentos em runtime.
- Mudanças no conteúdo podem mudar posições e chunk IDs; hash/versionamento permanece fora do escopo.

## Decisões relacionadas

- ADR-002 — Arquitetura Hexagonal.
- ADR-007 — Core agnóstico a domínios de negócio.
- ADR-028 — Contrato e fronteira da capacidade Knowledge.
- ADR-029 — Integração de Knowledge no AIEngine.
