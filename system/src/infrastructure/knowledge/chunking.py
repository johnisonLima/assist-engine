"""Divisão determinística de texto em trechos (ADR-030)."""

import re


# Em ordem de preferência: parágrafo, linha e espaço.
_BREAKS = (re.compile(r"\n[ \t]*\n"), re.compile(r"\n"), re.compile(r"[ \t]"))
_WHITESPACE = re.compile(r"\s")


def validate_chunking(chunk_size: object, overlap: object) -> None:
    for name, value in (("chunk_size", chunk_size), ("overlap", overlap)):
        # bool é subclasse de int, mas não representa uma quantidade.
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"Knowledge {name} must be an integer.")

    if chunk_size < 1:
        raise ValueError("Knowledge chunk_size must be at least 1.")

    # O corte fica além da metade da janela; um overlap maior poderia impedir o
    # avanço da divisão.
    if not 0 <= overlap <= chunk_size // 2:
        raise ValueError(
            "Knowledge overlap must be between 0 and half of chunk_size."
        )


def split_text(text: str, chunk_size: int, overlap: int) -> tuple[str, ...]:
    """Retorna os trechos de `text`, sem os compostos somente por espaços.

    Todo caractere não branco permanece em ao menos um trecho.
    """
    windows = (text[start:end] for start, end in split_spans(text, chunk_size, overlap))

    return tuple(window for window in windows if not window.isspace())


def split_spans(
    text: str, chunk_size: int, overlap: int
) -> tuple[tuple[int, int], ...]:
    """Retorna os intervalos `(início, fim)` que cobrem `text` sem lacunas."""
    validate_chunking(chunk_size, overlap)

    if not text:
        return ()

    spans = []
    start = 0

    while True:
        end = _find_end(text, start, chunk_size)
        spans.append((start, end))

        if end == len(text):
            return tuple(spans)

        start = _find_next_start(text, end, overlap)


def _find_end(text: str, start: int, chunk_size: int) -> int:
    limit = start + chunk_size

    if limit >= len(text):
        return len(text)

    middle = start + chunk_size // 2

    for pattern in _BREAKS:
        ends = [match.end() for match in pattern.finditer(text, middle, limit)]

        if ends:
            return ends[-1]

    return limit


def _find_next_start(text: str, end: int, overlap: int) -> int:
    start = end - overlap

    if overlap == 0 or text[start - 1].isspace():
        return start

    # Avança até o início de uma palavra. A busca termina em `end` para que
    # nenhum caractere fique fora dos dois trechos.
    match = _WHITESPACE.search(text, start, end)

    return match.end() if match else start
