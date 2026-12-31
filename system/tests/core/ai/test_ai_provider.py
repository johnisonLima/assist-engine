import pytest

from core.ai.ai_provider import (
    AIProviderFinishReason,
    AIProviderMessage,
    AIProviderMessageRole,
    AIProviderRequest,
    AIProviderResponse,
)
from core.domain.message import MessageRole


USER_MESSAGE = AIProviderMessage(role=AIProviderMessageRole.USER, content="Olá")
ASSISTANT_MESSAGE = AIProviderMessage(
    role=AIProviderMessageRole.ASSISTANT, content="Oi"
)
SYSTEM_MESSAGE = AIProviderMessage(
    role=AIProviderMessageRole.SYSTEM, content="Responda em português."
)


def test_system_role_belongs_only_to_the_provider_contract():
    assert {role.value for role in AIProviderMessageRole} == {
        "system",
        "user",
        "assistant",
    }
    assert {role.value for role in MessageRole} == {"user", "assistant"}


@pytest.mark.parametrize("role", list(AIProviderMessageRole))
def test_message_accepts_contract_roles(role):
    assert AIProviderMessage(role=role, content="Olá").role is role


@pytest.mark.parametrize("role", ["system", "user", None])
def test_message_rejects_invalid_role(role):
    with pytest.raises(TypeError):
        AIProviderMessage(role=role, content="Olá")


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_message_rejects_empty_content(content):
    with pytest.raises(ValueError):
        AIProviderMessage(role=AIProviderMessageRole.USER, content=content)


@pytest.mark.parametrize("content", [None, b"bytes", 1, ["Olá"]])
def test_message_rejects_non_textual_content(content):
    with pytest.raises(TypeError):
        AIProviderMessage(role=AIProviderMessageRole.USER, content=content)


def test_request_rejects_empty_messages():
    with pytest.raises(ValueError):
        AIProviderRequest(messages=())


def test_request_rejects_items_outside_contract():
    with pytest.raises(TypeError):
        AIProviderRequest(messages=({"role": "user", "content": "Olá"},))


def test_request_preserves_order_and_is_isolated_from_source_list():
    reply = AIProviderMessage(role=AIProviderMessageRole.ASSISTANT, content="Oi")
    source = [USER_MESSAGE, reply]

    request = AIProviderRequest(messages=source)
    source.clear()

    assert request.messages == (USER_MESSAGE, reply)


@pytest.mark.parametrize(
    "messages",
    [
        (USER_MESSAGE,),
        (USER_MESSAGE, ASSISTANT_MESSAGE, USER_MESSAGE),
        (SYSTEM_MESSAGE, USER_MESSAGE),
        (SYSTEM_MESSAGE, USER_MESSAGE, ASSISTANT_MESSAGE, USER_MESSAGE),
    ],
)
def test_request_accepts_optional_leading_system_message(messages):
    assert AIProviderRequest(messages=messages).messages == messages


@pytest.mark.parametrize(
    "messages, error",
    [
        ((SYSTEM_MESSAGE, SYSTEM_MESSAGE, USER_MESSAGE), "at most one"),
        ((SYSTEM_MESSAGE, USER_MESSAGE, SYSTEM_MESSAGE), "at most one"),
        ((USER_MESSAGE, SYSTEM_MESSAGE), "must be the first"),
        ((USER_MESSAGE, SYSTEM_MESSAGE, USER_MESSAGE), "must be the first"),
        ((SYSTEM_MESSAGE,), "non-SYSTEM"),
    ],
)
def test_request_rejects_invalid_system_messages(messages, error):
    with pytest.raises(ValueError, match=error):
        AIProviderRequest(messages=messages)


@pytest.mark.parametrize("content", [None, "", "   ", "Olá"])
def test_response_accepts_optional_content(content):
    response = AIProviderResponse(
        content=content, finish_reason=AIProviderFinishReason.COMPLETED
    )

    assert response.content == content


@pytest.mark.parametrize("content", [b"bytes", 1, ["Olá"]])
def test_response_rejects_non_textual_content(content):
    with pytest.raises(TypeError):
        AIProviderResponse(
            content=content, finish_reason=AIProviderFinishReason.COMPLETED
        )


def test_response_requires_finish_reason():
    with pytest.raises(TypeError):
        AIProviderResponse(content="Olá")


@pytest.mark.parametrize("finish_reason", [None, "stop", "completed"])
def test_response_rejects_invalid_finish_reason(finish_reason):
    with pytest.raises(TypeError):
        AIProviderResponse(content="Olá", finish_reason=finish_reason)
