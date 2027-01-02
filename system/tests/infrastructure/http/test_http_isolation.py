import ast
import sys
from pathlib import Path

import pytest

import composition_root


SOURCE_ROOT = Path(composition_root.__file__).parent
SOURCES = {
    path.relative_to(SOURCE_ROOT).as_posix(): path
    for path in SOURCE_ROOT.rglob("*.py")
}
HTTP_FILES = sorted(name for name in SOURCES if name.startswith("infrastructure/http/"))
WEB_LIBRARIES = {"fastapi", "starlette", "pydantic", "pydantic_core", "uvicorn"}
ALLOWED = ("application.", "core.domain.", "infrastructure.http.")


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


@pytest.mark.parametrize("name", HTTP_FILES)
def test_http_depends_only_on_the_application_boundary_and_domain_models(name):
    # Orchestrator, Composition Root e implementações concretas ficam fora.
    external = sys.stdlib_module_names | WEB_LIBRARIES

    assert {
        imported
        for imported in imported_names(SOURCES[name])
        if imported.split(".")[0] not in external and not imported.startswith(ALLOWED)
    } == set()


def test_http_knows_only_the_application_boundary():
    imported = set().union(*(imported_names(SOURCES[name]) for name in HTTP_FILES))

    assert {name for name in imported if name.startswith("application.")} == {
        "application.chat_service.IChatService",
        "application.failures.has_primary_record",
    }


def test_only_http_and_the_entry_point_know_the_web_libraries():
    importers = {
        name
        for name, path in SOURCES.items()
        for imported in imported_names(path)
        if imported.split(".")[0] in WEB_LIBRARIES
        or f"{imported}.".startswith("infrastructure.http.")
    }

    # Inclui a Composition Root: sem `[api]`, o motor continua importável.
    assert "main.py" in importers
    assert all(
        name == "main.py" or name.startswith("infrastructure/http/")
        for name in importers
    )


def test_schemas_know_only_the_response_model():
    imported = imported_names(SOURCES["infrastructure/http/schemas.py"])
    external = sys.stdlib_module_names | {"pydantic", "pydantic_core"}

    # Nem o framework, nem as variantes de Result, nem a Application Layer.
    assert {name for name in imported if name.split(".")[0] not in external} == {
        "core.domain.response.Response"
    }


def test_web_interface_delivery_knows_only_the_framework():
    # Nem a Application Layer, nem o domínio, nem a rota do chat (ADR-037).
    imported = imported_names(SOURCES["infrastructure/http/web.py"])

    assert {name.split(".")[0] for name in imported} == {"fastapi", "pathlib"}
