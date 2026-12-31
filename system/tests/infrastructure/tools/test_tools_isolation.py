import ast
import sys
from pathlib import Path

import pytest

import composition_root
from infrastructure import tools


SOURCE_ROOT = Path(composition_root.__file__).parent
TOOL_FILES = sorted(Path(tools.__file__).parent.glob("*.py"))

# Pertencem à biblioteca padrão, mas são tecnologia de persistência.
PERSISTENCE = {"sqlite3", "dbm", "shelve"}
ALLOWED = ("core.domain.", "core.tools.", "modules.orders.", "infrastructure.tools.")


def module_name(path: Path) -> str:
    parts = path.relative_to(SOURCE_ROOT).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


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


SOURCES = {module_name(path): path for path in SOURCE_ROOT.rglob("*.py")}


def dependencies(module: str) -> set[str]:
    """Módulos do projeto importados, sejam citados inteiros ou por um membro."""
    names = imported_names(SOURCES[module])
    return {
        candidate
        for name in names
        for candidate in (name, name.rpartition(".")[0])
        if candidate in SOURCES
    }


@pytest.mark.parametrize("path", TOOL_FILES, ids=lambda path: path.stem)
def test_tools_depend_only_on_contracts(path):
    # Providers concretos, conexão, SQL e a Composition Root ficam fora.
    standard = sys.stdlib_module_names - PERSISTENCE

    assert {
        name
        for name in imported_names(path)
        if name.split(".")[0] not in standard and not name.startswith(ALLOWED)
    } == set()


def test_the_tool_knows_only_the_tool_contracts_and_the_domain():
    assert dependencies("infrastructure.tools.order_lookup_tool") == {
        "core.tools.contracts",
        "modules.orders.exceptions",
        "modules.orders.order",
        "modules.orders.order_repository",
    }


def test_only_the_composition_root_knows_the_concrete_tools():
    importers = {
        module
        for module in SOURCES
        if any(name.startswith("infrastructure.tools") for name in dependencies(module))
        and not module.startswith("infrastructure.tools")
    }

    assert importers == {"composition_root"}


def test_no_component_knows_the_concrete_order_providers():
    importers = {
        module
        for module in SOURCES
        if any(name.startswith("infrastructure.data") for name in dependencies(module))
        and not module.startswith("infrastructure.data")
    }

    # A Composition Root recebe o Provider pela porta.
    assert importers == set()


def test_project_modules_have_no_import_cycles():
    finished: set[str] = set()

    def visit(module: str, trail: tuple[str, ...]) -> None:
        assert module not in trail, " -> ".join((*trail, module))
        if module not in finished:
            for dependency in dependencies(module):
                visit(dependency, (*trail, module))
            finished.add(module)

    for module in SOURCES:
        visit(module, ())

    assert "composition_root" in finished
