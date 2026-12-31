import ast
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

import infrastructure.knowledge
from core.knowledge.knowledge_retriever import (
    KnowledgeEvidence,
    KnowledgeRetrievalResult,
)
from infrastructure.knowledge.exceptions import KnowledgeIngestionError
from infrastructure.knowledge.ingestion import (
    KnowledgeIngestionConfig,
    ingest_documents,
)


@pytest.fixture
def root(tmp_path) -> Path:
    if sys.platform != "linux":
        pytest.skip("a abertura segura da ingestão é suportada somente em Linux")

    return tmp_path


def test_documents_become_ordered_evidences(root):
    (root / "sub").mkdir()
    (root / "sub" / "b.txt").write_text("curto")
    (root / "a.md").write_text("aaaa" + " " * 12 + "bbbb")

    evidences = ingest_documents(KnowledgeIngestionConfig(root, 4, 0))

    # A janela descartada não deixa lacuna nas posições.
    assert evidences == (
        KnowledgeEvidence("a.md#0", "a.md", "a", "a.md", "aaaa", 0),
        KnowledgeEvidence("a.md#1", "a.md", "a", "a.md", "bbbb", 1),
        KnowledgeEvidence("sub/b.txt#0", "sub/b.txt", "b", "sub/b.txt", "curt", 0),
        KnowledgeEvidence("sub/b.txt#1", "sub/b.txt", "b", "sub/b.txt", "o", 1),
    )


def test_result_is_deterministic_and_accepted_by_the_core_contract(root):
    text = "Primeiro parágrafo com texto.\n\nSegundo parágrafo, maior que o primeiro.\n"
    for name in ("a.md", "a.md#0.md", "b.txt"):
        (root / name).write_text(text * 20)
    config = KnowledgeIngestionConfig(root, 100, 30)

    evidences = ingest_documents(config)

    assert evidences == ingest_documents(config)
    assert max(len(item.content) for item in evidences) <= 100
    # O contrato rejeita chunk_id repetido e origem divergente.
    assert KnowledgeRetrievalResult(evidences).evidences == evidences


def test_invalid_document_leaves_no_partial_result(root):
    (root / "a.md").write_text("válido")
    (root / "b.md").write_bytes(b"\xff")

    with pytest.raises(KnowledgeIngestionError):
        ingest_documents(KnowledgeIngestionConfig(root, 10, 0))


def test_config_is_immutable_explicit_and_hides_the_root():
    config = KnowledgeIngestionConfig(Path("/SEGREDO"), 1000, 100)

    assert "SEGREDO" not in repr(config)
    with pytest.raises(FrozenInstanceError):
        config.overlap = 0
    with pytest.raises(TypeError):
        KnowledgeIngestionConfig(Path("/base"))


@pytest.mark.parametrize("root", ["/base", None, b"/base"])
def test_config_requires_a_path(root):
    with pytest.raises(TypeError, match="root"):
        KnowledgeIngestionConfig(root, 10, 0)


@pytest.mark.parametrize("name", ["SEGREDO\0", "SEGREDO\ud800"])
def test_config_rejects_an_invalid_path_without_exposing_it(name):
    with pytest.raises(ValueError) as caught:
        KnowledgeIngestionConfig(Path(name), 10, 0)

    assert "SEGREDO" not in str(caught.value)
    assert caught.value.__context__ is None


@pytest.mark.parametrize(
    ("chunk_size", "overlap", "error"),
    [(0, 0, ValueError), (10, 6, ValueError), (True, 0, TypeError)],
)
def test_config_validates_chunking(chunk_size, overlap, error):
    with pytest.raises(error):
        KnowledgeIngestionConfig(Path("/base"), chunk_size, overlap)


def test_ingestion_depends_only_on_the_knowledge_contracts():
    package = Path(infrastructure.knowledge.__file__).parent
    imported: set[str] = set()

    for path in package.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # Um import relativo não teria o caminho completo verificado.
                assert node.level == 0
                imported.add(node.module)

    assert "core.knowledge.knowledge_retriever" in imported
    assert all(
        name.startswith(("core.knowledge.", "infrastructure.knowledge."))
        or name.split(".")[0] in sys.stdlib_module_names
        for name in imported
    )
