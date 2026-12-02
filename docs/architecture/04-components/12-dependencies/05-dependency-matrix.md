# 5. Matriz Geral de Dependências

Após definir os princípios arquiteturais e os diferentes tipos de dependência, esta seção consolida essas regras em uma matriz de referência.

Seu objetivo é fornecer uma visão rápida das relações permitidas entre todos os componentes do Assist Engine, servindo como consulta durante a implementação, revisão de código e evolução da arquitetura.

A matriz não substitui os documentos individuais dos componentes.

Ela resume, de forma objetiva, quais relações são permitidas pela arquitetura versão 1.0.

---

# 5.1 Legenda

A matriz utiliza a seguinte convenção.

| Símbolo | Significado                                                              |
| ------- | ------------------------------------------------------------------------ |
| ✅       | Dependência direta permitida.                                            |
| 🔒      | Dependência permitida exclusivamente por contrato (abstração/interface). |
| ❌       | Dependência proibida pela arquitetura.                                   |
| P       | Relação pendente de formalização; não estabelece dependência aprovada.   |
| —       | Não aplicável (o próprio componente).                                    |

Sempre que existir a possibilidade de utilizar contratos arquiteturais, eles devem ser preferidos em relação às dependências diretas.

---

# 5.2 Matriz Geral

Na matriz abaixo, **as linhas representam o componente consumidor da dependência** e **as colunas representam o componente conhecido**.

| Componente              | Communication | Adapter | Pipeline | Orchestrator | Decision | Rule | Tool |  AI | Business | Response |
| ----------------------- | :-----------: | :-----: | :------: | :----------: | :------: | :--: | :--: | :-: | :------: | :------: |
| **Communication Layer** |       —       |    ✅    |     ❌    |       ❌      |     ❌    |   ❌  |   ❌  |  ❌  |     ❌    |     ❌    |
| **Adapter Layer**       |       ✅       |    —    |     ✅    |       ❌      |     ❌    |   ❌  |   ❌  |  ❌  |     ❌    |    🔒    |
| **Pipeline**            |       ❌       |    ✅    |     —    |      🔒      |     ❌    |   ❌  |   ❌  |  ❌  |     ❌    |     ❌    |
| **Orchestrator**        |       ❌       |    ❌    |    🔒    |       —      |    🔒    |  🔒  |  🔒  |  🔒 |     P    |    🔒    |
| **Decision Engine**     |       ❌       |    ❌    |     ❌    |       ❌      |     —    |  🔒  |  🔒  |  🔒 |     P    |     ❌    |
| **Rule Engine**         |       ❌       |    ❌    |     ❌    |       ❌      |     ❌    |   —  |   ❌  |  ❌  |     ❌    |     ❌    |
| **Tool Engine**         |       ❌       |    ❌    |     ❌    |       ❌      |     ❌    |   ❌  |   —  |  ❌  |     ❌    |     ❌    |
| **AI Engine**           |       ❌       |    ❌    |     ❌    |       ❌      |     ❌    |   ❌  |   ❌  |  —  |     ❌    |     ❌    |
| **Business Modules**    |       ❌       |    ❌    |     ❌    |       P      |     P    |   ❌  |   ❌  |  ❌  |     —    |     P    |
| **Response Builder**    |       ❌       |    ❌    |     ❌    |       ❌      |     ❌    |   ❌  |   ❌  |  ❌  |     ❌    |     —    |

---

# 5.3 Interpretação da Matriz

A matriz deve ser interpretada sempre do componente da linha para o componente da coluna.

Por exemplo:

```
Pipeline → Orchestrator = 🔒
```

Significa que o Pipeline pode conhecer apenas o contrato do Orchestrator.

Já:

```
Pipeline → Decision Engine = ❌
```

Indica que essa dependência é proibida pela arquitetura.

`P` indica uma relação ainda não formalizada e não deve ser interpretado como dependência permitida ou proibida. As células `🔒` entre Orchestrator, Decision Engine e estratégias representam somente o contrato geral de `Executor`; não indicam dependência de uma implementação concreta nem transformam seleção em tempo de execução em dependência arquitetural.

Da mesma forma:

```
Communication Layer → Adapter Layer = ✅
```

Representa uma dependência direta permitida.

---

# 5.4 Dependências por Contrato

As relações a seguir distinguem dependências contratuais dos fluxos de dados; não estabelecem dependências diretas entre componentes quando o contrato ou o fluxo é suficiente.

| Relação | Contrato ou regra |
|---|---|
| Pipeline → Orchestrator | Contrato de coordenação do Orchestrator. |
| Orchestrator → Decision Engine | Contrato de seleção da estratégia. |
| Orchestrator → estratégia selecionada | Contrato geral de `Executor`; a seleção em tempo de execução não cria dependência com implementação concreta. |
| Executor → Orchestrator | Retorno de `Result` pelo contrato geral de execução. |
| Orchestrator → Response Builder | Contrato de construção de resposta, recebendo `Result`. |
| Tool Engine → Tools | Contratos do subsistema de Tools; Tool Engine interpreta `ToolResult` e consolida `Result`. |
| Tools → Business Modules | Sem dependência; Tools não conhecem regras ou módulos de domínio. |
| Business Module → ToolInvocationPort | Dependência opcional para invocar Tools individuais; retorna `ToolResult`, não `Result` ou ToolFlow. |
| Response Builder | Recebe `Result`, nunca `ToolResult`, e utiliza somente `Result.content`. |
| Adapter | Consome `Response` e converte ao formato do canal; não recebe `Result` ou `ToolResult`. |
| Interaction Lifecycle | Responsabilidade operacional da Application Layer; não é memória conversacional nem parte de `Context`. |

**Pendência:** a relação dos Business Modules com o contrato geral de `Executor` e sua integração ao fluxo do Core permanecem não definidas. Não se presume `Executor`, `IBusinessModule` ou outro contrato para esses módulos. Seu `Result` próprio não implica, por si só, encaminhamento ao Orchestrator ou ao Response Builder.

---

# 5.5 Leitura Arquitetural

A matriz evidencia alguns princípios fundamentais do Assist Engine:

* A infraestrutura conhece apenas os componentes imediatamente necessários ao fluxo.
* O Core permanece isolado das implementações concretas.
* Os executores são independentes entre si.
* O Response Builder não conhece nenhum executor.
* Nenhum executor conhece outro executor.
* A comunicação ocorre preferencialmente por contratos.
* Não existem dependências circulares.

Essas características garantem que cada componente permaneça focado em sua responsabilidade, reduzindo o acoplamento e facilitando a evolução da arquitetura.

---

# 5.6 Checklist de Validação

Antes de adicionar uma nova dependência ao sistema, recomenda-se responder às seguintes perguntas:

* A dependência está prevista nesta matriz?
* Existe uma alternativa utilizando contratos?
* Essa relação respeita a direção da arquitetura?
* A nova dependência aumenta o acoplamento do Core?
* Ela introduz uma dependência circular?
* Ela viola a responsabilidade única de algum componente?

Caso alguma dessas perguntas seja respondida negativamente, a implementação deve ser reavaliada antes de prosseguir.

---

# 5.7 Considerações Finais

A Matriz Geral de Dependências representa a visão consolidada das relações permitidas entre os componentes do Assist Engine.

Ela transforma os princípios arquiteturais definidos nas seções anteriores em uma referência prática para implementação, permitindo validar rapidamente se uma nova dependência está alinhada à arquitetura.

Durante o desenvolvimento, esta matriz deve ser consultada sempre que houver dúvida sobre a relação entre dois componentes. Caso uma dependência pretendida não esteja representada nesta matriz, presume-se que ela **não é permitida** até que uma decisão arquitetural formal estabeleça o contrário.

As definições principais de `Executor`, `Result` e `ToolResult` estão em [Core Execution Contracts](../../09-core-execution-contracts.md) e [Tool Result Contract](../../10-tool-result-contract.md).
