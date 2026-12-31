from dataclasses import FrozenInstanceError, dataclass, replace

import pytest

from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.context import Context
from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole


INTENT = CapabilityIntent(
    capability_key=CapabilityKey("orders.lookup"), payload={"order": 1}
)
CONVERSATION_ID = ConversationId("conversa")
ENTRIES = (
    MemoryEntry(role=MessageRole.USER, content="Olá", sequence=1),
    MemoryEntry(role=MessageRole.ASSISTANT, content="Oi", sequence=2),
)


def test_context_is_immutable():
    context = Context()

    with pytest.raises(FrozenInstanceError):
        context.value = "changed"


def test_context_has_no_intent_by_default():
    assert Context().capability_intent is None
    assert Context() == Context(capability_intent=None)


def test_context_carries_intent():
    assert Context(capability_intent=INTENT).capability_intent is INTENT


def test_context_intent_cannot_be_reassigned():
    context = Context(capability_intent=INTENT)

    with pytest.raises(FrozenInstanceError):
        context.capability_intent = None


def test_context_with_intent_is_derived_without_changing_the_original():
    original = Context()

    enriched = replace(original, capability_intent=INTENT)

    assert enriched.capability_intent is INTENT
    assert original.capability_intent is None


def test_context_subclass_can_declare_required_fields():
    @dataclass(frozen=True)
    class NamedContext(Context):
        name: str

    context = NamedContext("inicial", capability_intent=INTENT)

    assert context.name == "inicial"
    assert context.capability_intent is INTENT


def test_context_has_no_conversation_or_memory_by_default():
    context = Context(capability_intent=INTENT)

    assert context.conversation_id is None
    assert context.memory_entries == ()
    assert context.capability_intent is INTENT


def test_context_carries_conversation_and_memory():
    context = Context(conversation_id=CONVERSATION_ID, memory_entries=ENTRIES)

    assert context.conversation_id is CONVERSATION_ID
    assert context.memory_entries == ENTRIES
    assert context.capability_intent is None


def test_context_fields_are_keyword_only():
    with pytest.raises(TypeError):
        Context(CONVERSATION_ID)


def test_context_memory_is_a_tuple_isolated_from_the_source_list():
    source = list(ENTRIES)

    context = Context(memory_entries=source)
    source.clear()

    assert isinstance(context.memory_entries, tuple)
    assert context.memory_entries == ENTRIES


@pytest.mark.parametrize(
    "field, value", [("conversation_id", None), ("memory_entries", ())]
)
def test_context_conversation_and_memory_cannot_be_reassigned(field, value):
    context = Context(conversation_id=CONVERSATION_ID, memory_entries=ENTRIES)

    with pytest.raises(FrozenInstanceError):
        setattr(context, field, value)


def test_context_with_memory_is_derived_without_changing_the_original():
    original = Context(capability_intent=INTENT, conversation_id=CONVERSATION_ID)

    enriched = replace(original, memory_entries=ENTRIES)

    assert enriched.memory_entries == ENTRIES
    assert enriched.conversation_id is CONVERSATION_ID
    assert enriched.capability_intent is INTENT
    assert original.memory_entries == ()


def test_context_subclass_carries_conversation_and_memory():
    @dataclass(frozen=True)
    class NamedContext(Context):
        name: str

    context = NamedContext(
        "inicial", conversation_id=CONVERSATION_ID, memory_entries=list(ENTRIES)
    )

    assert context.name == "inicial"
    assert context.conversation_id is CONVERSATION_ID
    assert context.memory_entries == ENTRIES
