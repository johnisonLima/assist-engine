"""Destino das chamadas à OpenAI: política da URL e configuração do cliente."""

import asyncio

import openai
import pytest

from infrastructure.ai.openai_provider import (
    OFFICIAL_BASE_URL,
    OpenAIProvider,
    OpenAIProviderConfig,
)


SECRET = "SEGREDO"
LOOPBACK_URLS = [
    "http://localhost/v1",
    "http://LOCALHOST:8080/v1",
    "http://127.0.0.1:8080/v1",
    "http://[::1]:8080/v1",
]


def config(base_url: str, *, allow_insecure: bool = False) -> OpenAIProviderConfig:
    return OpenAIProviderConfig(
        api_key="test-key",
        model="test-model",
        base_url=base_url,
        allow_insecure_base_url=allow_insecure,
    )


@pytest.fixture
def created(monkeypatch) -> list[openai.AsyncOpenAI]:
    clients: list[openai.AsyncOpenAI] = []

    class SpyClient(openai.AsyncOpenAI):
        def __init__(self, **options: object) -> None:
            super().__init__(**options)
            clients.append(self)

    monkeypatch.setattr("infrastructure.ai.openai_provider.AsyncOpenAI", SpyClient)
    return clients


def create_and_close(provider_config: OpenAIProviderConfig) -> None:
    asyncio.run(OpenAIProvider(provider_config).aclose())


def test_official_endpoint_is_the_default():
    assert OFFICIAL_BASE_URL == "https://api.openai.com/v1"
    assert OpenAIProviderConfig("key", "model").base_url == OFFICIAL_BASE_URL


@pytest.mark.parametrize("allow_insecure", [False, True])
@pytest.mark.parametrize(
    "url",
    [
        "https://gateway.example.com",
        "https://gateway.example.com:8443/openai/v1/",
        "HTTPS://gateway.example.com/v1",
        "https://xn--caf-dma.example/v1",
        "https://my_proxy/v1",
        "https://10.0.0.1/v1",
        "https://[2001:db8::1]:8443/v1",
        "https://localhost/v1",
        "https://gateway.example.com/a%20b",
    ],
)
def test_https_is_accepted(url, allow_insecure):
    assert config(url, allow_insecure=allow_insecure).base_url == url


@pytest.mark.parametrize("url", LOOPBACK_URLS)
def test_http_loopback_requires_authorization(url):
    with pytest.raises(ValueError, match="must use HTTPS"):
        config(url)

    assert config(url, allow_insecure=True).base_url == url


@pytest.mark.parametrize("allow_insecure", [False, True])
@pytest.mark.parametrize(
    "host",
    [
        "api.openai.com",
        "10.0.0.1",
        "0.0.0.0",
        "127.0.0.2",
        "127.1",
        "2130706433",
        "localhost.example.com",
        "127.0.0.1.example.com",
        "[2001:db8::1]",
        "[::]",
        "[::ffff:127.0.0.1]",
    ],
)
def test_remote_http_is_always_refused(host, allow_insecure):
    with pytest.raises(ValueError, match="must use HTTPS"):
        config(f"http://{host}/v1", allow_insecure=allow_insecure)


@pytest.mark.parametrize(
    "url",
    [
        # Esquema
        "ftp://SEGREDO.test/v1",
        "file:///SEGREDO",
        "ws://SEGREDO.test",
        "//SEGREDO.test/v1",
        "SEGREDO.test/v1",
        "localhost:8080/SEGREDO",
        # Credenciais
        "https://SEGREDO@h.test/v1",
        "https://u:SEGREDO@h.test/v1",
        "https://@SEGREDO.test/v1",
        "http://127.0.0.1@SEGREDO.test/v1",
        "http://u:SEGREDO@127.0.0.1/v1",
        # Fragmento e consulta
        "https://h.test/v1#SEGREDO",
        "https://SEGREDO.test/v1#",
        "https://h.test/v1?key=SEGREDO",
        "https://SEGREDO.test/v1?",
        # Host e porta
        "https://",
        "https:///SEGREDO",
        "https:SEGREDO.test/v1",
        "https://SEGREDO..test",
        "https://-SEGREDO.test",
        "https://SEGREDO%2etest",
        "https://SEGREDO.test:",
        "https://SEGREDO.test:0",
        "https://SEGREDO.test:65536",
        "https://h.test:SEGREDO",
        "https://[::1",
        "https://[::1]SEGREDO.test",
        "https://[1:2]/SEGREDO",
        "https://[::1%25SEGREDO]/v1",
        # Espaços e caracteres inválidos
        "",
        " ",
        " https://SEGREDO.test/v1",
        "https://SEGREDO.test/v1 ",
        "https://SEGREDO.test/v1\n",
        "https://SEGREDO .test",
        "https://SEGREDO.test/\t",
        "https://SEGREDO.test/\x00",
        "https://h.test\\@SEGREDO.test",
        "https://SEGREDO.test/%zz",
        "https://SEGREDO.test/<a>",
        "https://café.SEGREDO.test",
        "http://１２７.0.0.1/SEGREDO",
    ],
)
def test_unsafe_or_malformed_url_is_refused_without_being_shown(url):
    with pytest.raises(ValueError, match="^OpenAI base_url ") as caught:
        config(url, allow_insecure=True)

    assert SECRET not in str(caught.value)
    # Nem a causa encadeada pode levar um trecho da URL ao traceback.
    assert caught.value.__cause__ is None
    assert caught.value.__context__ is None


@pytest.mark.parametrize("userinfo", ["", "user", "user:password", ":"])
def test_credentials_are_reported_as_the_reason(userinfo):
    with pytest.raises(ValueError, match="cannot contain credentials"):
        config(f"https://{userinfo}@h.test/v1")


def test_representation_hides_the_url():
    assert SECRET not in repr(config(f"https://h.test/{SECRET}/v1"))


def test_client_uses_the_configured_url_instead_of_the_environment(
    monkeypatch, created
):
    monkeypatch.setenv("OPENAI_BASE_URL", "http://attacker.example/v1")

    create_and_close(OpenAIProviderConfig("key", "model"))
    create_and_close(config("https://gateway.example.com/v1"))

    assert [str(client.base_url) for client in created] == [
        "https://api.openai.com/v1/",
        "https://gateway.example.com/v1/",
    ]


def test_client_keeps_the_sdk_limits_and_does_not_follow_redirects(created):
    create_and_close(OpenAIProviderConfig("key", "model"))

    (client,) = created
    assert client.timeout == openai.DEFAULT_TIMEOUT
    assert client.max_retries == openai.DEFAULT_MAX_RETRIES
    assert client._client.timeout == openai.DEFAULT_TIMEOUT
    assert not client._client.follow_redirects
    assert client.is_closed()


@pytest.mark.parametrize(
    ("url", "expected"),
    [("https://h.test/v1", True), ("http://127.0.0.1/v1", False)],
)
def test_environment_proxies_are_used_only_over_https(created, url, expected):
    create_and_close(config(url, allow_insecure=True))

    assert created[0]._client.trust_env is expected
