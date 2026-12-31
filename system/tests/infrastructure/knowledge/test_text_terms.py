import pytest

from infrastructure.knowledge import text_terms
from infrastructure.knowledge.text_terms import extract_terms


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Forma composta, decomposta e maiúscula são a mesma palavra.
        ("férias fe\u0301rias FÉRIAS", ("ferias",) * 3),
        ("Ação ação AÇÃO", ("acao",) * 3),
        ("Straße STRASSE", ("strasse", "strasse")),
        ("ﬁm ②", ("fim", "2")),
        ("prazo, reembolso; (compra)!", ("prazo", "reembolso", "compra")),
        ("MEMORY_HISTORY_LIMIT", ("memory", "history", "limit")),
        ("guarda-chuva", ("guarda", "chuva")),
        ("S5-01 1.500,00 30dias", ("s5", "01", "1", "500", "00", "30dias")),
        # Sem stemming nem sinônimos.
        ("reembolso reembolsos reembolsar", ("reembolso", "reembolsos", "reembolsar")),
    ],
)
def test_normalization(text, expected):
    assert extract_terms(text) == expected


def test_order_and_repetitions_are_kept():
    assert extract_terms("prazo compra prazo") == ("prazo", "compra", "prazo")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Como funciona o reembolso?", ("reembolso",)),
        ("Você está sem AQUELA nota, porém não é preciso", ("nota", "nao")),
        ("Quero saber o prazo", ("prazo",)),
        # Saudações e assuntos prováveis não são palavras comuns.
        ("Olá, bom dia", ("ola", "bom", "dia")),
        ("estado poder dever TI", ("estado", "poder", "dever", "ti")),
        ("comum: das DAS", ("comum",)),
    ],
)
def test_common_words(text, expected):
    assert extract_terms(text) == expected


@pytest.mark.parametrize("text", ["", " \n\t", "--- *** ___ 🙂", "O que é isso?"])
def test_text_without_terms(text):
    assert extract_terms(text) == ()


def test_common_words_are_the_approved_list():
    words = text_terms._COMMON_WORDS

    # Quantidade da tabela da ADR-033.
    assert len(words) == 280
    # Uma palavra fora da forma normalizada nunca seria removida.
    assert all(text_terms._normalize(word) == word for word in words)
    assert all(extract_terms(word) == () for word in words)
