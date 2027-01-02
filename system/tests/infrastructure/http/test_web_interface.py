"""Conteúdo da interface de conversa (ADR-037).

Verifica os arquivos, sem executar o JavaScript. O comportamento no navegador está no
roteiro manual em `docs/reports/sprint-10/mission-2-manual-validation.md`.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

import infrastructure.http.web as web
from infrastructure.http.schemas import (
    MAX_MESSAGE_LENGTH,
    ChatRequest,
    ChatResponse,
    ErrorCode,
    ErrorResponse,
)


STATIC = Path(web.__file__).parent / "static"
PAGE = (STATIC / "index.html").read_text(encoding="utf-8")
SCRIPT = (STATIC / "app.js").read_text(encoding="utf-8")
STYLES = (STATIC / "styles.css").read_text(encoding="utf-8")


class Elements(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[str, dict[str, str | None]]] = []
        self.feed(PAGE)

    def handle_starttag(self, tag, attrs):
        self.found.append((tag, dict(attrs)))

    def by_id(self, name: str) -> tuple[str, dict[str, str | None]]:
        (element,) = [item for item in self.found if item[1].get("id") == name]
        return element


# Página


@pytest.mark.parametrize(
    ("name", "tag", "attributes"),
    [
        ("conversation", "div", {"role": "log", "aria-label": "Conversa"}),
        ("progress", "p", {"role": "status"}),
        ("error", "p", {"role": "alert"}),
        ("form", "form", {}),
        # Sem isso, o navegador restauraria o texto depois de uma recarga.
        ("message", "textarea", {"autocomplete": "off"}),
        ("send", "button", {"type": "submit"}),
    ],
)
def test_page_has_the_elements_of_the_conversation(name, tag, attributes):
    found_tag, found_attributes = Elements().by_id(name)

    assert found_tag == tag
    assert attributes.items() <= found_attributes.items()


def test_page_is_identified_and_the_field_has_a_label():
    tags = Elements().found

    assert ("html", {"lang": "pt-BR"}) in tags
    assert ("label", {"for": "message"}) in tags
    assert "<h1>Assist Engine</h1>" in PAGE


def test_page_informs_that_the_context_depends_on_the_memory():
    assert (
        "A continuidade do contexto da conversa depende da configuração de memória "
        "no servidor."
    ) in PAGE


def test_script_uses_only_elements_of_the_page():
    used = set(re.findall(r'getElementById\("([^"]+)"\)', SCRIPT))

    assert used == {"conversation", "progress", "error", "form", "message", "send"}
    for name in used:
        Elements().by_id(name)


def test_the_browser_does_not_limit_the_text_by_itself():
    # `maxlength` conta unidades UTF-16 e corta o texto colado sem avisar.
    assert "maxlength" not in PAGE.lower()


# Segurança


@pytest.mark.parametrize("content", [PAGE, SCRIPT, STYLES], ids=["html", "js", "css"])
def test_nothing_comes_from_another_origin(content):
    assert not re.search(r"https?:|[\"'(]//|@import|url\(", content)


def test_content_is_presented_only_as_text():
    forbidden = (
        r"innerHTML|outerHTML|insertAdjacentHTML|setHTML|document\.write|DOMParser"
        r"|createContextualFragment|srcdoc|setAttribute|\beval\b|\bFunction\b"
    )

    assert not re.search(forbidden, SCRIPT)
    assert "text.textContent = content;" in SCRIPT


def test_elements_are_created_only_with_fixed_names():
    created = re.findall(r"createElement\(([^)]*)\)", SCRIPT)

    assert sorted(created) == ['"article"', '"h2"', '"p"']


def test_conversation_identity_exists_only_in_memory():
    assert SCRIPT.count("crypto.randomUUID()") == 1
    assert "const conversationId = crypto.randomUUID();" in SCRIPT
    assert not re.search(
        r"localStorage|sessionStorage|indexedDB|cookie|location|history|caches", SCRIPT
    )


# Contrato HTTP


def test_length_limit_is_the_one_of_the_api():
    (limit,) = re.findall(r"const MAX_MESSAGE_LENGTH = (\d+);", SCRIPT)

    assert int(limit) == MAX_MESSAGE_LENGTH
    # Conta caracteres Unicode, como o Python, e não unidades UTF-16.
    assert "[...message].length" in SCRIPT


def test_only_the_chat_endpoint_is_called():
    assert re.findall(r"fetch\(([^,)]*)", SCRIPT) == ['"/v1/chat"']
    assert 'method: "POST"' in SCRIPT
    assert '"Content-Type": "application/json"' in SCRIPT
    assert not re.search(r"XMLHttpRequest|WebSocket|EventSource|sendBeacon", SCRIPT)


def test_request_has_exactly_the_fields_of_the_contract():
    (body,) = re.findall(r"JSON\.stringify\(\{([^}]*)\}\)", SCRIPT)
    fields = {field.split(":")[0].strip() for field in body.split(",")}

    assert fields == set(ChatRequest.model_fields)
    assert "conversation_id: conversationId" in body


def test_response_fields_belong_to_the_contract():
    error = ErrorResponse.from_code(ErrorCode.INTERNAL_ERROR).model_dump(mode="json")
    used = set(re.findall(r"\bbody\.([\w.]+)", SCRIPT))

    assert used == {"content", "error.message"}
    assert "content" in ChatResponse.model_fields
    assert isinstance(error["error"]["message"], str)
