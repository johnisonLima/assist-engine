from dataclasses import dataclass

from core.tools.contracts import ParameterSpec, RetryPolicy, Tool


class ToolContractError(Exception):
    """Raised when a Tool or its configuration violates the approved contracts."""


@dataclass(frozen=True)
class ToolMetadata:
    """Metadados já validados, lidos uma única vez da Tool."""

    tool_id: str
    parameters_spec: tuple[ParameterSpec, ...]
    is_retry_safe: bool
    retry_policy: RetryPolicy


def read_tool_metadata(tool: Tool) -> ToolMetadata:
    """Lê e valida os metadados declarados por uma Tool."""
    try:
        metadata = ToolMetadata(
            tool_id=tool.tool_id,
            parameters_spec=tool.parameters_spec,
            is_retry_safe=tool.is_retry_safe,
            retry_policy=tool.retry_policy,
        )
        execute = tool.execute
    except AttributeError as exc:
        raise ToolContractError("Tool does not declare every required member.") from exc

    if not isinstance(metadata.tool_id, str) or not metadata.tool_id.strip():
        raise ToolContractError("Tool tool_id must be non-empty text.")

    _validate_parameters_spec(metadata.parameters_spec)

    if not isinstance(metadata.is_retry_safe, bool):
        raise ToolContractError("Tool is_retry_safe must be a boolean.")

    if not isinstance(metadata.retry_policy, RetryPolicy):
        raise ToolContractError("Tool retry_policy must be a RetryPolicy.")

    if not callable(execute):
        raise ToolContractError("Tool execute must be callable.")

    return metadata


def _validate_parameters_spec(parameters_spec: object) -> None:
    if not isinstance(parameters_spec, tuple) or not all(
        isinstance(spec, ParameterSpec) for spec in parameters_spec
    ):
        raise ToolContractError(
            "Tool parameters_spec must be a tuple of ParameterSpec."
        )

    names = {spec.name for spec in parameters_spec}

    if len(names) != len(parameters_spec):
        raise ToolContractError("Tool parameters_spec cannot repeat parameter names.")
