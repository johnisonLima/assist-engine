"""Detecta módulos de `src/` que ficariam fora de uma instalação não editável."""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    # Instalado com o próprio pytest nesta versão do Python.
    import tomli as tomllib


PROJECT = Path(__file__).parents[1]
SOURCE = PROJECT / "src"


def source_files() -> set[str]:
    """Arquivos esperados no pacote, com caminhos relativos a `src/`."""
    return {
        path.relative_to(SOURCE).as_posix()
        for path in SOURCE.rglob("*.py")
        # `src/` é somente o diretório de origem, não um pacote instalado.
        if path != SOURCE / "__init__.py"
    }


def static_files() -> set[str]:
    """Arquivos da interface web esperados no pacote (ADR-037)."""
    return {
        path.relative_to(SOURCE).as_posix()
        for path in (SOURCE / "infrastructure/http/static").iterdir()
    }


def test_every_top_level_module_is_declared():
    with (PROJECT / "pyproject.toml").open("rb") as file:
        declared = tomllib.load(file)["tool"]["setuptools"]["py-modules"]

    modules = {Path(name).stem for name in source_files() if "/" not in name}

    assert {"composition_root", "main"} <= modules
    assert sorted(declared) == sorted(modules)


def test_every_package_has_an_init_file():
    # Sem ele, a instalação e os imports dependeriam de pacotes implícitos.
    directories = {SOURCE / name for name in source_files()}

    assert {
        path.parent for path in directories if path.parent != SOURCE
    } == {path.parent for path in directories if path.name == "__init__.py"}


def test_wheel_contains_every_source_file(tmp_path):
    # O pip constrói em um ambiente temporário, com as dependências de build que o
    # projeto declara. Precisa de rede ou do cache do pip; sem eles, o teste falha.
    project = tmp_path / "project"
    project.mkdir()
    shutil.copy(PROJECT / "pyproject.toml", project)
    shutil.copytree(
        SOURCE,
        project / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"),
    )

    build = subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "-w", tmp_path, project],
        capture_output=True,
        text=True,
    )
    assert build.returncode == 0, build.stdout + build.stderr

    (wheel,) = tmp_path.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        contents = {name: archive.read(name) for name in static_files() & set(names)}
    packaged = {name for name in names if name.endswith(".py")}
    assert packaged == source_files()
    # Os metadados do wheel são os únicos outros arquivos.
    others = {name for name in names if ".dist-info/" not in name} - packaged
    assert others == static_files()
    assert contents == {name: (SOURCE / name).read_bytes() for name in static_files()}
