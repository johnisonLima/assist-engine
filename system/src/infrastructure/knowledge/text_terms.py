"""Extração dos termos comparados pela busca textual (ADR-033)."""

import re
import unicodedata


# Letras e dígitos; o sublinhado, que integra `\w`, também separa termos.
_TERM = re.compile(r"[^\W_]+")

# Lista normativa da ADR-033, na forma normalizada. Mudá-la exige atualizar a ADR.
_COMMON_WORDS = frozenset(
    (
        # Artigos
        "a as o os um uma umas uns "
        # Preposições
        "ante apos ate com contra de desde durante em entre para perante por pra "
        "sem sob sobre "
        # Contrações
        "ao aos da daquela daquelas daquele daqueles daquilo das dela delas dele "
        "deles dessa dessas desse desses desta destas deste destes disso disto do "
        "dos na naquela naquelas naquele naqueles naquilo nas nela nelas nele neles "
        "nessa nessas nesse nesses nesta nestas neste nestes nisso nisto no nos num "
        "numa pela pelas pelo pelos "
        # Pronomes pessoais
        "comigo conosco consigo ela elas ele eles eu lhe lhes me mim se si te tu "
        "voce voces vos "
        # Pronomes possessivos
        "meu meus minha minhas nossa nossas nosso nossos seu seus sua suas teu teus "
        "tua tuas "
        # Pronomes demonstrativos
        "aquela aquelas aquele aqueles aquilo essa essas esse esses esta estas este "
        "estes isso isto "
        # Pronomes relativos, interrogativos e indefinidos
        "algo alguem algum alguma algumas alguns cada como cuja cujas cujo cujos "
        "nada nenhum nenhuma ninguem onde outra outras outro outros quais quaisquer "
        "qual qualquer quando quanta quantas quanto quantos que quem toda todas "
        "todo todos tudo "
        # Conjunções
        "contudo e embora enquanto entretanto mas nem ou pois porem porque portanto "
        "todavia "
        # Verbos auxiliares: ser e estar
        "era eram estamos estando estao estar estava estavam esteja estejam esteve "
        "estive estiver estiverem estou foi for foram forem sao seja sejam sendo "
        "ser sera serao seria seriam sido somos sou "
        # Verbos auxiliares: ter e haver
        "ha haja haver havera havia houve houver tem temos tendo tenha tenham tenho "
        "ter tera terao teria teriam teve tido tinha tinham tiver tiveram tiverem "
        # Verbos auxiliares: ir, poder e dever
        "deva devam deve devem devemos deveria deveriam devo ir pode podem podemos "
        "poderia poderiam podia possa possam posso puder puderem vai vamos vao vou "
        # Verbos de pedido
        "explica explicar explique funciona funcionam funcionar gostaria "
        "gostariamos precisa precisam precisamos precisar preciso quer querem "
        "queremos queria quero sabe saber sei "
    ).split()
)


def extract_terms(text: str) -> tuple[str, ...]:
    """Retorna os termos de `text` em ordem, com repetições e sem palavras comuns.

    Documentos e consultas devem usar esta mesma função para serem comparáveis.
    """
    return tuple(
        term for term in _TERM.findall(_normalize(text)) if term not in _COMMON_WORDS
    )


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    unaccented = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )

    # `casefold` também iguala formas que `lower` mantém distintas, como ß e ss.
    return unaccented.casefold()
