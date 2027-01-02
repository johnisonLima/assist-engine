# ADR-036 — Fronteira da CLI e Contratos

**Status:** Aceita  
**Data:** 2027-01-01

As decisões foram aprovadas antes da implementação. D14 a D21 complementam D1 a D13 e foram aprovadas após a revisão da primeira versão deste registro. D20 detalha o arquivo de D14, e D21, o encerramento previsto em D16. O texto descreve o comportamento implementado.

## Contexto

A Sprint 9 pergunta se o Assist Engine consegue ser utilizado pelo terminal. Hoje, o único canal de entrada é a API HTTP da [ADR-035](ADR-035-http-api-boundary-and-contracts.md), que exige um servidor em execução e as dependências de `[api]`.

A Sprint 8 deixou prontos os contratos de que um segundo canal precisa: `IChatService` recebe `Message` e `ConversationId` e devolve `Response`, e `open_chat_service` compõe o serviço e encerra seus recursos. Nenhum deles conhece HTTP. Não há, portanto, necessidade de mudança estrutural no Core.

Faltam as decisões próprias do canal, que a ADR-035 tomou somente para HTTP:

- Um terminal mantém uma interação contínua, enquanto cada requisição HTTP é independente. É preciso definir quem cria a identidade da conversa e por quanto tempo ela vale.
- A memória é opcional na composição. Sem ela, uma interação contínua parece ter continuidade, mas cada turno é processado isoladamente.
- O Core valida apenas que o conteúdo não esteja em branco. As demais validações cabem à fronteira de cada canal.
- Saída conversacional, erros e logs podem aparecer na mesma tela. Sem configuração de logging, o Python escreve os registros de nível WARNING ou superior em `stderr`, inclusive o traceback registrado pelo Pipeline, cuja mensagem de exceção pode conter dados da solicitação.
- O terminal interpreta sequências de controle. Um texto produzido pelo modelo ou por um documento pode alterar a tela, e não somente aparecer nela.
- O terminal também limita a entrada. No Linux, a leitura em modo canônico trunca uma linha em 4.096 bytes, incluída a quebra de linha, sem informar o programa.

## Decisões anteriores preservadas

Esta ADR aplica as decisões abaixo ao terminal e não altera nenhuma delas.

| Origem | Regra aplicada |
|---|---|
| ADR-002 | A CLI é um adapter. O Core não conhece terminal, comandos nem formatos de exibição. |
| ADR-009 | A CLI não decide quando usar IA. A escolha continua no Decision Engine. |
| ADR-011 | O Orchestrator coordena por contratos. A CLI não o aciona nem o conhece. |
| ADR-014 | O Adapter não valida nem persiste continuidade. A Application Layer é a fronteira entre o Adapter e o Core. |
| ADR-020 | A retomada de esclarecimentos tem fluxo próprio, que a CLI não implementa nem simula. |
| ADR-023 | O Adapter recebe `Response` e não conhece as variantes de `Result`. |
| ADR-024 | O processamento é assíncrono e deve ser aguardado. |
| ADR-027 | `ConversationId` é fornecido separadamente de `Request`. A política de gravação pertence ao Recorder e não é replicada no Adapter. |
| ADR-035 | `IChatService` é a entrada da Application Layer. A Composition Root é o único ponto que conhece as implementações concretas. |

Os valores e as validações da ADR-035 pertencem ao contrato HTTP e não se estendem a outros canais.

## Decisão

### D1 — Independência arquitetural

A CLI será um Adapter independente, em `system/src/infrastructure/cli/`. Ela não acessa Orchestrator, Pipeline, AIEngine, Providers nem mecanismos internos de memória, e não depende de `infrastructure/http/`.

### D2 — Fronteira de comunicação

As mensagens são encaminhadas ao sistema exclusivamente por `IChatService`. A entrada é representada por `Message`, com o papel de usuário, a conversa por `ConversationId`, e a saída por `Response`.

### D3 — Composição da aplicação

A inicialização usa `open_chat_service(os.environ)`, o mesmo mecanismo da API. Não haverá Composition Root próprio da CLI. O serviço é aberto uma vez por sessão e encerrado com ela.

O ponto de entrada, e somente ele, conhece `open_chat_service` e consulta a configuração, papel que `main.py` exerce na API. Os demais módulos da CLI recebem `IChatService` pronto.

### D4 — Modo de utilização

A primeira versão oferece somente interação contínua pelo terminal (REPL). Mensagem única (`--message`) e entrada por pipe ficam fora do escopo.

### D5 — Gerenciamento da conversa

Um `ConversationId` é gerado uma única vez por sessão e reutilizado em todos os turnos. A CLI não armazena histórico próprio.

### D6 — Política de memória

A CLI respeita a configuração existente:

| Memória em SQLite | Comportamento |
|---|---|
| Configurada | Usa a memória persistente existente. |
| Não configurada | Funciona em modo stateless e informa claramente ao usuário que não haverá continuidade de contexto entre os turnos. |
| Configurada parcialmente | A composição recusa a configuração, e a CLI não inicia, como já ocorre na API. |

A CLI não habilita memória automaticamente nem modifica o comportamento compartilhado de `open_chat_service`. A forma de identificar a configuração está em [D15](#d15--detecção-da-memória).

### D7 — Validação da entrada

Antes de criar `Message`, a CLI rejeita:

- entradas vazias ou compostas somente por espaços;
- texto que não seja UTF-8 válido;
- texto que contenha o caractere U+0000;
- texto com mais de 10.000 caracteres.

O limite conta os caracteres Unicode da string, e não bytes. Conforme a configuração regional do sistema, bytes inválidos podem causar uma falha de decodificação na leitura ou chegar ao texto como surrogates. As duas situações são entradas inválidas, e não falhas inesperadas.

A validação da fronteira não substitui as invariantes do Core, que permanecem inalteradas.

### D8 — Tratamento de resultados

A CLI apresenta `Response.content`, com a neutralização de [D18](#d18--neutralização-de-sequências-de-controle). Não tenta identificar nem reconstruir a variante de `Result`, inclusive pelo texto da resposta. Uma falha controlada é apresentada como qualquer outra `Response`.

### D9 — Tratamento de erros

- Tracebacks, credenciais e informações internas não são apresentados ao usuário.
- Uma exceção inesperada não é apresentada como resposta do assistente.
- A fronteira consulta `has_primary_record` e não registra novamente uma falha que já possui registro principal.
- EOF e Ctrl+C encerram a interação e não são tratados como erros.

[D16](#d16--exceções-inesperadas) e [D17](#d17--falhas-de-inicialização) detalham as exceções durante a sessão e as falhas ao iniciar.

### D10 — Tempo máximo

Não haverá tempo máximo próprio por turno nesta Sprint. A CLI não duplica `run_with_time_limit` nem importa mecanismos internos da infraestrutura HTTP.

### D11 — Registros

- O logging é configurado explicitamente pela CLI, para não poluir a interação.
- Os logs técnicos ficam separados da saída conversacional.
- O conteúdo integral das mensagens, credenciais e informações sensíveis não são registrados.

O destino e a proteção dos registros estão em [D14](#d14--destino-dos-logs).

### D12 — Empacotamento

O primeiro mecanismo de execução é `python -m infrastructure.cli`. Um comando em `[project.scripts]` não é obrigatório nesta Sprint.

### D13 — Dependências

A CLI usa somente a biblioteca padrão do Python. Nenhuma dependência externa é adicionada, e `[api]` não é necessária para usá-la.

### D14 — Destino dos logs

Os logs técnicos são gravados em arquivo, e nenhum é escrito na interface interativa.

- O arquivo é o único destino configurado, e os handlers não são duplicados.
- O logging é configurado antes que a composição seja carregada. O SDK da OpenAI, quando `OPENAI_LOG` está definida, acrescenta ao ser importado um handler que escreve em `stderr`, a menos que já exista outro configurado.

O caminho, a rotação, as permissões e o conteúdo do arquivo estão em [D20](#d20--arquivo-de-log).

### D15 — Detecção da memória

O ponto de entrada identifica a memória persistente por `MEMORY_DATABASE_PATH` e `MEMORY_HISTORY_LIMIT`, depois que `open_chat_service` abriu o serviço.

A validação pertence à Composition Root, que recusa uma configuração parcial ou inválida. Por isso, após uma abertura bem-sucedida, as duas variáveis estão preenchidas ou nenhuma está, e basta verificar o preenchimento. Um valor somente com espaços conta como não preenchido, como na composição.

A CLI não repete a validação, não acessa o banco e não cria mecanismo paralelo de gerenciamento de memória.

### D16 — Exceções inesperadas

O usuário recebe uma mensagem genérica, distinta das respostas do assistente, sem traceback nem mensagem interna.

Uma falha isolada não encerra a sessão, que continua com o mesmo `ConversationId`. Com indícios de que os recursos ficaram inutilizáveis, a continuidade não é garantida; o critério está em [D21](#d21--encerramento-por-falhas-consecutivas).

A CLI não repete a mensagem automaticamente nem tenta recuperar ou recriar recursos, que pertencem à composição.

### D17 — Falhas de inicialização

Quando a composição falha, a CLI não inicia e informa com segurança o que precisa ser corrigido:

- se a variável de ambiente envolvida for conhecida, apresenta somente o nome dela;
- caso contrário, apresenta uma mensagem genérica de configuração inválida.

Valores de configuração, credenciais, URLs completas, caminhos sensíveis e mensagens originais de exceções nunca são apresentados.

### D18 — Neutralização de sequências de controle

A CLI neutraliza, ao apresentar um texto, os caracteres de controle que podem alterar o comportamento do terminal: ESC e os demais controles C0, DEL e os controles C1. Quebras de linha e tabulações são preservadas, assim como o restante do texto. Um retorno de carro só é aceito como parte de uma quebra de linha, porque isolado permite sobrescrever o que já foi exibido.

A neutralização ocorre somente na fronteira de apresentação. Ela não modifica a `Response`, o conteúdo gravado na memória nem os contratos do Core.

### D19 — Leitura de entradas extensas

A leitura usa o módulo `readline`, da biblioteca padrão, quando disponível. Uma vez importado, ele passa a atender `input()` em um terminal interativo e remove o limite de linha do modo canônico.

- O limite de 10.000 caracteres de D7 é aplicado ao texto recebido por inteiro, e o excesso é informado ao usuário.
- Nenhuma mensagem é truncada silenciosamente. Uma linha que a CLI não possa confirmar como completa é rejeitada. Sem `readline`, isso inclui a linha que atinge o limite do terminal.
- O restante de uma linha excedente é descartado antes da próxima leitura e não se torna outra mensagem.
- As validações de UTF-8 e de U+0000 continuam aplicadas ao texto recebido. Um U+0000 que o terminal ou o `readline` remova antes disso não pode ser detectado, e essa é a única exceção conhecida à regra de não alterar a entrada sem aviso, registrada em [custos e limitações](#custos-e-limitações).

O histórico de edição do `readline` existe somente durante o processo e não é gravado em disco. Ele não é histórico de conversa e não é enviado ao sistema.

### D20 — Arquivo de log

- **Caminho:** o padrão é `~/.local/state/assist-engine/cli.log`, cujo diretório é criado se não existir. `CLI_LOG_PATH`, quando preenchida, o substitui; nesse caso, o diretório precisa existir, e o destino precisa ser um arquivo comum.
- **Rotação:** ocorre por tamanho, com uma quantidade limitada de arquivos anteriores. Os valores estão em `infrastructure/cli/logs.py`.
- **Permissões:** somente o usuário que executa a CLI pode ler e gravar os arquivos, inclusive os anteriores. Um arquivo que já exista passa a ter essa restrição.
- **Nível:** são gravados somente os registros de nível WARNING ou superior, porque os inferiores, de bibliotecas, podem incluir o conteúdo das solicitações.
- **Exceções:** são gravadas com suas causas, por tipo e localização e sem as mensagens, como a fronteira HTTP já faz. Isso inclui o registro principal do Pipeline: a CLI altera somente a formatação do seu próprio destino, e não o registro emitido pelo Core.
- **Indisponibilidade:** se não for possível usar o arquivo, a CLI avisa o usuário, sem apresentar o caminho, e continua sem logs. Eles não são desviados para o terminal.

A proteção contra dados sensíveis cobre as exceções e o nível dos registros. O texto dos demais registros é gravado como foi emitido: cabe a quem os emite não incluir esses dados, como já exigem os [Core Execution Contracts](../architecture/09-core-execution-contracts.md#resultados-e-exceções).

### D21 — Encerramento por falhas consecutivas

| Falha inesperada no processamento | Comportamento |
|---|---|
| Primeira e segunda consecutivas | Aviso genérico, e a sessão continua. |
| Terceira consecutiva | Aviso, e a sessão é encerrada com código de saída 1. |

Uma `Response` recebida, inclusive a de uma falha controlada, zera a contagem. Uma entrada inválida não a altera, porque não chega ao sistema.

Uma falha que comprometa os recursos pode encerrar a sessão imediatamente. Isso ocorre quando ela surge fora do processamento da mensagem, como um erro de leitura ou de escrita no terminal. Durante o processamento, a CLI não distingue esse caso de uma falha isolada: ela não conhece os recursos, por D1, e `IChatService` não informa o estado deles. Nele, a repetição é o único indício observável, e a contagem se aplica.

## Alternativas consideradas

### 1. CLI como cliente da API HTTP

**Não adotada.** Reutilizaria o contrato publicado, mas exigiria um servidor em execução e acoplaria um canal a outro. `IChatService` já oferece a mesma entrada no próprio processo.

### 2. Acionar o Orchestrator diretamente

**Não adotada.** Eliminaria uma camada, mas contrariaria as regras de dependência do Adapter Layer e repetiria na CLI a preparação de `Request`, que pertence à Application Layer.

### 3. Composition Root próprio da CLI

**Não adotada.** Permitiria uma composição específica, mas duplicaria a leitura da configuração e o encerramento de recursos. Os dois canais poderiam divergir sobre o que é uma configuração válida.

### 4. Mensagem única e entrada por pipe na primeira versão

**Não adotada.** Facilitariam a automação, mas exigiriam definir códigos de saída, separação das saídas e o significado de conversa em uma execução isolada. A pergunta da Sprint é respondida sem isso.

### 5. Habilitar memória em processo quando o SQLite não estiver configurado

**Não adotada.** Daria continuidade dentro da sessão sem configuração, mas a mesma configuração passaria a ter comportamentos diferentes em cada canal, ou `open_chat_service` mudaria também para a API. O aviso ao usuário torna a limitação visível sem alterar a composição.

### 6. Histórico mantido pela CLI

**Não adotada.** Criaria uma segunda fonte de memória, fora da política de gravação da ADR-027, e `IChatService` não tem como recebê-la.

### 7. Adotar os limites de entrada da API

**Não adotada.** A API limita a mensagem a 8.000 caracteres e aceita U+0000, decisões tomadas para um contrato JSON entre programas. No terminal, U+0000 não corresponde a texto digitado e indica conteúdo binário ou corrompido. Importar os valores criaria a dependência entre canais que D1 impede.

### 8. Reutilizar ou mover o limite de tempo da API

**Não adotada.** Importá-lo acoplaria a CLI à infraestrutura HTTP, e movê-lo alteraria código da API sem necessidade imediata. No terminal, a pessoa pode interromper a espera com Ctrl+C.

### 9. Biblioteca externa de CLI ou de interface de terminal

**Não adotada.** Ofereceria edição e formatação mais ricas, mas um REPL de texto não precisa delas, e a dependência seria imposta à instalação ou exigiria outro grupo opcional.

### 10. Logs em `stderr` ou descartados

**Não adotadas.** Em um terminal, `stderr` aparece na mesma tela da conversa, a menos que o usuário o redirecione. Descartar os logs manteria a tela limpa, mas deixaria sem nenhum registro as falhas que o Pipeline já registrou, porque `has_primary_record` impede a fronteira de repeti-las.

### 11. Informar a memória por `IChatService` ou `open_chat_service`

**Não adotada.** Evitaria que a CLI conhecesse nomes de variáveis, mas mudaria um contrato compartilhado com a API para atender a um aviso de um único canal.

### 12. Encerrar a sessão em qualquer exceção inesperada

**Não adotada.** Seria a regra mais simples, mas uma falha isolada encerraria a conversa, que não pode ser retomada porque a próxima sessão tem outra identidade.

### 13. Encerrar a sessão conforme o tipo da exceção

**Não adotada.** Encerraria imediatamente nas falhas de recursos, mas exigiria que a CLI conhecesse as exceções dos Providers, o que contraria D1, ou que `IChatService` passasse a classificá-las, o que mudaria um contrato compartilhado.

### 14. Apresentar a mensagem original das falhas de inicialização

**Não adotada.** Parte dessas mensagens já é segura e útil, mas nem todas foram escritas para o usuário, e as de ingestão de documentos podem indicar a localização de arquivos. A segurança dependeria de cada mensagem atual e futura.

### 15. Apresentar a resposta sem neutralização, ou neutralizá-la no Core

**Não adotadas.** A primeira permitiria que um texto do modelo ou de um documento controlasse o terminal. A segunda imporia a todos os canais uma regra que só faz sentido em um terminal.

### 16. Ler somente com `input()` sem `readline`, ou diretamente da entrada padrão

**Não adotadas.** As duas formas mantêm o limite do modo canônico. Ler diretamente da entrada padrão preservaria U+0000, mas impediria mensagens longas, que são um uso mais provável. Desativar o modo canônico resolveria ambos, ao custo de implementar a edição de linha na CLI.

## Justificativa

A CLI confirma, com um segundo canal, a independência de canais que a arquitetura pretende. Usar a mesma fronteira e a mesma composição da API mantém um único comportamento para a mesma configuração e restringe a novidade à tradução entre terminal e modelos internos.

O modo contínuo exige uma identidade estável da conversa. Gerá-la uma vez por sessão é suficiente para que a memória existente funcione, sem criar na CLI um gerenciador de conversas.

Validar na fronteira permite que a pessoa corrija a entrada imediatamente, antes de uma chamada ao provider. Em particular, evita que texto sem representação em UTF-8 chegue ao Adapter OpenAI, onde causa exceção ([S5-09](../sprints/sprint-05-memory-provider.md#s5-09)).

As decisões D14 a D21 mantêm separados quatro elementos que compartilham o mesmo terminal. O conteúdo da `Response` permanece como o Core o produziu; a apresentação é uma cópia segura dele; os logs técnicos vão para outro destino; e as exceções geram um aviso próprio, que não se confunde com a fala do assistente. Cada um pode mudar sem afetar os demais nem os contratos existentes.

## Limites de responsabilidade

| Componente | Responsável por | Não responsável por |
|---|---|---|
| Adapter CLI | Ler e validar a entrada, criar `Message`, manter o `ConversationId` da sessão, neutralizar e apresentar `Response.content`, apresentar avisos e erros genéricos | Preparar `Request`, acionar o Orchestrator, interpretar `Result`, armazenar histórico |
| Ponto de entrada da CLI | Configurar o logging em arquivo, abrir e encerrar o serviço por `open_chat_service`, identificar se a memória está configurada, apresentar falhas de inicialização | Compor ou conhecer implementações concretas, validar a configuração |
| Application Layer | Preparar `Request`, fornecer `ConversationId` separadamente, devolver `Response` | Conhecer o terminal |
| Composition Root | Validar a configuração, construir e conectar os componentes | Conhecer a CLI |
| Core | Processar a solicitação | Conhecer a CLI ou seus limites de entrada |

## Consequências

### Positivas

- O motor passa a poder ser utilizado sem servidor e sem as dependências da API.
- Core, Application Layer e Composition Root não precisam mudar.
- A mesma configuração produz o mesmo comportamento de memória, Knowledge e provider nos dois canais.
- A ausência de continuidade é informada, e não descoberta durante o uso.
- Uma falha isolada não encerra a conversa, e seu diagnóstico fica disponível fora da tela.
- O conteúdo de uma resposta não controla o terminal.

### Custos e limitações

- Cada sessão tem uma nova identidade. Mesmo com SQLite, não é possível continuar uma conversa após encerrar a CLI, e os registros das sessões anteriores permanecem no banco sem uso pela CLI.
- O aviso de D6 reflete a configuração. Uma falha da memória durante a sessão degrada para execução sem histórico, conforme a ADR-027, e aparece somente nos logs.
- O ponto de entrada conhece os nomes de duas variáveis da memória. Uma mudança nelas na Composition Root exige atualizar a CLI.
- Os limites diferem entre canais: uma mensagem de 9.000 caracteres é aceita na CLI e recusada na API, e U+0000 é aceito na API e recusado na CLI.
- Sem tempo máximo próprio, um turno pode aguardar até os limites do SDK da OpenAI, superiores aos 60 segundos que a ADR-035 define para a API.
- Ctrl+C durante o processamento pode perder uma resposta cujo turno já foi gravado ([S5-07](../sprints/sprint-05-memory-provider.md#s5-07)). Como a próxima sessão usa outra identidade, repetir a mensagem não duplica o turno na mesma conversa.
- Como a sessão continua após uma exceção inesperada, repetir a mensagem pode duplicar um turno já gravado, se a falha ocorreu depois da gravação. A CLI não consegue distinguir esse caso ([S5-08](../sprints/sprint-05-memory-provider.md#s5-08)).
- Recursos que fiquem inutilizáveis durante o processamento só encerram a sessão na terceira tentativa do usuário.
- Sem um arquivo de log utilizável, as falhas da sessão ficam sem registro, e somente o aviso inicial indica isso.
- Sem as mensagens das exceções, os logs exigem mais investigação para explicar uma falha.
- Nem toda falha de inicialização identifica a variável. As de `OPENAI_BASE_URL` e as da leitura de documentos, por exemplo, não trazem o nome dela, e a composição não oferece essa informação de forma estruturada.
- U+0000 digitado ou colado no terminal é removido pelo `readline` antes de chegar à CLI, e sem `readline` a parte da linha a partir dele é perdida. O caractere nunca chega a `Message`, mas o usuário pode não ser avisado de que o texto foi alterado.
- Com `readline`, conforme a versão e a configuração, um texto colado com várias linhas chega como uma única mensagem. Sem ele, cada linha é um turno.
- O módulo `readline` não está disponível em todas as plataformas. Onde faltar, o tamanho máximo de uma linha pode ser menor que 10.000 caracteres.
- O usuário não distingue uma falha controlada de uma resposta bem-sucedida, exceto pelo texto.
- Um `NeedsInputResult` não pode ser retomado pela CLI: a mensagem seguinte inicia outra execução. Nenhum componente da composição atual o produz; registrar uma capacidade que o produza exige antes o fluxo das ADRs 014 e 020.
- A OpenAI continua obrigatória para iniciar. Como a composição atual não registra capacidades determinísticas, toda mensagem da CLI chega à IA.

## Fora do escopo

- Mensagem única, entrada por pipe e comando próprio em `[project.scripts]`.
- Seleção, listagem ou continuação de conversas anteriores.
- Tempo máximo por turno e streaming.
- Retomada de esclarecimentos e Interaction Lifecycle.
- Alterações na API HTTP, no Core ou na composição.

## Decisões relacionadas

- [ADR-002 — Arquitetura Hexagonal](ADR-002-hexagonal-architecture.md)
- [ADR-009 — Utilizar Inteligência Artificial apenas como último recurso](ADR-009-ai-last-resort.md)
- [ADR-011 — Orquestração baseada em contratos](ADR-011-contract-based-orchestration.md)
- [ADR-014 — Ciclo de Vida das Interações](ADR-014-interaction-lifecycle.md)
- [ADR-020 — Retomada de esclarecimentos e pré-validação semântica](ADR-020-clarification-resumption-and-semantic-prevalidation.md)
- [ADR-023 — Contratos de execução e construção de Response](ADR-023-execution-and-response-contracts.md)
- [ADR-024 — Modelo de execução assíncrona do Core](ADR-024-async-core-execution.md)
- [ADR-027 — Memória Conversacional](ADR-027-conversational-memory.md)
- [ADR-035 — Fronteira HTTP e Contratos da API](ADR-035-http-api-boundary-and-contracts.md)
- [Dependências do Adapter Layer](../architecture/04-components/12-dependencies/06-by-component/02-adapter-layer.md)
- [Core Execution Contracts](../architecture/09-core-execution-contracts.md)
