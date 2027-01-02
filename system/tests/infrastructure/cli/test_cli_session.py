import asyncio
from collections.abc import Iterable

import pytest

from application.chat_service import IChatService
from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from core.domain.response import Response
from core.pipeline.exceptions import PipelineStepError
from infrastructure.cli import session
from infrastructure.cli.input_validation import InvalidInputError
from infrastructure.cli.session import run_session


class FakeTerminal:
    def __init__(self, inputs: Iterable[object]) -> None:
        self._inputs = iter([*inputs, EOFError()])
        self.events: list[tuple[str, str]] = []

    def read(self) -> str:
        value = next(self._inputs)
        if isinstance(value, BaseException):
            raise value
        return value

    def show_response(self, content: str) -> None:
        self.events.append(("resposta", content))

    def show_notice(self, text: str) -> None:
        self.events.append(("aviso", text))

    def end_line(self) -> None:
        self.events.append(("fim", ""))

    @property
    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.events]


class FakeChatService(IChatService):
    """Responde com um eco, ou falha quando a mensagem está em `failures`."""

    def __init__(self, failures: dict[str, BaseException] | None = None) -> None:
        self._failures = failures or {}
        self.received: list[tuple[Message, ConversationId | None]] = []

    async def send(
        self, message: Message, conversation_id: ConversationId | None = None
    ) -> Response:
        self.received.append((message, conversation_id))
        if message.content in self._failures:
            raise self._failures[message.content]
        return Response(content=f"re: {message.content}")


@pytest.fixture
def logged(monkeypatch) -> list[BaseException]:
    recorded: list[BaseException] = []
    monkeypatch.setattr(session, "log_unexpected", recorded.append)
    return recorded


def run(service: IChatService, terminal: FakeTerminal) -> bool:
    return asyncio.run(run_session(service, terminal))


def test_messages_share_one_identity_and_responses_are_shown(logged):
    service, terminal = FakeChatService(), FakeTerminal(["um", " dois "])

    assert run(service, terminal)

    assert terminal.events == [
        ("resposta", "re: um"),
        ("resposta", "re:  dois "),
        ("fim", ""),
    ]
    messages, identities = zip(*service.received)
    assert [message.content for message in messages] == ["um", " dois "]
    assert {message.role for message in messages} == {MessageRole.USER}
    assert isinstance(identities[0], ConversationId)
    assert identities[0] == identities[1]
    assert logged == []


def test_each_session_has_its_own_identity():
    service = FakeChatService()

    run(service, FakeTerminal(["um"]))
    run(service, FakeTerminal(["um"]))

    assert service.received[0][1] != service.received[1][1]


@pytest.mark.parametrize("end", [EOFError(), KeyboardInterrupt()])
def test_eof_and_ctrl_c_end_the_session_without_an_error(logged, end):
    terminal = FakeTerminal([end, "não lida"])

    assert run(FakeChatService(), terminal)

    assert terminal.kinds == ["fim"]
    assert logged == []


def test_invalid_input_is_explained_and_never_reaches_the_service():
    service = FakeChatService()
    terminal = FakeTerminal([InvalidInputError("motivo"), "um"])

    assert run(service, terminal)

    assert terminal.events[:2] == [("aviso", "motivo"), ("resposta", "re: um")]
    assert len(service.received) == 1


def test_isolated_failure_is_generic_and_the_session_continues(logged):
    failure = RuntimeError("SEGREDO")
    service = FakeChatService({"falhe": failure})
    terminal = FakeTerminal(["falhe", "um"])

    assert run(service, terminal)

    assert terminal.kinds == ["aviso", "resposta", "fim"]
    assert "SEGREDO" not in terminal.events[0][1]
    assert logged == [failure]
    # Sem nova tentativa automática, e com a mesma identidade.
    assert [message.content for message, _ in service.received] == ["falhe", "um"]
    assert service.received[0][1] == service.received[1][1]


def test_failure_already_recorded_by_the_pipeline_is_not_recorded_again(logged):
    terminal = FakeTerminal(["falhe"])

    assert run(FakeChatService({"falhe": PipelineStepError("x")}), terminal)

    assert terminal.kinds == ["aviso", "fim"]
    assert logged == []


def test_third_consecutive_failure_ends_the_session(logged):
    service = FakeChatService({"falhe": RuntimeError(), "etapa": PipelineStepError()})
    terminal = FakeTerminal(["falhe", "etapa", "falhe", "não lida"])

    assert not run(service, terminal)

    assert terminal.kinds == ["aviso"] * 3
    assert "encerrada" in terminal.events[-1][1]
    assert len(service.received) == 3


def test_a_response_resets_the_count_but_an_invalid_input_does_not(logged):
    failures = {"falhe": RuntimeError()}
    reset = FakeTerminal(["falhe", "falhe", "um", "falhe", "falhe"])
    invalid = FakeTerminal(["falhe", "falhe", InvalidInputError("x"), "falhe"])

    assert run(FakeChatService(failures), reset)
    assert not run(FakeChatService(failures), invalid)


def test_cancellation_is_not_treated_as_a_failure(logged):
    terminal = FakeTerminal(["pare"])

    with pytest.raises(asyncio.CancelledError):
        run(FakeChatService({"pare": asyncio.CancelledError()}), terminal)

    assert terminal.events == []
    assert logged == []
