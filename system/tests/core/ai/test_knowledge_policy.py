from dataclasses import MISSING, FrozenInstanceError, fields

import pytest

from core.ai.knowledge_policy import KnowledgeMode, KnowledgePolicy


VALID = {
    "mode": KnowledgeMode.STRICT_GROUNDED,
    "limit": 3,
    "max_content_length": 1000,
    "max_sources_length": 200,
}
LIMITS = ["limit", "max_content_length", "max_sources_length"]


def test_only_the_approved_modes_exist():
    assert set(KnowledgeMode.__members__) == {
        "STRICT_GROUNDED",
        "CONVERSATIONAL_WITH_NOTICE",
    }


@pytest.mark.parametrize("mode", list(KnowledgeMode))
def test_valid_policy_keeps_its_values(mode):
    policy = KnowledgePolicy(**{**VALID, "mode": mode})

    assert policy.mode is mode
    assert (policy.limit, policy.max_content_length, policy.max_sources_length) == (
        3,
        1000,
        200,
    )


@pytest.mark.parametrize("name", LIMITS)
def test_minimum_limit_is_one(name):
    assert getattr(KnowledgePolicy(**{**VALID, name: 1}), name) == 1


@pytest.mark.parametrize("mode", ["STRICT_GROUNDED", "strict_grounded", None, 1])
def test_mode_must_be_a_knowledge_mode(mode):
    with pytest.raises(TypeError, match="mode"):
        KnowledgePolicy(**{**VALID, "mode": mode})


@pytest.mark.parametrize("name", LIMITS)
@pytest.mark.parametrize("value", [True, False, 1.0, "1", None])
def test_limits_must_be_integers(name, value):
    with pytest.raises(TypeError, match=f"{name} must be an integer"):
        KnowledgePolicy(**{**VALID, name: value})


@pytest.mark.parametrize("name", LIMITS)
@pytest.mark.parametrize("value", [0, -1])
def test_limits_must_be_positive(name, value):
    with pytest.raises(ValueError, match=f"{name} must be at least 1"):
        KnowledgePolicy(**{**VALID, name: value})


@pytest.mark.parametrize("name", list(VALID))
def test_policy_is_immutable_and_has_no_defaults(name):
    with pytest.raises(FrozenInstanceError):
        setattr(KnowledgePolicy(**VALID), name, VALID[name])

    [field] = [item for item in fields(KnowledgePolicy) if item.name == name]
    assert field.default is MISSING and field.default_factory is MISSING
