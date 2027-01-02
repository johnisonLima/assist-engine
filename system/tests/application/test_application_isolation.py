import ast
import sys
from pathlib import Path

import application


def test_application_depends_only_on_the_core_and_the_standard_library():
    imported: set[str] = set()

    for path in Path(application.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # Um import relativo não teria o caminho completo verificado.
                assert node.level == 0
                imported.add(node.module)

    allowed = (sys.stdlib_module_names - {"http"}) | {"application", "core"}

    assert "core.application.orchestrator" in imported
    assert {name for name in imported if name.split(".")[0] not in allowed} == set()
