from types import SimpleNamespace

import pytest

from core.tools.contracts import ParameterSpec, RetryPolicy, ToolSuccessResult
from core.tools.metadata import ToolContractError
from core.tools.registry import InMemoryToolRegistry


async def execute(parameters):
    return ToolSuccessResult()


def make_tool(**overrides):
    members = {
        "tool_id": "test.tool",
        "parameters_spec": (ParameterSpec("text", str),),
        "is_retry_safe": False,
        "retry_policy": RetryPolicy(),
        "execute": execute,
    }
    return SimpleNamespace(**{**members, **overrides})


def test_registry_returns_registered_tools():
    registry = InMemoryToolRegistry()
    first, second = make_tool(tool_id="first"), make_tool(tool_id="second")

    registry.register(first)
    registry.register(second)

    assert registry.get("first") is first
    assert registry.get("second") is second


@pytest.mark.parametrize("tool_id", ["missing", "", "   "])
def test_registry_returns_none_for_unregistered_id(tool_id):
    registry = InMemoryToolRegistry()
    registry.register(make_tool())

    assert registry.get(tool_id) is None


def test_registry_rejects_duplicate_and_keeps_the_original():
    registry = InMemoryToolRegistry()
    original = make_tool()
    registry.register(original)

    with pytest.raises(ValueError):
        registry.register(make_tool())

    assert registry.get("test.tool") is original


@pytest.mark.parametrize(
    "overrides",
    [
        {"tool_id": ""},
        {"tool_id": "   "},
        {"tool_id": None},
        {"tool_id": 1},
        {"parameters_spec": None},
        {"parameters_spec": [ParameterSpec("text", str)]},
        {"parameters_spec": ("text",)},
        {"parameters_spec": (ParameterSpec("a", str), ParameterSpec("a", int))},
        {"is_retry_safe": 1},
        {"is_retry_safe": None},
        {"retry_policy": None},
        {"retry_policy": {"enabled": True}},
        {"execute": None},
    ],
)
def test_registry_rejects_invalid_metadata(overrides):
    registry = InMemoryToolRegistry()

    with pytest.raises(ToolContractError):
        registry.register(make_tool(**overrides))

    assert registry.get("test.tool") is None


@pytest.mark.parametrize(
    "member",
    ["tool_id", "parameters_spec", "is_retry_safe", "retry_policy", "execute"],
)
def test_registry_rejects_tool_without_required_member(member):
    tool = make_tool()
    delattr(tool, member)

    with pytest.raises(ToolContractError):
        InMemoryToolRegistry().register(tool)
