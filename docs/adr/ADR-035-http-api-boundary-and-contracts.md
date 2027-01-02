# ADR-035 — Fronteira HTTP e Contratos da API

**Status:** Aceita  
**Data:** 2027-01-01

As decisões iniciais foram aprovadas antes da implementação. Esta versão acrescenta as que foram tomadas durante a Sprint 8 e descreve o comportamento implementado. A API permanece sem autenticação e não está pronta para exposição pública.

## Contexto

A Sprint 8 pergunta se o Assist Engine consegue ser acessado externamente. No início dela, o fluxo da mensagem à resposta estava implementado, mas só era executado em testes, porque nenhum canal de entrada o acionava.

A ADR-003 escolheu o FastAPI para a camada de entrada, mas não definiu o que essa camada expõe: endpoint, contratos de entrada e saída, tratamento de erros, composição de produção e ciclo de vida dos recursos. As demais decisões também deixam questões em aberto na fronteira HTTP:

- `Response` não transporta a classificação de `Result`. Falta definir como uma falha controlada aparece em HTTP.
- O Core valida apenas que o conteúdo não esteja em branco. Texto sem representação em UTF-8, que pode chegar por JSON com o escape `\ud800`, causa exceção no Adapter OpenAI.
- As dependências do projeto não incluíam framework nem servidor HTTP, e quem usa o motor sem a API não precisa deles.
- O cliente assíncrono da OpenAI mantém conexões abertas, e nenhum componente o encerrava.
- Sem uma URL explícita, o SDK da OpenAI lê `OPENAI_BASE_URL` por conta própria e segue redirecionamentos. A credencial e as conversas poderiam ir a um destino que a aplicação nunca validou.

## Decisões anteriores preservadas

Esta ADR aplica as decisões abaixo ao HTTP e não altera nenhuma delas.

| Origem | Regra aplicada |
|---|---|
| ADR-002 | O HTTP é um adapter. O Core não conhece FastAPI, schemas nem status HTTP. |
| ADR-003 | O FastAPI recebe, valida, serializa e encaminha. Não contém regra de negócio nem orquestração. |
| ADR-014 | O Adapter não valida nem persiste continuidade. A Application Layer é a fronteira entre o Adapter e o Core. |
| ADR-022 | `ConversationId` é fornecido separadamente de `Request`. O Orchestrator coordena o fluxo. |
| ADR-023 | O Adapter recebe `Response` e não conhece as variantes de `Result`. |
| ADR-024 | O processamento é assíncrono e deve ser aguardado. Não há ordenação entre requisições simultâneas da mesma conversa. |

Seguem igualmente válidas as regras de [dependência do Adapter Layer](../architecture/04-components/12-dependencies/06-by-component/02-adapter-layer.md): o Adapter não depende do Orchestrator nem prepara `Request`. O endpoint aciona uma entrada da Application Layer, não o Orchestrator.

## Decisão

### Endpoint

A API expõe `POST /v1/chat`. O prefixo `/v1` identifica a versão do contrato HTTP. Health check não faz parte desta decisão. A documentação automática do framework fica desabilitada, porque também seria uma exposição pública.

### Contrato de entrada

- Campos não previstos no schema são rejeitados.
- Entradas inválidas são rejeitadas na fronteira, antes de chegar à Application Layer. Isso inclui strings vazias e texto com surrogates que não podem ser representados em UTF-8.
- Os campos são `message`, obrigatório, e `conversation_id`, opcional. A identidade da conversa vem do cliente, e sem ela a memória não é usada.
- Todo campo textual tem um limite máximo, e o corpo também. Os valores e suas justificativas estão em `infrastructure/http/schemas.py` e `request_body.py`.
- Valores não são convertidos entre tipos nem alterados: espaços, acentos e caracteres de controle são preservados.

A validação da fronteira não substitui as invariantes do Core, que permanecem inalteradas.

#### U+0000

O caractere U+0000 é aceito em `message` e `conversation_id` quando chega como o escape JSON `\u0000`. Ele é válido em JSON e em UTF-8, e os componentes o preservam: os schemas, o Core, os Memory Providers InMemory e SQLite e a resposta. No `conversation_id`, ele também distingue conversas. Recusá-lo restringiria o contrato sem um defeito que o justificasse.

O byte nulo sem escape é outro caso: o JSON não o permite, e o corpo recebe o status 400. A aceitação do caractere pela API real da OpenAI não foi verificada.

### Contrato de saída

A resposta de sucesso contém somente `id` e `content`, obtidos de `Response`. Nenhum campo indica a classificação do resultado.

### Status HTTP

| Situação | Status | Origem |
|---|---|---|
| `Response` produzida, inclusive a de uma falha controlada | 200 | Decisão nova, coerente com a ADR-023 |
| Corpo que não pode ser lido como JSON em UTF-8 | 400 | Decisão nova |
| Rota inexistente, ou método não permitido | 404, ou 405 com `Allow` | Semântica do HTTP |
| Corpo acima do limite | 413 | Decisão nova |
| Corpo ausente, ou JSON válido que não atende ao contrato | 422 | Decisão nova |
| Tempo máximo de processamento excedido | 504 | Decisão nova |
| Exceção inesperada | 500, com corpo genérico | Aplicação da regra de [exceções na fronteira externa](../architecture/09-core-execution-contracts.md#resultados-e-exceções) |

O status 200 informa que o motor produziu uma resposta, não que a solicitação foi atendida.

Todos os erros usam o mesmo envelope, com `code` e `message` derivados somente do tipo do erro. Ele nunca repete o valor recebido nem descreve a falha interna. A exceção são as requisições que o Uvicorn recusa antes de chegar à aplicação, como um cabeçalho HTTP inválido.

#### Corpo vazio

Um corpo de zero bytes recebe 422, e não 400. Não há conteúdo malformado a relatar: falta a entrada que o contrato exige, como em `{}` ou `null`, que recebem o mesmo status. O status 400 fica reservado a um conteúdo enviado que não é JSON, como `{`, bytes fora do UTF-8 ou um corpo somente com espaços.

### Composição de produção

| Capacidade | Produção |
|---|---|
| OpenAI | Obrigatória. Sem configuração válida, a aplicação não inicia. |
| Memória em SQLite | Opcional |
| Knowledge | Opcional |
| Consulta de pedido (`OrderLookup`) | Ausente. A limitação [S7-11](../sprints/sprint-07-data-provider.md#limitações-e-riscos) permanece aberta. |

Uma capacidade opcional fica desabilitada quando nenhuma de suas variáveis está preenchida. Uma configuração parcial é recusada, e a aplicação não inicia.

A Composition Root continua sendo o único ponto que conhece as implementações concretas.

### Destino das chamadas à OpenAI

A Composition Root lê a configuração, e `OpenAIProviderConfig` a valida antes que o Provider exista. O Provider sempre informa a URL ao SDK, que assim não consulta `OPENAI_BASE_URL`.

| `OPENAI_BASE_URL` | Resultado |
|---|---|
| Ausente, vazia ou somente com espaços | Endpoint oficial, `https://api.openai.com/v1` |
| HTTPS válida | Aceita, com qualquer host. Permite proxies e gateways. |
| HTTP para `localhost`, `127.0.0.1` ou `::1` | Aceita somente com `OPENAI_ALLOW_INSECURE_BASE_URL=1`; nenhum outro valor autoriza |
| HTTP para qualquer outro host | Recusada, mesmo com a autorização |

Também são recusados, em qualquer esquema:

- esquemas diferentes de HTTPS e HTTP, ou ausentes;
- credenciais embutidas (userinfo), ainda que vazias;
- fragmento e query string, porque o SDK acrescenta o caminho da operação ao fim da URL;
- espaços, inclusive nas bordas, e caracteres fora da RFC 3986: um domínio internacional precisa estar em punycode;
- host ou porta inválidos, inclusive a porta 0.

A recusa impede a inicialização, e a mensagem de erro não inclui a URL.

O cliente HTTP usa `follow_redirects=False`. Um redirecionamento não leva a credencial nem a conversa a outro destino e é tratado como falha conhecida do provider.

Os proxies de ambiente, como `HTTPS_PROXY`, **continuam em uso nas chamadas HTTPS**, em que só encaminham a conexão cifrada. Nas chamadas HTTP, restritas a loopback, eles são ignorados: um proxy receberia a credencial e a conversa em texto claro, fora da própria máquina.

#### Outras variáveis lidas pelo SDK

O SDK ainda lê `OPENAI_ORG_ID`, `OPENAI_PROJECT_ID` e `OPENAI_CUSTOM_HEADERS` diretamente do ambiente. A aplicação não as valida nem as bloqueia. As duas primeiras identificam a organização e o projeto. A terceira acrescenta cabeçalhos às chamadas e pode alterar os existentes:

- **`Authorization`** pode ser substituído ou esvaziado, e a credencial configurada deixa de ser enviada.
- **`Host`, `Content-Type`, `Content-Length`** e os cabeçalhos de organização também podem ser substituídos. Em um gateway compartilhado, outro `Host` pode levar a outro serviço.
- **Valores inválidos** não são detectados na inicialização. O servidor inicia, e a falha só aparece nas solicitações: com um caractere fora do ASCII, a resposta é 500; com um retorno de carro (CR), a chamada falha como indisponibilidade do provider.

A política de URL protege o destino da conexão e impede redirecionamentos, mas **não garante a integridade dos cabeçalhos herdados do ambiente**.

A herança é uma limitação conhecida e um risco de configuração do ambiente, que permanece sem correção. Explorá-la exige controlar o ambiente do processo, o que já dá acesso à credencial. Recomenda-se uma decisão futura entre não herdar `OPENAI_CUSTOM_HEADERS` e aceitar somente cabeçalhos explicitamente autorizados e validados na inicialização.

### Ciclo de vida

Os recursos assíncronos são encerrados no ciclo de vida da aplicação HTTP, e não a cada requisição. Na composição aprovada, isso se aplica ao cliente da OpenAI, encerrado pelo Provider que o criou. O Memory Provider SQLite abre e encerra a conexão a cada operação e não mantém recurso aberto.

### Tempo máximo

Cada requisição é processada por até 60 segundos, menos do que o SDK da OpenAI esperaria sozinho. Ao exceder o limite, o processamento é cancelado, e a resposta 504 só é enviada quando ele termina, para não deixar trabalho abandonado. Com o SQLite bloqueado, isso pode levar alguns segundos a mais.

O limite começa depois que o corpo foi recebido por inteiro e validado. **O recebimento do corpo não tem limite de tempo**, somente de tamanho. Um envio incompleto mantém a solicitação aguardando até que o cliente conclua ou desconecte. Em uma sondagem local, um envio interrompido continuava sem resposta após 4 segundos, quando a observação terminou, e outra requisição foi atendida nesse intervalo. É um risco conhecido, a avaliar antes de qualquer exposição pública: muitos envios incompletos podem ocupar conexões. Recomenda-se definir um limite de tempo coerente com o de tamanho.

A desconexão do cliente não cancela o processamento, que continua até terminar ou atingir o limite. Cancelar nesse momento ampliaria a [S5-07](../sprints/sprint-05-memory-provider.md#s5-07): a resposta pronta se perde, o turno pode ter sido gravado, e uma nova tentativa pode duplicá-lo. A questão permanece aberta.

### Registros

- A fronteira HTTP registra uma exceção inesperada uma única vez, pelo tipo e pela localização, sem sua mensagem, e não a repassa ao servidor.
- Uma falha em etapa do Pipeline já tem registro principal, e a fronteira não o repete. Esse registro, do Core, inclui o traceback **com a mensagem da exceção**, que pode conter dados da solicitação.
- Os access logs do Uvicorn permanecem habilitados e registram o endereço do cliente, o método, o caminho e a **query string completa**, sem sanitização.

A API não define parâmetros de query, mas um cliente pode enviá-los. Cabe a quem a utiliza não colocar na URL chaves, tokens, dados pessoais ou conteúdo de conversas. A mensagem e o identificador da conversa vão somente no corpo, que o access log não registra.

### Dependências

- FastAPI e Uvicorn formam a dependência opcional `[api]`. A instalação básica não os inclui.
- As versões aceitas devem permitir a instalação em todas as versões de Python suportadas pelo projeto.
- HTTPX só entra em `[dev]` se os testes HTTP precisarem dele. O cliente de testes do FastAPI usa `httpx2`, já declarado em `[dev]`; portanto, não há necessidade identificada.

## Alternativas consideradas

### 1. Mapear falhas controladas para status 4xx ou 5xx

**Não adotada.** Facilitaria a detecção de falhas pelo cliente, mas exigiria que o Adapter conhecesse as variantes de `Result`, ou que `Response` transportasse a classificação. As duas opções contrariam a ADR-023.

### 2. Incluir na resposta um indicador de falha ou o código do resultado

**Não adotada.** Tem o mesmo impedimento da alternativa anterior e tornaria códigos internos parte do contrato público.

### 3. Ignorar campos desconhecidos

**Não adotada.** É o comportamento padrão do framework e tolera clientes mais novos que o servidor, mas esconde erros de digitação e campos sem efeito. Como a rejeição é parte do contrato, aceitar um campo no futuro não quebra clientes existentes.

### 4. Deixar a validação de texto para o Core e os adapters

**Não adotada.** Uma entrada inválida do cliente apareceria como falha interna, e o resultado dependeria das capacidades habilitadas: a memória e o Knowledge já tratam texto sem UTF-8, mas o Adapter OpenAI levanta exceção.

### 5. FastAPI e Uvicorn como dependências obrigatórias

**Não adotada.** Imporia o canal HTTP a quem usa o motor por outro meio, contra a independência de canais.

### 6. Endpoint sem versão

**Não adotada.** Uma mudança incompatível exigiria quebrar clientes ou introduzir o versionamento depois da publicação.

### 7. Status 400 para o corpo vazio

**Não adotada.** Separaria o corpo ausente das demais entradas incompletas e exigiria um tratamento próprio, sem que o cliente corrigisse o erro de outra forma.

### 8. Desabilitar os access logs ou remover deles a query string

**Não adotada.** Os access logs são o único registro das requisições atendidas. Um filtro próprio protegeria um dado que o contrato não pede, e proxies e clientes ainda poderiam registrar a mesma URL.

## Justificativa

O contrato reflete o que o Core já garante. `Response` tem identificador e conteúdo, e a API expõe exatamente isso. Um contrato pequeno pode crescer sem quebrar clientes; um campo publicado dificilmente pode ser retirado.

Validar na fronteira atribui o erro a quem pode corrigi-lo e impede que dados impossíveis de processar consumam uma chamada ao provider.

Exigir a OpenAI na inicialização antecipa o erro de configuração. Sem ela, não há Executor para as solicitações sem intenção reconhecida, e a composição de produção não registra outra capacidade.

## Limites de responsabilidade

| Componente | Responsável por | Não responsável por |
|---|---|---|
| Adapter HTTP | Validar o formato da entrada, converter entre JSON e modelos internos, definir o status | Preparar `Request`, acionar o Orchestrator, interpretar `Result` |
| Application Layer | Receber a mensagem normalizada, preparar `Request`, fornecer `ConversationId` separadamente, devolver a saída preparada | Conhecer HTTP |
| Composition Root | Ler a configuração, construir e conectar os componentes | Tratar requisições |
| Adapter OpenAI | Validar o destino das chamadas e configurar o cliente HTTP | Ler o ambiente |
| Cliente da API | Não enviar dados sensíveis na URL | — |
| Ciclo de vida da aplicação HTTP | Iniciar a composição e encerrar os recursos | Conhecer o provider concreto |
| Core | Processar a solicitação | Conhecer schemas, status ou framework |

## Consequências

### Positivas

- O motor passa a ter um contrato de acesso externo sem alterar o Core.
- O Adapter permanece independente da classificação dos resultados.
- O framework pode ser substituído sem afetar o Core, e quem não usa a API não o instala.
- Erros de entrada são diferenciados de falhas internas.

### Custos e limitações

- O cliente não distingue, por programa, uma falha controlada de uma resposta bem-sucedida. Monitorar somente status HTTP não revela indisponibilidade do provider.
- A resposta não transporta continuidade. Um `NeedsInputResult` não pode ser retomado por esta API. Nenhum componente da composição aprovada o produz; registrar uma capacidade que o produza exige antes o fluxo das ADRs 014 e 020.
- O comportamento padrão do framework não atende a este contrato. Um campo de texto simples aceita surrogates e, quando a validação os rejeita, a resposta de erro padrão tenta repetir o valor recebido, não consegue codificá-lo e resulta em status 500. Por isso, a validação e as respostas de erro são próprias.
- Qualquer host HTTPS é aceito como destino da OpenAI. Quem controla o ambiente do processo escolhe quem recebe a credencial e as conversas.
- Os cabeçalhos das chamadas à OpenAI podem ser alterados pelo ambiente, sem validação.
- Um envio incompleto do corpo pode manter uma solicitação aguardando sem limite de tempo.
- O envio de dados sensíveis na query string os expõe no log, e a aplicação não impede isso.
- Acrescentar um campo à entrada exige atualizar o servidor antes dos clientes.

## Pontos adiados

- Cancelamento do processamento quando o cliente desconecta, que depende da S5-07.
- Validação ou bloqueio das demais variáveis que o SDK da OpenAI lê do ambiente, em especial `OPENAI_CUSTOM_HEADERS`.
- Limite de tempo para o recebimento do corpo.
- Forma de `ApplicationOutput`, mantida aberta pelas ADRs 014 e 020. A entrada da Application Layer é o contrato `IChatService`, que devolve `Response`.

## Fora do escopo

- Autenticação, autorização, limitação de taxa e CORS. Sem autenticação, quem conhecer o identificador de uma conversa pode continuá-la e obter seu conteúdo: a exposição a clientes não confiáveis exige decisão própria.
- Health check, streaming e processamento em segundo plano.
- Retomada de esclarecimentos e Interaction Lifecycle.
- Implantação, TLS e quantidade de processos.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-003 — FastAPI como framework da aplicação](ADR-003-fastapi.md)
- [ADR-004 — Abstração de Provedores de Inteligência Artificial](ADR-004-ai-provider.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-022 — Coordenação entre Orchestrator, ContextBuilder e Pipeline](ADR-022-orchestrator-contextbuilder-pipeline-coordination.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-025 — Interpretação de respostas e falhas do AI Provider](ADR-025-ai-engine-response-interpretation-and-provider-failures.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
- [ADR-034 — Data Access Boundary and Provider Architecture](ADR-034-data-access-boundary-and-provider-architecture.md)
- [Adapter Layer](../architecture/04-components/03-adapter-layer.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
