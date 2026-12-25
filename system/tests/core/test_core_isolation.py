import ast
from pathlib import Path

import core


CORE_ROOT = Path(core.__file__).parent
FORBIDDEN = {"openai", "infrastructure", "composition_root"}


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
