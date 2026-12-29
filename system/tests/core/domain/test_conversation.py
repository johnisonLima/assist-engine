from dataclasses import FrozenInstanceError

import pytest

from core.domain.conversation import ConversationId


@pytest.mark.parametrize("value", ["whatsapp:+5511999999999", " abc "])
def test_conversation_id_preserves_the_received_value(value):
    # A identidade é opaca: nem os espaços externos são normalizados.
    assert ConversationId(value).value == value


@pytest.mark.parametrize("value", ["", "   ", "\n\t"])
def test_conversation_id_rejects_empty_value(value):
    with pytest.raises(ValueError):
        ConversationId(value)


@pytest.mark.parametrize("value", [None, 1, b"abc"])
def test_conversation_id_rejects_non_textual_value(value):
    with pytest.raises(TypeError):
        ConversationId(value)


def test_conversation_id_is_not_generated_automatically():
    with pytest.raises(TypeError):
        ConversationId()


def test_conversation_id_is_compared_by_value():
    assert ConversationId("a") == ConversationId("a")
    assert ConversationId("a") != ConversationId("b")
    assert ConversationId("a") != "a"
    assert {ConversationId("a"): 1}[ConversationId("a")] == 1


def test_conversation_id_is_immutable():
    conversation_id = ConversationId("a")

    with pytest.raises(FrozenInstanceError):
        conversation_id.value = "b"
