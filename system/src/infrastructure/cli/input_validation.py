"""Validação da entrada do terminal (ADR-036, D7)."""

# Em caracteres Unicode, não em bytes.
MAX_INPUT_LENGTH = 10_000


class InvalidInputError(Exception):
    """Entrada recusada. A mensagem é destinada ao usuário e não repete o texto."""


def validate_input(text: str) -> None:
    """Recusa o texto que não pode se tornar uma mensagem, sem alterá-lo."""
    if not _is_utf8_encodable(text):
        raise InvalidInputError("A mensagem contém texto que não é UTF-8 válido.")

    if "\0" in text:
        raise InvalidInputError("A mensagem contém um caractere nulo.")

    if not text.strip():
        raise InvalidInputError("Digite uma mensagem.")

    if len(text) > MAX_INPUT_LENGTH:
        raise InvalidInputError(
            f"A mensagem tem {len(text)} caracteres; o limite é {MAX_INPUT_LENGTH}."
        )


def _is_utf8_encodable(text: str) -> bool:
    # A UnicodeEncodeError carrega o texto completo e não pode ser encadeada.
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False

    return True
