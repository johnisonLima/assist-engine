import ast
import asyncio
import inspect
from pathlib import Path
from typing import get_type_hints
from unittest.mock import AsyncMock, create_autospec

import pytest

from core.tools import contracts, invocation
from core.tools.contracts import (
    RetryPolicy,
    ToolFailureResult,
    ToolInvocationPort,
    ToolResult,
    ToolSuccessResult,
)
from core.tools.invocation import ToolInvocationPortAdapter
from core.tools.metadata import ToolContractError
from core.tools.registry import InMemoryToolRegistry
from core.tools.runner import ToolRunner


SUCCESS = ToolSuccessResult(data={"value": 1})
FAILURE = ToolFailureResult("tool.busy", "Ocupada.", retryable=True)


def make_runner(**behavior):
    runner = create_autospec(ToolRunner, instance=True)
    runner.run = AsyncMock(**behavior)
    return runner


def imported_modules(module):
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    modules = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            modules.add(node.module)

    return modules


# Contrato


def test_port_exposes_only_individual_invocation():
    members = {name for name in vars(ToolInvocationPort) if not name.startswith("_")}
    parameters = inspect.signature(ToolInvocationPort.invoke).parameters

    assert members == {"invoke"}
    assert list(parameters) == ["self", "tool_id", "parameters"]
    assert inspect.iscoroutinefunction(ToolInvocationPort.invoke)
    assert get_type_hints(ToolInvocationPort.invoke)["return"] == ToolResult[object]


def test_adapter_implements_port_without_extending_its_surface():
    port: ToolInvocationPort = ToolInvocationPortAdapter(make_runner())

    assert isinstance(port, ToolInvocationPortAdapter)
    assert {name for name in dir(port) if not name.startswith("_")} == {"invoke"}


# Delegação


@pytest.mark.parametrize("result", [SUCCESS, FAILURE], ids=["success", "failure"])
def test_adapter_returns_the_runner_result_unchanged(result):
    runner = make_runner(return_value=result)

    returned = asyncio.run(ToolInvocationPortAdapter(runner).invoke("test.tool", {}))

    assert returned is result
    # Mesmo uma falha elegível não é repetida pelo Adapter.
    runner.run.assert_awaited_once()


@pytest.mark.parametrize(
    "tool_id, parameters",
    [("test.tool", {"text": "olá"}), ("", {}), (None, ["inválido"])],
    ids=["valid", "empty-id", "invalid"],
)
def test_adapter_forwards_arguments_without_validating(tool_id, parameters):
    runner = make_runner(return_value=SUCCESS)

    asyncio.run(ToolInvocationPortAdapter(runner).invoke(tool_id, parameters))

    runner.run.assert_awaited_once_with(tool_id, parameters)
    assert runner.run.await_args.args[1] is parameters


def test_adapter_awaits_the_runner():
    events = []

    async def run(tool_id, parameters):
        events.append("started")
        await asyncio.sleep(0)
        events.append("finished")
        return SUCCESS

    adapter = ToolInvocationPortAdapter(make_runner(side_effect=run))

    assert asyncio.run(adapter.invoke("test.tool", {})) is SUCCESS
    assert events == ["started", "finished"]


@pytest.mark.parametrize("error", [RuntimeError("falha"), ToolContractError("falha")])
def test_adapter_propagates_exceptions_without_retry(error):
    runner = make_runner(side_effect=error)

    with pytest.raises(type(error)) as caught:
        asyncio.run(ToolInvocationPortAdapter(runner).invoke("test.tool", {}))

    assert caught.value is error
    runner.run.assert_awaited_once()


def test_adapter_works_with_a_shared_runner():
    class EchoTool:
        tool_id = "test.echo"
        parameters_spec = (contracts.ParameterSpec("text", str),)
        is_retry_safe = False
        retry_policy = RetryPolicy()

        async def execute(self, parameters):
            return ToolSuccessResult(data=parameters["text"])

    registry = InMemoryToolRegistry()
    registry.register(EchoTool())
    runner = ToolRunner(registry)
    adapter = ToolInvocationPortAdapter(runner)

    async def use_both():
        parameters = {"text": "olá"}
        return (
            await adapter.invoke("test.echo", parameters),
            await runner.run("test.echo", parameters),
        )

    through_port, direct = asyncio.run(use_both())

    assert through_port == direct == ToolSuccessResult(data="olá")


# Isolamento


def test_adapter_depends_only_on_contracts_and_runner():
    imports = {name for name in imported_modules(invocation) if "core" in name}

    assert imports == {"core.tools.contracts", "core.tools.runner"}


def test_port_contract_does_not_depend_on_other_core_modules():
    assert not {name for name in imported_modules(contracts) if "core" in name}
