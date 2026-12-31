import ast
import asyncio
import subprocess
import sys
from dataclasses import FrozenInstanceError, dataclass
from pathlib import Path

import pytest

from core.application import ambiguous_intent_executor, decision_engine
from core.application.ambiguous_intent_executor import AmbiguousIntentExecutor
from core.application.capability_recognizer import CapabilityRecognizer
from core.application.decision_engine import (
    DecisionEngine,
    ExecutorSelection,
    IDecisionEngine,
)
from core.application.executor import Executor
from core.application.orchestrator import Orchestrator
from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.context import Context
from core.domain.message import Message, MessageRole
from core.domain.request import Request
from core.domain.result import ControlledFailureResult, SuccessResult
from core.pipeline.context_builder import ContextBuilder
from core.pipeline.pipeline import Pipeline
from core.pipeline.response_builder import ResponseBuilder


@dataclass(frozen=True)
class NamedContext(Context):
    name: str


@dataclass(frozen=True)
class OrderQuery:
    """Payload tipado, desconhecido pelo Decision Engine."""

    text: str


class KeywordRecognizer:
    """Reconhecedor de teste: satisfaz o Protocol sem herdar dele."""

    def __init__(self, keyword: str) -> None:
        self.keyword = keyword
        self.calls = []

    def recognize(self, request, context):
        self.calls.append((request, context))

        if self.keyword not in request.message.content:
            return None

        return CapabilityIntent(
            CapabilityKey(f"test.{self.keyword}"), OrderQuery(request.message.content)
        )


class RecordingExecutor(Executor):
    def __init__(self, name: str) -> None:
        self.name = name
        self.contexts = []

    async def execute(self, request, context):
        self.contexts.append(context)
        return SuccessResult(content=self.name)


class Scenario:
    def __init__(self, *keywords: str) -> None:
        self.recognizers = [KeywordRecognizer(keyword) for keyword in keywords]
        self.capability = RecordingExecutor("capability")
        self.fallback = RecordingExecutor("fallback")
        self.ambiguous = AmbiguousIntentExecutor()
        self.engine = DecisionEngine(
            recognizers=self.recognizers,
            capability_executor=self.capability,
            ambiguous_intent_executor=self.ambiguous,
            fallback_executor=self.fallback,
        )


def make_request(text: str) -> Request:
    return Request(message=Message(content=text, role=MessageRole.USER))


CONTEXT = NamedContext("original")


# CapabilityRecognizer


def test_recognizer_returns_typed_intent_or_none():
    recognizer: CapabilityRecognizer[OrderQuery] = KeywordRecognizer("pedido")

    intent = recognizer.recognize(make_request("meu pedido"), CONTEXT)

    assert intent == CapabilityIntent(
        CapabilityKey("test.pedido"), OrderQuery("meu pedido")
    )
    assert recognizer.recognize(make_request("olá"), CONTEXT) is None


# ExecutorSelection


def test_executor_selection_is_immutable():
    selection = ExecutorSelection(executor=RecordingExecutor("a"), context=CONTEXT)

    with pytest.raises(FrozenInstanceError):
        selection.executor = RecordingExecutor("b")


# Seleção


@pytest.mark.parametrize("keywords", [(), ("pedido",), ("pedido", "frete")])
def test_no_intent_selects_fallback_with_the_same_context(keywords):
    scenario = Scenario(*keywords)

    selection = scenario.engine.select_executor(make_request("olá"), CONTEXT)

    assert isinstance(scenario.engine, IDecisionEngine)
    assert isinstance(selection, ExecutorSelection)
    assert selection.executor is scenario.fallback
    assert selection.context is CONTEXT


def test_single_intent_selects_capability_executor_and_enriches_context():
    scenario = Scenario("pedido", "frete")

    selection = scenario.engine.select_executor(make_request("meu pedido"), CONTEXT)

    assert selection.executor is scenario.capability
    # Os demais dados do Context são preservados, sem alterar o original.
    assert selection.context == NamedContext(
        "original",
        capability_intent=CapabilityIntent(
            CapabilityKey("test.pedido"), OrderQuery("meu pedido")
        ),
    )
    assert CONTEXT.capability_intent is None


def test_intent_reaches_the_context_without_being_copied():
    intent = CapabilityIntent(CapabilityKey("test.opaque"), object())

    class FixedRecognizer:
        def recognize(self, request, context):
            return intent

    scenario = Scenario()
    engine = DecisionEngine(
        recognizers=[FixedRecognizer()],
        capability_executor=scenario.capability,
        ambiguous_intent_executor=scenario.ambiguous,
        fallback_executor=scenario.fallback,
    )

    selection = engine.select_executor(make_request("olá"), CONTEXT)

    assert selection.context.capability_intent is intent


@pytest.mark.parametrize(
    "keywords",
    [("pedido", "frete"), ("frete", "pedido"), ("pedido", "pedido")],
    ids=["two", "reversed", "same-key"],
)
def test_multiple_intents_select_ambiguous_executor_without_choosing(keywords):
    scenario = Scenario(*keywords)

    selection = scenario.engine.select_executor(
        make_request("frete do pedido"), CONTEXT
    )

    assert selection.executor is scenario.ambiguous
    assert selection.context is CONTEXT
    assert selection.context.capability_intent is None


def test_every_recognizer_receives_the_original_request_and_context():
    scenario = Scenario("pedido", "frete", "nota")
    request = make_request("frete do pedido")

    scenario.engine.select_executor(request, CONTEXT)

    for recognizer in scenario.recognizers:
        assert recognizer.calls == [(request, CONTEXT)]


@pytest.mark.parametrize("text", ["olá", "meu pedido", "frete do pedido"])
def test_selection_is_deterministic_and_never_executes(text):
    scenario = Scenario("pedido", "frete")
    request = make_request(text)

    first = scenario.engine.select_executor(request, CONTEXT)
    second = scenario.engine.select_executor(request, CONTEXT)

    assert first == second
    assert scenario.capability.contexts == []
    assert scenario.fallback.contexts == []


def test_recognizer_exception_propagates():
    error = RuntimeError("falha")

    class FailingRecognizer:
        def recognize(self, request, context):
            raise error

    scenario = Scenario()
    engine = DecisionEngine(
        recognizers=[FailingRecognizer()],
        capability_executor=scenario.capability,
        ambiguous_intent_executor=scenario.ambiguous,
        fallback_executor=scenario.fallback,
    )

    with pytest.raises(RuntimeError) as caught:
        engine.select_executor(make_request("olá"), CONTEXT)

    assert caught.value is error


# Ambiguidade e fluxo


def test_ambiguous_intent_executor_returns_controlled_failure():
    result = asyncio.run(AmbiguousIntentExecutor().execute(make_request("a"), CONTEXT))

    assert isinstance(result, ControlledFailureResult)
    assert result.code == "decision.ambiguous_intent"
    assert result.content.strip()


@pytest.mark.parametrize(
    "text, expected, capability_calls",
    [
        ("olá", "fallback", 0),
        ("meu pedido", "capability", 1),
        ("frete do pedido", "Não foi possível identificar", 0),
    ],
)
def test_orchestrator_runs_the_selection(text, expected, capability_calls):
    scenario = Scenario("pedido", "frete")
    orchestrator = Orchestrator(
        context_builder=ContextBuilder(),
        pipeline=Pipeline([]),
        decision_engine=scenario.engine,
        response_builder=ResponseBuilder(),
        memory_recorder=None,
    )

    response = asyncio.run(orchestrator.process(make_request(text)))

    assert response.content.startswith(expected)
    assert len(scenario.capability.contexts) == capability_calls
    for context in scenario.capability.contexts:
        assert context.capability_intent.capability_key == "test.pedido"


# Isolamento


def test_decision_engine_imports_only_contracts_and_models():
    tree = ast.parse(Path(decision_engine.__file__).read_text(encoding="utf-8"))
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module.startswith("core")
    }

    assert imports == {
        "core.application.capability_recognizer",
        "core.application.executor",
        "core.domain.context",
        "core.domain.request",
    }


@pytest.mark.parametrize("module", [decision_engine, ambiguous_intent_executor])
def test_decision_modules_do_not_load_tools(module):
    # Um processo novo não herda os módulos já importados por outros testes.
    source_root = str(Path(decision_engine.__file__).parents[2])
    code = (
        f"import sys; sys.path.insert(0, {source_root!r}); "
        f"import {module.__name__}; "
        "sys.exit(any(name.startswith('core.tools') for name in sys.modules))"
    )

    completed = subprocess.run([sys.executable, "-c", code], check=False)

    assert completed.returncode == 0
