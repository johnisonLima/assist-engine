"""Fluxo completo montado pelo Composition Root, com seleção simulada (ADR-026)."""

import asyncio
import os

import pytest

import composition_root
from composition_root import (
    compose_ai_engine,
    compose_orchestrator,
    load_openai_config,
)
from core.ai.ai_engine import AIEngine
from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderRequest,
    AIProviderResponse,
    IAIProvider,
)
from core.ai.exceptions import AIProviderTimeoutError
from core.application.decision_engine import ExecutorSelection, IDecisionEngine
from core.application.executor import Executor
from core.domain.context import Context
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.response import Response
from infrastructure.ai.openai_provider import OpenAIProvider, OpenAIProviderConfig


CONFIG = OpenAIProviderConfig(api_key="test-key", model="test-model")


class FixedDecisionEngine(IDecisionEngine):
    """Substituto de teste: não representa a política de decisão real."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    def select_executor(
        self, request: Request, context: Context
    ) -> ExecutorSelection:
        return ExecutorSelection(self._executor, context)


class FakeProvider(IAIProvider):
    def __init__(self, config: OpenAIProviderConfig) -> None:
        self.config = config

    async def generate(self, request: AIProviderRequest) -> AIProviderResponse:
        await asyncio.sleep(0)
        text = request.messages[0].content

        if text == "timeout":
            raise AIProviderTimeoutError("timeout")

        return AIProviderResponse(
            content=f"{self.config.model}: {text}",
            finish_reason=AIProviderFinishReason.COMPLETED,
        )


def process(ai_engine: AIEngine, text: str) -> Response:
    orchestrator = compose_orchestrator(FixedDecisionEngine(ai_engine))
    request = Request(message=Message(content=text, role=MessageRole.USER))
    return asyncio.run(orchestrator.process(request))


def test_composition_root_injects_openai_provider(monkeypatch):
    # Só a chamada externa é trocada: a resposta comprova qual Adapter foi injetado.
    async def generate(
        self: OpenAIProvider, request: AIProviderRequest
    ) -> AIProviderResponse:
        return AIProviderResponse(
            content="Resposta do OpenAIProvider",
            finish_reason=AIProviderFinishReason.COMPLETED,
        )

    monkeypatch.setattr(OpenAIProvider, "generate", generate)

    response = process(compose_ai_engine(CONFIG), "Olá")

    assert response.content == "Resposta do OpenAIProvider"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Olá", "test-model: Olá"),
        ("timeout", "O serviço de inteligência artificial demorou demais para responder."),
    ],
)
def test_request_flows_through_ai_engine_to_response(monkeypatch, text, expected):
    # Só o Adapter é trocado: o AI Engine recebe o que o Composition Root injetar.
    monkeypatch.setattr(composition_root, "OpenAIProvider", FakeProvider)

    assert process(compose_ai_engine(CONFIG), text).content == expected


def test_config_is_loaded_from_environment():
    config = load_openai_config({"OPENAI_API_KEY": "key", "OPENAI_MODEL": "model"})

    assert config == OpenAIProviderConfig(api_key="key", model="model")


@pytest.mark.parametrize("missing", ["OPENAI_API_KEY", "OPENAI_MODEL"])
@pytest.mark.parametrize("value", [None, "", "  "])
def test_missing_configuration_is_reported_by_name(missing, value):
    environ = {"OPENAI_API_KEY": "key", "OPENAI_MODEL": "model"}
    del environ[missing]
    if value is not None:
        environ[missing] = value

    with pytest.raises(ValueError, match=missing):
        load_openai_config(environ)


@pytest.mark.skipif(
    os.environ.get("ASSIST_ENGINE_LIVE_TESTS") != "1",
    reason="chamada real à OpenAI: defina ASSIST_ENGINE_LIVE_TESTS=1",
)
def test_live_openai_flow(caplog):
    ai_engine = compose_ai_engine(load_openai_config(os.environ))

    response = process(ai_engine, "Responda apenas com a palavra: pronto")

    print(response.content)
    # Uma falha controlada também produz Response; aqui ela reprova o teste.
    assert not [r for r in caplog.records if r.name == "assist_engine.ai"]
    assert "pronto" in response.content.lower()
