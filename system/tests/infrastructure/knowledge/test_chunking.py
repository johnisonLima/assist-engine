import random
from itertools import product

import pytest

from infrastructure.knowledge import chunking
from infrastructure.knowledge.chunking import split_spans, split_text


def valid_configurations(largest: int):
    for chunk_size in range(1, largest + 1):
        for overlap in range(chunk_size // 2 + 1):
            yield chunk_size, overlap


def assert_guarantees(text: str, chunk_size: int, overlap: int) -> None:
    spans = split_spans(text, chunk_size, overlap)
    context = (text[:80], chunk_size, overlap, spans[:10])

    assert spans[0][0] == 0, context
    assert spans[-1][1] == len(text), context
    assert all(0 < end - start <= chunk_size for start, end in spans), context

    for (previous_start, previous_end), (start, end) in zip(spans, spans[1:]):
        # Sem lacunas, com overlap limitado e sempre avançando.
        assert start <= previous_end, context
        assert previous_end - start <= overlap, context
        assert start > previous_start and end > previous_end, context

    kept = [(start, end) for start, end in spans if text[start:end].strip()]
    covered = {index for start, end in kept for index in range(start, end)}

    assert split_text(text, chunk_size, overlap) == tuple(
        text[start:end] for start, end in kept
    ), context
    assert all(
        index in covered for index, char in enumerate(text) if not char.isspace()
    ), context


@pytest.fixture(autouse=True)
def limited_steps(monkeypatch):
    # Uma regressão de término deve reprovar o teste, não travar a suíte.
    find_end = chunking._find_end
    steps = {}

    def counted(text, start, chunk_size):
        # Cada divisão começa em zero, e a contagem recomeça com ela.
        steps["count"] = 1 if start == 0 else steps["count"] + 1
        assert steps["count"] <= len(text), "split does not terminate"
        repeated = start == 0 and steps.get("open")
        assert not repeated, "split restarted from zero"
        end = find_end(text, start, chunk_size)
        steps["open"] = end != len(text)
        return end

    monkeypatch.setattr(chunking, "_find_end", counted)


def test_every_small_text_with_every_valid_configuration():
    for length in range(1, 9):
        for characters in product("a \n", repeat=length):
            for chunk_size, overlap in valid_configurations(length + 2):
                assert_guarantees("".join(characters), chunk_size, overlap)


def test_long_pseudorandom_texts():
    generator = random.Random(20261231)
    alphabet = "abcdeçãé🙂 \t\n\u00a0\u2028"

    for _ in range(300):
        text = "".join(generator.choices(alphabet, k=generator.randint(1, 3000)))
        chunk_size = generator.randint(1, 400)

        assert_guarantees(text, chunk_size, generator.randint(0, chunk_size // 2))


@pytest.mark.parametrize("overlap", [0, 1, 7, 25])
def test_no_unique_character_is_lost(overlap):
    # Caracteres distintos permitem verificar a perda só pela saída.
    letters = [chr(0x4E00 + index) for index in range(1500)]
    generator = random.Random(7)
    text = "".join(
        letter + generator.choice(["", "", "", " ", "\n", "\n\n"])
        for letter in letters
    )

    chunks = split_text(text, 50, overlap)

    assert set("".join(chunks)) >= set(letters)
    assert max(map(len, chunks)) <= 50


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("aaaaaa\n\nbb\nc ddddd", "aaaaaa\n\n"),
        ("aaaaaaa\nb ccccccc", "aaaaaaa\n"),
        ("aaaaaaa bbbbbbbb", "aaaaaaa "),
        # Vale a última quebra da janela, não a primeira.
        ("aaaaaa b c ddddd", "aaaaaa b c "),
        ("aaaaaaaaaaaaaaaa", "aaaaaaaaaaaa"),
        # Uma quebra na primeira metade não é usada.
        ("aa\n\naaaaaaaaaaaaaa", "aa\n\naaaaaaaa"),
    ],
)
def test_cut_preference(text, expected):
    assert split_text(text, 12, 0)[0] == expected


def test_overlap_starts_at_a_word():
    assert split_text("um dois tres quatro", 12, 6) == ("um dois ", "dois tres ", "tres quatro")


def test_overlap_repeats_part_of_a_word_longer_than_it():
    assert split_text("abcdefghij", 6, 2) == ("abcdef", "efghij")


def test_text_within_the_limit_is_kept_whole():
    assert split_text(" a\n\nb ", 6, 3) == (" a\n\nb ",)


def test_blank_windows_are_discarded():
    assert split_text("aaaa" + " " * 12 + "bbbb", 4, 0) == ("aaaa", "bbbb")


@pytest.mark.parametrize("text", ["", " \n\t "])
def test_text_without_content_has_no_chunks(text):
    assert split_text(text, 2, 0) == ()


@pytest.mark.parametrize(
    ("chunk_size", "overlap", "error"),
    [
        (0, 0, ValueError),
        (-1, 0, ValueError),
        (10, -1, ValueError),
        (10, 6, ValueError),
        (1, 1, ValueError),
        (True, 0, TypeError),
        (10, False, TypeError),
        (10.0, 0, TypeError),
        (10, "1", TypeError),
        (None, 0, TypeError),
    ],
)
def test_invalid_configuration_is_rejected(chunk_size, overlap, error):
    with pytest.raises(error):
        split_text("texto", chunk_size, overlap)
