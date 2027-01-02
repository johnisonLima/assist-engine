# Assist Engine

> Um motor moderno para construção de assistentes inteligentes multicanal.

## Visão Geral

O Assist Engine nasceu como um projeto de estudos sobre arquiteturas modernas para assistentes virtuais baseados em Inteligência Artificial.

O objetivo não é desenvolver apenas um chatbot, mas construir um núcleo inteligente capaz de atender diferentes canais de comunicação utilizando a mesma lógica de processamento.

A arquitetura foi pensada para separar completamente o canal de comunicação da lógica de negócio, permitindo que um único mecanismo de atendimento funcione em aplicações Web, WhatsApp, Instagram, Telegram ou qualquer outro meio.

Hoje, ele pode ser usado pela [API HTTP](#api-http), pela [interface web](#interface-web) e pela [CLI](#cli). Os demais canais ainda não foram implementados.

---

## Objetivos

* Desenvolver uma arquitetura desacoplada para assistentes virtuais.
* Compreender o funcionamento interno de sistemas conversacionais modernos.
* Integrar Inteligência Artificial apenas quando necessário.
* Reduzir custos com consumo de tokens.
* Criar um núcleo reutilizável para diferentes projetos.
* Implementar memória de conversação.
* Utilizar ferramentas (Tools) para execução de ações.
* Implementar consultas em banco de dados.
* Integrar mecanismos de RAG (Retrieval-Augmented Generation).
* Permitir troca de provedores de IA sem alterações na aplicação.

---

## Filosofia

O Assist Engine parte de uma ideia simples:

> A IA não é o sistema.

Ela é apenas um dos componentes responsáveis por interpretar linguagem natural.

Todo o restante da aplicação continua sendo responsabilidade da engenharia de software.

---

## Princípios do Projeto

* Arquitetura modular
* Baixo acoplamento
* Alta coesão
* Independência de plataforma
* Independência do modelo de IA
* Facilidade para testes
* Facilidade para manutenção
* Escalabilidade
* Evolução incremental

---

## Arquitetura (Visão Inicial)

```text
                Canais

 WhatsApp | Instagram | Telegram | Web

                  │

             Adaptadores

                  │

             Assist Engine

        ┌─────────┼─────────┐
        │         │         │
      Core      Memory    Tools
        │
      Intents
        │
       Rules
        │
        AI
        │
  OpenAI | Claude | Gemini | Ollama

                  │

        Banco de Dados / APIs
```

---

## Tecnologias (planejamento inicial)

Esta lista registra a visão inicial, não decisões aprovadas. A persistência atual usa SQLite, tecnologia também definida para o primeiro Data Provider pela [ADR-034](docs/adr/ADR-034-data-access-boundary-and-provider-architecture.md).

Backend

* Python
* FastAPI

Banco de Dados

* PostgreSQL

ORM

* SQLAlchemy

Cache

* Redis

Modelos de IA

* OpenAI
* Claude
* Gemini
* Ollama

Vetores

* ChromaDB (inicialmente)

Containers

* Docker

Testes

* Pytest

---

## Roadmap

* [ ] Estruturar arquitetura do projeto
* [ ] Criar núcleo do Assist Engine
* [ ] Implementar adaptador Web
* [ ] Implementar memória de conversação
* [ ] Criar sistema de intenções
* [ ] Implementar sistema de ferramentas
* [ ] Criar integração com banco de dados
* [ ] Implementar RAG
* [ ] Integrar OpenAI
* [ ] Integrar modelos locais
* [ ] Criar adaptador WhatsApp
* [ ] Criar adaptador Telegram
* [ ] Criar adaptador Instagram

---

## Execução e testes

Requer Python 3.10 ou superior. A partir de `system/`, em um ambiente virtual:

```bash
pip install -e ".[dev]"
```

```bash
pytest
```

A suíte não exige credenciais nem chama serviços de IA. Somente o teste de empacotamento usa a rede, ou o cache do `pip`, para obter as dependências de build.

### Provider OpenAI

O Adapter OpenAI é configurado por variáveis de ambiente. As duas primeiras são obrigatórias:

| Variável | Descrição |
|---|---|
| `OPENAI_API_KEY` | Credencial da API. Nunca a registre no repositório. |
| `OPENAI_MODEL` | Modelo utilizado, disponível para a conta na API Chat Completions. |
| `OPENAI_BASE_URL` | Opcional. URL HTTPS de um proxy ou gateway, que receberá a credencial e as conversas. Ausente ou em branco, usa o endpoint oficial. |
| `OPENAI_ALLOW_INSECURE_BASE_URL` | Opcional. O valor `1` permite HTTP somente para `localhost`, `127.0.0.1` e `::1`, para testes locais. |

`OPENAI_BASE_URL` não pode conter credenciais, consulta (`?`), fragmento (`#`) nem espaços. Redirecionamentos não são seguidos. O SDK também lê `OPENAI_ORG_ID`, `OPENAI_PROJECT_ID` e `OPENAI_CUSTOM_HEADERS` do ambiente, sem validação da aplicação. A política completa está na [ADR-035](docs/adr/ADR-035-http-api-boundary-and-contracts.md#destino-das-chamadas-à-openai).

O fluxo completo com a OpenAI é executado por um teste opcional, que faz uma chamada real e pode gerar custo. Com as variáveis obrigatórias definidas no ambiente:

```bash
ASSIST_ENGINE_LIVE_TESTS=1 pytest -s tests/integration/test_ai_flow.py -k live
```

O teste usa um seletor de Executor simulado, que sempre escolhe o AI Engine.

### API HTTP

A API é uma dependência opcional, já incluída em `[dev]`. Para instalar somente o necessário à execução:

```bash
pip install -e ".[api]"
```

Com `OPENAI_API_KEY` e `OPENAI_MODEL` definidas no ambiente, a partir de `system/`:

```bash
python src/main.py
```

O servidor atende em `http://127.0.0.1:8000`; use `--port` para trocar a porta. A memória e a base documental são habilitadas pelas variáveis das seções seguintes. Sem nenhuma delas, a capacidade fica desabilitada; uma configuração incompleta ou inválida impede a inicialização.

```bash
curl http://127.0.0.1:8000/v1/chat -H "Content-Type: application/json" -d '{"message": "Olá, tudo bem?", "conversation_id": "conversation-123"}'
```

`conversation_id` é opcional e só tem efeito com a memória habilitada. A resposta contém `id` e `content`. Uma falha conhecida, como a indisponibilidade da OpenAI, também é respondida com status 200 e uma mensagem em `content`. Os demais erros usam um envelope com `code` e `message`; os status estão na [ADR-035](docs/adr/ADR-035-http-api-boundary-and-contracts.md#status-http).

Não envie chaves, tokens, dados pessoais ou conteúdo de conversas na URL: o log de acesso registra a query string completa.

Cada requisição é processada por até 60 segundos; depois disso, é cancelada e recebe o status 504. Se o cancelamento ocorrer durante a gravação da memória, o turno pode ter sido gravado, e repetir a mensagem pode duplicá-lo.

**A API não tem autenticação e não está pronta para exposição pública:** quem conhecer o identificador de uma conversa pode continuá-la. Por isso, ela só atende a própria máquina.

### Interface web

O mesmo comando da API entrega uma interface de conversa. Com o servidor iniciado, abra `http://127.0.0.1:8000/` no navegador.

Enter envia a mensagem, e Shift + Enter quebra a linha. Cada mensagem pode ter até 8.000 caracteres. Cada carregamento da página inicia uma nova conversa: recarregá-la limpa a tela, e não é possível continuar a anterior. O contexto entre as mensagens depende da memória, configurada pelas variáveis abaixo.

Depois de um erro de tempo máximo ou de conexão, a mensagem pode ter sido processada, e reenviá-la pode duplicá-la. As respostas aparecem como texto, sem formatação.

**A interface é somente para uso local**, com as mesmas restrições da API. Atender só a própria máquina não impede que um site malicioso aberto no navegador a alcance por DNS rebinding, porque a aplicação não valida o cabeçalho `Host`. Qualquer exposição em rede exige antes, no mínimo, essa validação e autenticação. Esse risco e as demais decisões estão na [ADR-037](docs/adr/ADR-037-web-interface-delivery.md).

### CLI

A CLI conversa com o Assist Engine pelo terminal, sem servidor e sem as dependências de `[api]`. Com o projeto instalado por `pip install -e .`, a partir de `system/`, e `OPENAI_API_KEY` e `OPENAI_MODEL` definidas no ambiente:

```bash
python -m infrastructure.cli
```

Ctrl+C ou Ctrl+D encerra a conversa. Cada mensagem pode ter até 10.000 caracteres. Não há tempo máximo por mensagem: Ctrl+C também interrompe uma espera longa.

A base documental e a memória usam as variáveis das seções seguintes. Sem a memória, a CLI avisa que cada mensagem é tratada isoladamente. Com ela, o contexto vale durante a sessão: cada execução inicia uma nova conversa, e não é possível continuar uma anterior.

| Variável | Descrição |
|---|---|
| `CLI_LOG_PATH` | Opcional. Arquivo dos registros técnicos, em um diretório existente. O padrão é `~/.local/state/assist-engine/cli.log`. |

Os registros não aparecem no terminal nem incluem as mensagens. O arquivo, e um já existente que seja indicado, fica acessível somente ao próprio usuário. As demais decisões e limitações estão na [ADR-036](docs/adr/ADR-036-cli-boundary-and-contracts.md).

### Memória conversacional

`compose_sqlite_memory`, em `src/composition_root.py`, lê a configuração da memória persistida em SQLite, sem valores padrão:

| Variável | Descrição |
|---|---|
| `MEMORY_DATABASE_PATH` | Arquivo do banco. É criado no primeiro uso, mas o diretório precisa existir. |
| `MEMORY_HISTORY_LIMIT` | Quantidade máxima de entradas recuperadas por execução; inteiro positivo. |

O resultado é fornecido a `compose_application` pelo argumento `memory`. Sem ele, a memória fica desabilitada. O histórico só é usado quando `Orchestrator.process` recebe um `ConversationId`: é recuperado antes da execução, e o turno é gravado depois que a resposta é construída, exceto quando ela informa uma falha controlada. O AI Engine envia os turnos recuperados ao modelo, seguidos da mensagem atual. Se a recuperação falhar, somente a mensagem atual é enviada.

Cada turno ocupa duas entradas: prefira um limite par, para que o histórico não comece por uma resposta sem a pergunta. O limite não considera o tamanho das mensagens: se o histórico exceder a capacidade do modelo, a conversa passa a receber falhas até que o limite seja reduzido. As mensagens são armazenadas em texto aberto, sem limpeza automática, e o arquivo é criado com as permissões padrão do sistema: use um diretório de acesso restrito, fora do repositório. As limitações conhecidas estão no [registro da Sprint 5](docs/sprints/sprint-05-memory-provider.md#pendências-técnicas-e-limitações-identificadas).

### Base documental (RAG)

`compose_knowledge`, em `src/composition_root.py`, lê documentos TXT e Markdown em UTF-8 e constrói o índice em memória, sem valores padrão:

| Variável | Descrição |
|---|---|
| `KNOWLEDGE_ROOT` | Pasta raiz dos documentos. |
| `KNOWLEDGE_CHUNK_SIZE` | Tamanho máximo de cada trecho, em caracteres; não pode exceder `KNOWLEDGE_MAX_CONTENT_LENGTH`. |
| `KNOWLEDGE_CHUNK_OVERLAP` | Sobreposição entre trechos, de 0 à metade de `KNOWLEDGE_CHUNK_SIZE`. |
| `KNOWLEDGE_RETRIEVAL_LIMIT` | Quantidade máxima de trechos por consulta. |
| `KNOWLEDGE_MAX_CONTENT_LENGTH` | Máximo de caracteres somados dos trechos por consulta. |
| `KNOWLEDGE_MAX_SOURCES_LENGTH` | Máximo de caracteres dos itens da lista de fontes. |
| `KNOWLEDGE_MODE` | `STRICT_GROUNDED` ou `CONVERSATIONAL_WITH_NOTICE`. |

O resultado é fornecido a `compose_ai_engine` pelo argumento `knowledge`. Sem ele, a recuperação documental fica desabilitada. Quando nenhum trecho é encontrado, `STRICT_GROUNDED` responde com um texto fixo, sem chamar o modelo, e `CONVERSATIONAL_WITH_NOTICE` gera a resposta e avisa que ela não foi fundamentada na base.

A leitura é suportada somente em Linux e ocorre uma única vez, na composição: alterações nos documentos exigem reiniciar a aplicação, e um documento inválido interrompe a inicialização. Os trechos recuperados são enviados ao provider de IA, e o título e a origem dos documentos aparecem nas respostas: não inclua na base conteúdo que os usuários não possam ver.

### Composição com Tools

`compose_application`, em `src/composition_root.py`, monta o fluxo principal a partir das Tools, dos `CapabilityBinding`, dos reconhecedores de capacidade e do Executor de fallback fornecidos. Uma configuração inválida, como um destino que referencia uma Tool não registrada, é recusada durante a composição. Há exemplos completos em `tests/integration/test_tool_flow.py`.

`compose_order_lookup` compõe a consulta de pedido, caso de referência do acesso a dados, sobre o Provider informado: `SQLiteOrderRepository`, que exige um banco existente, ou `InMemoryOrderRepository`. Não há variáveis de ambiente para essa consulta. O uso está no [relatório da Parte 6 da Sprint 7](docs/reports/sprint-7/part-6-implementation-report.md#5-composição), e o esquema do banco, no [relatório da Parte 5](docs/reports/sprint-7/part-5-implementation-report.md#2-esquema-esperado).

---

## Documentação do projeto

- [Estado atual, implementação e pendências](docs/project-status.md)
- [Decisões arquiteturais (ADRs)](docs/adr/README.md)
- [Visão e documentação da arquitetura](docs/architecture/01-vision.md)
- [Planejamento e registros das Sprints](docs/sprints/README.md)

As seções de arquitetura e roadmap apresentadas acima são uma visão inicial do projeto. Para distinguir decisões aprovadas, planejamento e funcionalidades implementadas, consulte o status do projeto e os documentos vinculados.

---

## Objetivo Final

Ao final do projeto, o Assist Engine deverá ser capaz de atuar como uma plataforma completa para desenvolvimento de assistentes inteligentes, permitindo que novos canais de comunicação, modelos de IA e funcionalidades sejam adicionados sem modificar seu núcleo principal.
