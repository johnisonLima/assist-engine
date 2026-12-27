from dataclasses import FrozenInstanceError, dataclass, replace

import pytest

from core.domain.capability import CapabilityIntent, CapabilityKey
from core.domain.context import Context


INTENT = CapabilityIntent(
    capability_key=CapabilityKey("orders.lookup"), payload={"order": 1}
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
