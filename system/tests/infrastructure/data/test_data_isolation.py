import ast
import sys
from pathlib import Path

import pytest

from infrastructure import data


FILES = sorted(Path(data.__file__).parent.glob("*.py"))
PERSISTENCE = {"sqlite3", "aiosqlite", "infrastructure.sqlite_connection"}


def imported_modules(path: Path) -> set[str]:
    imported: set[str] = set()

    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # Um import relativo não teria o caminho completo verificado.
            assert node.level == 0
            imported.add(node.module)

    return imported


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_providers_depend_only_on_the_domain_and_the_shared_connection(path):
    # Core, Tools, Memory, Knowledge e a Composition Root ficam fora.
    assert {
        name
        for name in imported_modules(path)
        if name.split(".")[0] not in sys.stdlib_module_names
        and not name.startswith("modules.orders.")
        and name
        not in {"infrastructure.sqlite_connection", "infrastructure.data.validation"}
    } == set()


def test_only_the_sqlite_provider_knows_the_persistence_technology():
    assert {path.stem for path in FILES if imported_modules(path) & PERSISTENCE} == {
        "sqlite_order_repository"
    }
