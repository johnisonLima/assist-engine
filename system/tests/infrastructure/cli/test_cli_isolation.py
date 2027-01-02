import ast
import sys
from pathlib import Path

import pytest

import composition_root


SOURCE_ROOT = Path(composition_root.__file__).parent
CLI_FILES = {
    path.relative_to(SOURCE_ROOT).as_posix(): path
    for path in (SOURCE_ROOT / "infrastructure" / "cli").rglob("*.py")
}
ENTRY_POINT = "infrastructure/cli/__main__.py"


def imported_names(path: Path) -> set[str]:
    imported: set[str] = set()

    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # Um import relativo não teria o caminho completo verificado.
            assert node.level == 0
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)

    return imported


@pytest.mark.parametrize("name", sorted(CLI_FILES))
def test_cli_depends_only_on_its_boundary_and_the_standard_library(name):
    # Orchestrator, Result, HTTP, Providers e bibliotecas externas ficam fora.
    allowed = {
        "application.chat_service.IChatService",
        "application.failures.has_primary_record",
        "core.domain.conversation.ConversationId",
        "core.domain.message.Message",
        "core.domain.message.MessageRole",
    }
    if name == ENTRY_POINT:
        allowed.add("composition_root.open_chat_service")

    assert {
        imported
        for imported in imported_names(CLI_FILES[name])
        if imported.split(".")[0] not in sys.stdlib_module_names
        and not imported.startswith("infrastructure.cli.")
    } <= allowed


def test_nothing_else_depends_on_the_cli():
    importers = {
        path.relative_to(SOURCE_ROOT).as_posix()
        for path in SOURCE_ROOT.rglob("*.py")
        for imported in imported_names(path)
        if f"{imported}.".startswith("infrastructure.cli.")
    }

    assert importers <= CLI_FILES.keys()
