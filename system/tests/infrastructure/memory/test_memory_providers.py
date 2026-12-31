"""Comportamento observável exigido de todo `IMemoryProvider` (ADR-027)."""

import asyncio
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import pytest

from core.domain.conversation import ConversationId
from core.domain.memory_entry import MemoryEntry
from core.domain.message import MessageRole
from core.memory.exceptions import MemoryProviderError
from core.memory.memory_provider import IMemoryProvider
from infrastructure.memory import in_memory_provider
from infrastructure.memory.in_memory_provider import InMemoryMemoryProvider
from infrastructure.memory.sqlite_provider import SQLiteMemoryProvider


CONVERSATION = ConversationId("conversa")
OTHER = ConversationId("outra")
ALL = 10_000


def user(content: str, sequence: int | None = None) -> MemoryEntry:
    return MemoryEntry(role=MessageRole.USER, content=content, sequence=sequence)


def assistant(content: str, sequence: int | None = None) -> MemoryEntry:
    return MemoryEntry(role=MessageRole.ASSISTANT, content=content, sequence=sequence)


def turn(name: object) -> tuple[MemoryEntry, ...]:
    return (user(f"{name}:pergunta"), assistant(f"{name}:resposta"))


@dataclass(frozen=True)
class Scenario:
    provider: IMemoryProvider
    new_provider: Callable[[], IMemoryProvider]
    # Faz falhar a gravação da segunda entrada de um conjunto.
    break_second_entry: Callable[[], None]

    def append(self, *entries: MemoryEntry, to: ConversationId = CONVERSATION) -> None:
        asyncio.run(self.provider.append_entries(to, entries))

    def read(
        self, limit: int = ALL, of: ConversationId = CONVERSATION
    ) -> tuple[MemoryEntry, ...]:
        return asyncio.run(self.provider.get_entries(of, limit))


@pytest.fixture(params=["in_memory", "sqlite"])
def scenario(request, tmp_path, monkeypatch) -> Scenario:
    if request.param == "in_memory":

        def break_replace() -> None:
            calls = []

            def failing_replace(entry: MemoryEntry, **changes: object) -> MemoryEntry:
                calls.append(entry)
                if len(calls) == 2:
                    raise RuntimeError("falha simulada")
                return replace(entry, **changes)

            monkeypatch.setattr(in_memory_provider, "replace", failing_replace)

        return Scenario(
            InMemoryMemoryProvider(), InMemoryMemoryProvider, break_replace
        )

    path = tmp_path / "memory.db"

    def break_insert() -> None:
        connection = sqlite3.connect(path)
        connection.execute(
            "CREATE TRIGGER fail_second BEFORE INSERT ON memory_entries "
            "WHEN NEW.role = 'assistant' BEGIN SELECT RAISE(ABORT, 'falha'); END"
        )
        connection.close()

    return Scenario(
        SQLiteMemoryProvider(path),
        lambda: SQLiteMemoryProvider(tmp_path / "other.db"),
        break_insert,
    )


# Gravação e leitura


def test_unknown_conversation_has_no_entries(scenario):
    assert scenario.read() == ()


def test_single_entry_is_stored_with_assigned_sequence(scenario):
    scenario.append(user(" Olá\n'mundo' 🙂\0"))

    assert scenario.read() == (user(" Olá\n'mundo' 🙂\0", 1),)


def test_entries_keep_the_received_order_across_operations(scenario):
    scenario.append(user("a"), assistant("b"))
    scenario.append(user("c"))

    assert scenario.read() == (user("a", 1), assistant("b", 2), user("c", 3))


def test_empty_set_has_no_effect(scenario):
    scenario.append(user("a"))
    scenario.append()
    scenario.append(user("b"))

    assert scenario.read() == (user("a", 1), user("b", 2))


def test_conversations_are_isolated(scenario):
    scenario.append(user("a"), assistant("b"))
    scenario.append(user("x"), to=OTHER)
    scenario.append(user("c"))

    assert scenario.read() == (user("a", 1), assistant("b", 2), user("c", 3))
    assert scenario.read(of=OTHER) == (user("x", 1),)


@pytest.mark.parametrize("similar", ["Conversa", "conversa ", "conversa%", "conv"])
def test_similar_identities_are_distinct_conversations(scenario, similar):
    scenario.append(user("a"))

    assert scenario.read(of=ConversationId(similar)) == ()


def test_providers_do_not_share_entries(scenario):
    scenario.append(user("a"))

    other = scenario.new_provider()

    assert asyncio.run(other.get_entries(CONVERSATION, ALL)) == ()


# Limite


def test_limit_selects_the_latest_entries_in_chronological_order(scenario):
    for number in range(1, 4):
        scenario.append(*turn(number))

    entries = scenario.read(limit=3)

    assert [entry.sequence for entry in entries] == [4, 5, 6]
    assert [entry.content for entry in entries] == [
        "2:resposta",
        "3:pergunta",
        "3:resposta",
    ]


@pytest.mark.parametrize("limit", [2, 3, 2**80])
def test_limit_at_or_above_the_size_returns_everything(scenario, limit):
    scenario.append(user("a"), assistant("b"))

    assert scenario.read(limit=limit) == (user("a", 1), assistant("b", 2))


@pytest.mark.parametrize(
    "limit, error",
    [
        (0, ValueError),
        (-1, ValueError),
        (None, TypeError),
        (1.0, TypeError),
        (True, TypeError),
    ],
)
def test_invalid_limit_is_rejected(scenario, limit, error):
    scenario.append(user("a"))

    with pytest.raises(error):
        scenario.read(limit=limit)


# Sequência


def test_received_sequence_is_ignored(scenario):
    scenario.append(user("a", 99), assistant("b", 1))

    assert scenario.read() == (user("a", 1), assistant("b", 2))


def test_entry_read_and_stored_again_receives_a_new_sequence(scenario):
    scenario.append(user("a"), assistant("b"))

    scenario.append(*scenario.read(limit=1))

    assert scenario.read() == (user("a", 1), assistant("b", 2), assistant("b", 3))


# Argumentos


@pytest.mark.parametrize("entries", [[user("a")], (user("a"), "b"), None])
def test_invalid_entries_are_rejected_without_effect(scenario, entries):
    with pytest.raises(TypeError):
        asyncio.run(scenario.provider.append_entries(CONVERSATION, entries))

    assert scenario.read() == ()


def test_raw_conversation_identity_is_rejected(scenario):
    with pytest.raises(TypeError):
        scenario.append(user("a"), to="conversa")

    with pytest.raises(TypeError):
        scenario.read(of="conversa")


def test_text_that_cannot_be_encoded_is_a_provider_failure(scenario):
    with pytest.raises(MemoryProviderError) as error:
        scenario.append(user("a"), assistant("sigiloso \ud800"))

    # A exceção de codificação carregaria o texto completo da mensagem.
    assert error.value.__cause__ is None
    assert error.value.__context__ is None
    assert scenario.read() == ()

    with pytest.raises(MemoryProviderError):
        scenario.read(of=ConversationId("\ud800"))


# Atomicidade e concorrência


def test_failure_during_append_stores_nothing(scenario, monkeypatch):
    scenario.append(user("antes"))
    scenario.break_second_entry()

    with pytest.raises(Exception, match="falha simulada|SQLite failed"):
        scenario.append(user("a"), assistant("b"), user("c"))

    assert scenario.read() == (user("antes", 1),)
    # A falha não deixa bloqueio nem consome sequências.
    monkeypatch.undo()
    scenario.append(user("depois"))
    assert scenario.read() == (user("antes", 1), user("depois", 2))


def assert_complete_turns(entries: tuple[MemoryEntry, ...]) -> set[str]:
    """Verifica sequência contígua e turnos inteiros; devolve seus nomes."""
    assert [entry.sequence for entry in entries] == list(range(1, len(entries) + 1))
    questions = [entry.content.split(":")[0] for entry in entries[::2]]
    answers = [entry.content.split(":")[0] for entry in entries[1::2]]
    assert questions == answers
    assert all(entry.role is MessageRole.USER for entry in entries[::2])
    assert len(set(questions)) == len(questions)
    return set(questions)


def test_concurrent_operations_never_expose_partial_turns(scenario):
    async def run() -> list[tuple[MemoryEntry, ...]]:
        provider = scenario.provider
        operations = []
        for number in range(15):
            operations.append(provider.append_entries(CONVERSATION, turn(number)))
            operations.append(provider.append_entries(OTHER, turn(f"o{number}")))
            operations.append(provider.get_entries(CONVERSATION, ALL))
        return [r for r in await asyncio.gather(*operations) if r is not None]

    for snapshot in asyncio.run(run()):
        assert_complete_turns(snapshot)

    # A ordem entre os turnos não é garantida; a integridade de cada um, sim.
    assert assert_complete_turns(scenario.read()) == {str(n) for n in range(15)}
    assert assert_complete_turns(scenario.read(of=OTHER)) == {
        f"o{n}" for n in range(15)
    }


def test_provider_can_be_used_from_different_event_loops(scenario):
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda number: scenario.append(*turn(number)), range(16)))

    assert assert_complete_turns(scenario.read()) == {str(n) for n in range(16)}
