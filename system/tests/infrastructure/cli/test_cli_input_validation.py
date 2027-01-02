import pytest

from infrastructure.cli.input_validation import (
    MAX_INPUT_LENGTH,
    InvalidInputError,
    validate_input,
)


def test_limit_is_the_approved_one():
    assert MAX_INPUT_LENGTH == 10_000


@pytest.mark.parametrize(
    "text", ["Oi", "  Olá 😀\n\tdois  ", "\x1b[31m", "a" * 10_000, "😀" * 10_000]
)
def test_valid_text_is_accepted(text):
    # O limite conta caracteres: 10.000 emojis ocupam 40.000 bytes.
    validate_input(text)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "Digite"),
        (" \t\n ", "Digite"),
        ("SEGREDO\udcff", "UTF-8"),
        ("SEGREDO\ud800", "UTF-8"),
        ("SEGREDO\0", "nulo"),
        ("\0", "nulo"),
        ("S" * 10_001, "10001 caracteres; o limite é 10000"),
    ],
)
def test_invalid_text_is_refused_without_repeating_it(text, reason):
    with pytest.raises(InvalidInputError, match=reason) as caught:
        validate_input(text)

    assert "SEGREDO" not in str(caught.value)
    assert "SSS" not in str(caught.value)
    # A UnicodeEncodeError carregaria o texto.
    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None
