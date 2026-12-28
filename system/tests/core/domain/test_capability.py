from dataclasses import FrozenInstanceError

import pytest

from core.domain.capability import CapabilityIntent, CapabilityKey


KEY = CapabilityKey("orders.lookup")


def test_capability_key_is_a_string_at_runtime():
    assert KEY == "orders.lookup"
    assert isinstance(KEY, str)


def test_capability_intent_keeps_key_and_opaque_payload():
    payload = {"order": object()}

    intent = CapabilityIntent(capability_key=KEY, payload=payload)

    assert intent.capability_key == KEY
    assert intent.payload is payload


def test_capability_intent_requires_payload():
    with pytest.raises(TypeError):
        CapabilityIntent(capability_key=KEY)


def test_capability_intent_accepts_explicit_none_payload():
    assert CapabilityIntent(capability_key=KEY, payload=None).payload is None


@pytest.mark.parametrize("field", ["capability_key", "payload"])
def test_capability_intent_is_immutable(field):
    intent = CapabilityIntent(capability_key=KEY, payload="dados")

    with pytest.raises(FrozenInstanceError):
        setattr(intent, field, "outro")


def test_capability_intent_is_generic_at_runtime():
    intent = CapabilityIntent[object](capability_key=KEY, payload=1)

    assert intent == CapabilityIntent(capability_key=KEY, payload=1)
