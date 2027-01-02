"use strict";

// Igual a MAX_MESSAGE_LENGTH, em schemas.py; um teste compara os dois valores.
const MAX_MESSAGE_LENGTH = 8000;

const GENERIC_FAILURE = "Não foi possível obter uma resposta.";
const MAY_BE_PROCESSED =
  "A mensagem pode ter sido processada, e reenviá-la pode duplicá-la na conversa.";

// Somente em memória: recarregar a página inicia outra conversa (ADR-037, D5).
const conversationId = crypto.randomUUID();

const conversation = document.getElementById("conversation");
const progress = document.getElementById("progress");
const error = document.getElementById("error");
const form = document.getElementById("form");
const input = document.getElementById("message");
const send = document.getElementById("send");

let state = "ready";

// Estados: "ready", "sending" e "error". Um erro não impede um novo envio.
function setState(next, failure = "") {
  state = next;
  send.disabled = state === "sending";
  // Um campo desabilitado perderia o foco.
  input.readOnly = state === "sending";
  progress.textContent = state === "sending" ? "Processando…" : "";
  error.textContent = failure;
}

function findProblem(message) {
  if (!message.trim()) {
    return "Digite uma mensagem.";
  }

  // `length` contaria duas vezes os caracteres fora do plano básico, como emojis.
  const length = [...message].length;

  if (length > MAX_MESSAGE_LENGTH) {
    return `A mensagem tem ${length} caracteres, e o limite é ${MAX_MESSAGE_LENGTH}.`;
  }

  return "";
}

// O conteúdo entra somente como texto, sem interpretação de HTML ou Markdown.
function addMessage(author, kind, content) {
  const item = document.createElement("article");
  const name = document.createElement("h2");
  const text = document.createElement("p");

  item.className = kind;
  name.textContent = author;
  text.textContent = content;
  item.append(name, text);
  conversation.append(item);
  item.scrollIntoView({ block: "nearest" });

  return item;
}

// Devolve `content` ou `failure`. Um status 200 não informa se a solicitação foi
// atendida: uma falha controlada chega como resposta comum (ADR-035).
async function ask(message) {
  try {
    const response = await fetch("/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, conversation_id: conversationId }),
    });
    const body = await response.json();

    if (response.status === 200 && typeof body.content === "string") {
      return { content: body.content };
    }

    if (!response.ok && typeof body.error.message === "string") {
      // Um status 4xx é uma recusa anterior ao processamento.
      return {
        failure:
          response.status < 500
            ? body.error.message
            : `${body.error.message} ${MAY_BE_PROCESSED}`,
      };
    }
  } catch {
    // Falha de rede ou resposta fora do contrato. O detalhe não é apresentado.
  }

  return { failure: `${GENERIC_FAILURE} ${MAY_BE_PROCESSED}` };
}

async function submit() {
  // O botão desabilitado não impede o envio pelo teclado.
  if (state === "sending") {
    return;
  }

  const message = input.value;
  const problem = findProblem(message);

  if (problem) {
    setState("error", problem);
    return;
  }

  setState("sending");
  const sent = addMessage("Você", "user", message);
  input.value = "";

  const { content, failure } = await ask(message);

  if (failure) {
    // O texto volta ao campo, e reenviá-lo é decisão do usuário.
    sent.remove();
    input.value = message;
    setState("error", failure);
  } else {
    addMessage("Assist Engine", "assistant", content);
    setState("ready");
  }

  input.focus();
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  submit();
});

input.addEventListener("keydown", (event) => {
  // O código 229 cobre navegadores que encerram a composição (IME) antes do evento.
  const composing = event.isComposing || event.keyCode === 229;

  if (event.key !== "Enter" || event.shiftKey || composing) {
    return;
  }

  event.preventDefault();

  // Manter a tecla pressionada não gera outros envios.
  if (!event.repeat) {
    submit();
  }
});

input.addEventListener("input", () => {
  if (state === "error") {
    setState("ready");
  }
});
