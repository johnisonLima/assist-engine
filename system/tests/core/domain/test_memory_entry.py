from dataclasses import FrozenInstanceError, fields

import pytest

from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole


@pytest.mark.parametrize("role", list(MessageRole))
def test_memory_entry_preserves_values_for_each_role(role):
    entry = MemoryEntry(role=role, content=" Olá ", sequence=7)

    assert entry.role is role
    assert entry.content == " Olá "
    assert entry.sequence == 7


def test_memory_entry_has_no_sequence_before_being_stored():
    assert MemoryEntry(role=MessageRole.USER, content="Olá").sequence is None


def test_memory_entry_declares_only_approved_fields():
    assert [f.name for f in fields(MemoryEntry)] == ["role", "content", "sequence"]


@pytest.mark.parametrize("role", ["user", "system", None])
def test_memory_entry_rejects_invalid_role(role):
    with pytest.raises(TypeError):
        MemoryEntry(role=role, content="Olá")


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_memory_entry_rejects_empty_content(content):
    with pytest.raises(ValueError):
        MemoryEntry(role=MessageRole.USER, content=content)


@pytest.mark.parametrize("content", [None, b"bytes", 1])
def test_memory_entry_rejects_non_textual_content(content):
    with pytest.raises(TypeError):
        MemoryEntry(role=MessageRole.USER, content=content)


@pytest.mark.parametrize("sequence", ["1", 1.0, True])
def test_memory_entry_rejects_non_integer_sequence(sequence):
    with pytest.raises(TypeError):
        MemoryEntry(role=MessageRole.USER, content="Olá", sequence=sequence)


@pytest.mark.parametrize(
    "field, value",
    [("role", MessageRole.ASSISTANT), ("content", "Outro"), ("sequence", 2)],
)
def test_memory_entry_is_immutable(field, value):
    entry = MemoryEntry(role=MessageRole.USER, content="Olá", sequence=1)

    with pytest.raises(FrozenInstanceError):
        setattr(entry, field, value)
