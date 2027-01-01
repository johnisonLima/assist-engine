import ast
import sys
from pathlib import Path

import pytest

import modules


MODULES_ROOT = Path(modules.__file__).parent
DOMAINS = sorted(
    path.name
    for path in MODULES_ROOT.iterdir()
    if path.is_dir() and path.name != "__pycache__"
)

# Pertencem à biblioteca padrão, mas são tecnologia de persistência.
PERSISTENCE = {"sqlite3", "dbm", "shelve"}


def imported_modules(root: Path) -> set[str]:
    imported: set[str] = set()

    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # Um import relativo não teria o caminho completo verificado.
                assert node.level == 0
                imported.update(f"{node.module}.{alias.name}" for alias in node.names)

    return imported


def test_the_reference_domain_is_checked():
    assert "orders" in DOMAINS


@pytest.mark.parametrize("domain", DOMAINS)
def test_domain_depends_only_on_itself_the_core_and_the_standard_library(domain):
    imported = imported_modules(MODULES_ROOT / domain)
    allowed = (sys.stdlib_module_names - PERSISTENCE) | {"core"}

    assert imported
    # `modules.<outro domínio>`, infraestrutura e bibliotecas externas ficam fora.
    assert {
        name
        for name in imported
        if name.split(".")[0] not in allowed
        and not name.startswith(f"modules.{domain}.")
    } == set()
