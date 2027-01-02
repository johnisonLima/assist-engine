import ast
import sys
from pathlib import Path

import core


CORE_ROOT = Path(core.__file__).parent
FORBIDDEN = {
    "openai",
    "sqlite3",
    "aiosqlite",
    "infrastructure",
    "composition_root",
    "modules",
    "application",
    "fastapi",
    "starlette",
    "pydantic",
    "pydantic_core",
    "uvicorn",
}


def test_core_does_not_import_infrastructure_or_sdk():
    imported: set[str] = set()

    for path in CORE_ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

    assert "core" in imported
    assert not imported & FORBIDDEN


def test_domain_does_not_import_other_core_layers():
    imported: set[str] = set()

    for path in (CORE_ROOT / "domain").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # Um import relativo não teria o caminho completo verificado.
                assert node.level == 0
                imported.add(node.module)

    core_imports = {name for name in imported if name.split(".")[0] == "core"}

    assert core_imports
    assert all(name.startswith("core.domain.") for name in core_imports)


def test_only_memory_components_know_the_memory_provider():
    importers = set()

    for path in CORE_ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                names = {f"{node.module}.{alias.name}" for alias in node.names}
            elif isinstance(node, ast.Import):
                names = {alias.name for alias in node.names}
            else:
                continue

            if any(name.startswith("core.memory.memory_provider") for name in names):
                importers.add(path.relative_to(CORE_ROOT).parts[0])

    assert importers == {"memory"}


def test_knowledge_contracts_do_not_import_other_core_layers():
    imported: set[str] = set()

    for path in (CORE_ROOT / "knowledge").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # Um import relativo não teria o caminho completo verificado.
                assert node.level == 0
                imported.add(node.module)

    assert imported
    # Sem dependência de outra camada, também não há como formar um ciclo.
    assert all(
        name.startswith("core.knowledge.")
        or name.split(".")[0] in sys.stdlib_module_names
        for name in imported
    )


def test_only_the_ai_layer_may_know_the_knowledge_contracts():
    importers = set()

    for path in CORE_ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                names = {f"{node.module}.{alias.name}" for alias in node.names}
            elif isinstance(node, ast.Import):
                names = {alias.name for alias in node.names}
            else:
                continue

            if any(name.startswith("core.knowledge") for name in names):
                importers.add(path.relative_to(CORE_ROOT).parts[0])

    assert importers <= {"knowledge", "ai"}
