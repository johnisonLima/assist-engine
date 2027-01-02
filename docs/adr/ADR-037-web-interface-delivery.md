# ADR-037 — Entrega da Interface Web

**Status:** Aceita  
**Data:** 2027-01-01

As decisões foram aprovadas antes da implementação. Esta ADR não informa o que já foi implementado.

## Contexto

A Sprint 10 pergunta se o Assist Engine consegue ser utilizado por uma interface web. Hoje, os canais de entrada são a API HTTP da [ADR-035](ADR-035-http-api-boundary-and-contracts.md) e a CLI da [ADR-036](ADR-036-cli-boundary-and-contracts.md).

O Adapter HTTP existe desde a Sprint 8. Ele usa FastAPI, atende somente em `127.0.0.1`, não tem autenticação e expõe `POST /v1/chat`, que recebe `message` e `conversation_id` e devolve `id` e `content`. Um navegador já consegue consumir esse contrato; falta entregar a ele uma página.

Esta ADR aplica as decisões abaixo e não altera nenhuma delas.

| Origem | Regra aplicada |
|---|---|
| ADR-002 | O Core não conhece HTTP nem apresentação visual. |
| ADR-003 | O FastAPI fica restrito à camada de entrada e não contém regra de negócio nem orquestração. |
| ADR-014 | O Adapter não valida nem persiste continuidade. |
| ADR-023 | Quem recebe `Response` não conhece as variantes de `Result`. |
| ADR-027 | A memória conversacional pertence ao Core e a seus Providers, não ao canal. |
| ADR-035 | O contrato de `POST /v1/chat`, seus status e seu envelope de erros são a única entrada HTTP do chat. A identidade da conversa vem do cliente. |
| ADR-036 | Os canais são independentes. A CLI não é afetada pela interface web. |

## Problema

As decisões existentes não respondem a cinco questões:

- **Papel da interface:** o planejamento da Sprint prevê um "Adapter Web", mas o Adapter HTTP já traduz e encaminha as mensagens. Um segundo adapter de chat duplicaria essa responsabilidade.
- **Hospedagem:** a ADR-035 descreve somente a API. CORS está fora do seu escopo, e uma página servida por outra origem não conseguiria ler as respostas.
- **Continuidade:** a API aceita um `conversation_id`, mas não devolve o histórico. É preciso definir por quanto tempo a identidade vale na página.
- **Conteúdo não confiável:** a resposta pode conter texto do modelo ou de documentos. Interpretado como HTML, ele poderia executar código na página.
- **Exposição:** a interface facilita o uso de uma API sem autenticação e pode sugerir que ela está pronta para outros usuários.

## Decisão

### D1 — Responsabilidade da interface

A interface web é um cliente do Adapter HTTP existente e conversa com o sistema exclusivamente por `POST /v1/chat`.

Não haverá outro adapter de chat nem acesso direto ao Orchestrator, à Application Layer ou a qualquer mecanismo interno.

### D2 — Hospedagem

A interface é servida pela mesma aplicação FastAPI que atende à API, por três rotas `GET` explícitas:

| Rota | Conteúdo |
|---|---|
| `/` | Página |
| `/static/app.js` | Comportamento |
| `/static/styles.css` | Apresentação visual |

Somente esses arquivos são entregues. Nenhum caminho recebido na requisição é convertido em caminho do sistema de arquivos. Os demais caminhos continuam recebendo 404, e os métodos não permitidos, 405 com `Allow`, no envelope da ADR-035.

As rotas da interface não fazem parte do contrato versionado da API.

### D3 — Separação arquitetural

A interface e sua entrega ficam restritas à infraestrutura HTTP, em `system/src/infrastructure/http/`. Core, Application Layer e Composition Root não recebem responsabilidades de apresentação visual.

### D4 — Tecnologia

A interface usa HTML, CSS e JavaScript nativos. Nenhum framework, etapa de build ou dependência é introduzido nesta Sprint, e nenhum recurso é carregado de outra origem.

### D5 — Ciclo de vida da conversa

Cada carregamento da página inicia uma nova conversa, com um identificador gerado por `crypto.randomUUID()`. Ele é mantido somente em memória, enquanto a página estiver aberta, e enviado em todos os turnos.

O identificador não é gravado no navegador nem colocado na URL. Recarregar a página inicia outra conversa.

A interface não tenta recuperar um histórico que a API não disponibiliza. As mensagens exibidas não são reenviadas como contexto: a continuidade depende da memória configurada no servidor.

### D6 — Apresentação e segurança do conteúdo

Todo conteúdo recebido da API é apresentado como texto. `innerHTML` e mecanismos equivalentes, que interpretam texto como HTML, não são usados para esse conteúdo.

As respostas das três rotas de D2 incluem:

| Cabeçalho | Política |
|---|---|
| `Content-Security-Policy` | Nega tudo por padrão (`default-src 'none'`). Permite scripts, estilos e conexões somente da própria origem (`script-src`, `style-src` e `connect-src` com `'self'`). Nega `base-uri`, `form-action` e `frame-ancestors`, que `default-src` não cobre. |
| `X-Content-Type-Options` | `nosniff` |

A política não admite scripts nem estilos embutidos na página. Ela é uma segunda barreira e não substitui a apresentação como texto.

A proteção pertence à apresentação. Ela não modifica `Response`, a memória nem o conteúdo devolvido pela API.

### D7 — Tratamento de erros

A interface respeita os status e o envelope da ADR-035:

- **Status 200:** `content` é apresentado como resposta, inclusive o de uma falha controlada. A interface não tenta identificá-la, nem pelo texto.
- **Status de erro:** é apresentado como falha, distinta das respostas do assistente.
- **Falha de rede ou resposta fora do contrato:** é apresentada com uma mensagem genérica.

Detalhes técnicos, como exceções do navegador ou o corpo de uma resposta inesperada, não são apresentados.

### D8 — Limites de exposição

A aplicação continua atendendo somente a própria máquina. A interface não está pronta para exposição pública nem em rede, e sua entrega não altera a restrição da ADR-035.

O atendimento exclusivo em loopback **não elimina** o risco de DNS rebinding, descrito em [Riscos e limitações](#dns-rebinding-e-cabeçalho-host). Esta ADR registra o risco e não decide sua correção.

### D9 — Integridade do contrato existente

O contrato de `POST /v1/chat` é preservado: entrada, saída, limites, status e envelope de erros. Os contratos do Core não mudam, e nenhum contrato de domínio é criado.

### D10 — Distribuição dos arquivos estáticos

Os arquivos da interface fazem parte do pacote distribuído e precisam estar presentes em uma instalação não editável.

A configuração de empacotamento deve declará-los, porque a atual não os inclui. A suíte deve verificar o conteúdo do wheel também para esses arquivos, sem reduzir a verificação existente dos módulos Python.

## Alternativas consideradas

### 1. Novo adapter Web sobre `IChatService`

**Não adotada.** Seguiria o modelo da CLI, mas o navegador só alcança o servidor por HTTP. O novo adapter repetiria validação, limites, tempo máximo e tratamento de erros que a ADR-035 já define, e os dois contratos poderiam divergir.

### 2. Interface em outro servidor ou origem

**Não adotada.** Separaria a implantação da interface e da API, mas exigiria CORS, que ampliaria quem pode ler as respostas de uma API sem autenticação, além de um segundo processo.

### 3. Diretório estático montado em `/`

**Não adotada.** Dispensaria uma rota por arquivo, mas altera o comportamento existente. Em uma verificação durante o planejamento, `GET /v1/chat` passou de 405 para 404, e `POST` em uma rota inexistente, de 404 para 405.

### 4. Diretório estático montado em `/static`

**Não adotada.** Preserva as rotas da API e seria mais prática com muitos arquivos. Porém, na versão mínima aceita do FastAPI, 0.162.5, a resposta 405 saiu sem o cabeçalho `Allow` que a ADR-035 exige. Para três arquivos conhecidos, rotas explícitas também evitam a resolução de caminhos recebidos.

### 5. Framework frontend

**Não adotada.** Facilitaria uma interface com muitas telas e estados. Esta tem uma tela e uma operação, e o framework acrescentaria dependências, build e um segundo ecossistema para manter.

### 6. Guardar o `conversation_id` no navegador

**Não adotada.** Permitiria continuar após uma recarga, mas a API não devolve o histórico: a página voltaria vazia enquanto o modelo ainda usaria os turnos anteriores. Como não há autenticação, o identificador também dá acesso à conversa, e gravá-lo ampliaria sua exposição.

### 7. Apresentar as respostas com formatação em HTML ou Markdown

**Não adotada.** Melhoraria a leitura de listas e código, mas exigiria converter e sanitizar conteúdo não confiável, com código próprio ou uma dependência.

## Justificativa

O contrato HTTP já oferece o que uma conversa exige. Tratar a interface como cliente responde à pergunta da Sprint sem abrir um segundo caminho até o Core e mantém a API e a interface sob as mesmas validações.

A origem única elimina a necessidade de CORS, e as rotas explícitas preservam os comportamentos que a ADR-035 fixou, o que as alternativas de montagem não garantem.

A conversa por carregamento mantém a tela e o contexto do modelo coerentes sem um contrato novo de histórico. É o mesmo critério da [ADR-036, D5](ADR-036-cli-boundary-and-contracts.md#d5--gerenciamento-da-conversa), em que cada sessão tem uma identidade.

## Consequências

### Positivas

- O motor passa a poder ser utilizado por um navegador sem alteração no Core, na Application Layer ou na composição.
- A API e a interface compartilham processo, origem, configuração e ciclo de vida.
- O conteúdo de uma resposta não é executado pela página.
- Nenhuma dependência é acrescentada, e a instalação não exige ferramentas de frontend.
- Os clientes atuais da API não são afetados.

### Negativas

- A interface e a API são implantadas juntas e não podem evoluir em servidores separados sem nova decisão.
- Cada novo arquivo estático exige uma rota e sua inclusão no pacote.
- Recarregar ou fechar a página encerra a conversa para o usuário. Com a memória habilitada, os registros permanecem no banco sem uso pela interface.
- As respostas aparecem sem formatação, inclusive quando o modelo usa Markdown.
- Quem instala `[api]` recebe a interface, mesmo que use somente a API.

## Riscos e limitações

### DNS rebinding e cabeçalho `Host`

A aplicação não valida o cabeçalho `Host`. Em uma verificação durante o planejamento, `POST /v1/chat` com um `Host` externo recebeu status 200.

Um site malicioso aberto no navegador do usuário pode fazer seu próprio domínio passar a apontar para `127.0.0.1`. O navegador trata as requisições como da mesma origem do site, e a ausência de CORS deixa de protegê-las. O atendimento em loopback não impede o ataque, porque a conexão parte da própria máquina. A `Content-Security-Policy` de D6 também não, porque se aplica à página da interface, e não à do atacante.

O site poderia enviar mensagens e ler as respostas, com consumo de créditos do provider, acesso ao conteúdo da base documental e acesso às conversas cujo identificador conhecesse. Os identificadores gerados pela interface ficam na memória de outra origem, fora do alcance dele.

O risco existe desde a Sprint 8 e não é criado pela interface, mas não estava registrado. Ele permanece aberto. A correção altera o comportamento da API e exige decisão própria.

### Demais riscos e limitações

- **Ausência de autenticação:** qualquer processo ou usuário da máquina que alcance a porta pode usar a interface e a API.
- **Contexto seguro:** `crypto.randomUUID()` só está disponível em contextos seguros. O loopback se enquadra; um endereço de rede por HTTP, não. A interface não funcionaria nessa condição, coerente com D8.
- **Falhas controladas:** o usuário só as distingue de uma resposta pelo texto, como na CLI.
- **Memória não informada:** a API não indica se a memória está configurada. Sem ela, a página parece ter continuidade, mas cada turno é processado isoladamente. A forma de avisar o usuário não é decidida aqui.
- **Duplicação de turno:** após um 504, um 500 ou uma falha de rede, o turno pode já ter sido gravado, e reenviar a mensagem pode duplicá-lo ([S5-07](../sprints/sprint-05-memory-provider.md#s5-07) e [S5-08](../sprints/sprint-05-memory-provider.md#s5-08)). A desconexão do navegador não cancela o processamento ([A8-02](../reports/sprint-8/audit-findings-tracking.md#a8-02)).
- **Concorrência:** a ordem entre requisições simultâneas da mesma conversa continua sem garantia (ADR-024).
- **Espera:** sem streaming, a resposta aparece somente completa, em até 60 segundos ou pouco mais, conforme a ADR-035.

## Impactos arquiteturais

| Componente | Impacto |
|---|---|
| Core, Application Layer e Composition Root | Nenhum |
| Adapter HTTP | Passa a entregar também os arquivos da interface. A rota do chat não muda. |
| Interface web | Novo cliente do contrato HTTP. Mantém o identificador da conversa e apresenta respostas e falhas. Não classifica resultados nem armazena histórico. |
| CLI | Nenhum |
| Empacotamento | Passa a incluir arquivos que não são Python |

A direção das dependências não muda. A interface depende do contrato HTTP, e nenhum módulo Python depende dela além do que a entrega.

Ficam fora do escopo: autenticação, exposição em rede, CORS, streaming, recuperação de histórico, listagem de conversas e correção da validação de `Host`.

## Referências

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-003 — FastAPI como framework da aplicação](ADR-003-fastapi.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
- [ADR-035 — Fronteira HTTP e Contratos da API](ADR-035-http-api-boundary-and-contracts.md)
- [ADR-036 — Fronteira da CLI e Contratos](ADR-036-cli-boundary-and-contracts.md)
- [Adapter Layer](../architecture/04-components/03-adapter-layer.md)
- [Dependências do Adapter Layer](../architecture/04-components/12-dependencies/06-by-component/02-adapter-layer.md)
- [Planejamento da Sprint 10](../sprints/README.md#sprint-10--web)
