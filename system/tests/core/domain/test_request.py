from dataclasses import FrozenInstanceError

import pytest

from core.domain.message import Message, MessageRole
from core.domain.request import Request


MESSAGE = Message(content="Olá", role=MessageRole.USER)


def test_request_carries_message_and_optional_interaction_id():
    assert Request(message=MESSAGE).message is MESSAGE
    assert Request(message=MESSAGE).interaction_id is None
    assert Request(message=MESSAGE, interaction_id="abc").interaction_id == "abc"


@pytest.mark.parametrize("interaction_id", ["", "   "])
def test_request_rejects_empty_interaction_id(interaction_id):
    with pytest.raises(ValueError):
        Request(message=MESSAGE, interaction_id=interaction_id)


def test_request_is_immutable():
    request = Request(message=MESSAGE)

    with pytest.raises(FrozenInstanceError):
        request.interaction_id = "abc"
