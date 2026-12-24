"""How the HTTP provider behaves when the server or the network lets it down."""

import httpx
import pytest
from convosim.providers import openai_compat
from convosim.providers.base import ChatMessage, ProviderConfig, ProviderError
from convosim.providers.openai_compat import OpenAICompatProvider

MESSAGES: list[ChatMessage] = [{"role": "user", "content": "hello"}]
CONFIG = ProviderConfig(name="stub", kind="hosted", base_url="http://stub/v1", model="m")
OK = httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})
JSON_TYPE = {"Content-Type": "application/json"}

UNREADABLE = {
    "a login page": httpx.Response(200, html="<html>Sign in to the network</html>"),
    "cut off JSON": httpx.Response(200, headers=JSON_TYPE, text='{"choices": [{"mess'),
    "an empty body": httpx.Response(200, headers=JSON_TYPE, text=""),
    "a list": httpx.Response(200, json=[1, 2]),
    "no message": httpx.Response(200, json={"choices": [{"index": 0}]}),
    "content that is not text": httpx.Response(
        200, json={"choices": [{"message": {"content": [{"type": "text", "text": "hi"}]}}]}
    ),
}


class Server:
    """Gives the replies in turn, then repeats the last one. Keeps the requests it got."""

    def __init__(self, *replies: httpx.Response | httpx.TransportError) -> None:
        self._replies = list(replies)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self._replies.pop(0) if len(self._replies) > 1 else self._replies[0]
        if isinstance(reply, httpx.TransportError):
            raise reply
        return httpx.Response(reply.status_code, headers=reply.headers, content=reply.content)

    def provider(self, config: ProviderConfig = CONFIG) -> OpenAICompatProvider:
        client = httpx.AsyncClient(transport=httpx.MockTransport(self))
        return OpenAICompatProvider(config, http_client=client)


def rate_limited(retry_after: str) -> httpx.Response:
    return httpx.Response(429, headers={"Retry-After": retry_after}, json={})


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Replaces every wait between attempts and records how long it would have been."""
    recorded: list[float] = []

    async def record(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr(openai_compat, "_sleep", record)
    return recorded


@pytest.mark.parametrize("reply", UNREADABLE.values(), ids=UNREADABLE.keys())
async def test_a_reply_that_cannot_be_read_becomes_a_provider_error(reply: httpx.Response) -> None:
    server = Server(reply)

    with pytest.raises(ProviderError, match="'stub' sent a reply that could not be read"):
        await server.provider().complete(MESSAGES)

    assert len(server.requests) == 4


async def test_one_unreadable_reply_is_survived() -> None:
    server = Server(UNREADABLE["cut off JSON"], OK)

    completion = await server.provider().complete(MESSAGES)

    assert completion.text == "hi"


async def test_an_error_inside_a_successful_reply_is_passed_on() -> None:
    body = {"error": {"message": "The model is overloaded", "code": 502}}

    with pytest.raises(ProviderError, match="The model is overloaded"):
        await Server(httpx.Response(200, json=body)).provider().complete(MESSAGES)


async def test_missing_token_counts_are_zero() -> None:
    usage = {"prompt_tokens": None, "completion_tokens": None}
    body = {"choices": [{"message": {"content": "hi"}}], "usage": usage}

    completion = await Server(httpx.Response(200, json=body)).provider().complete(MESSAGES)

    assert (completion.input_tokens, completion.output_tokens) == (0, 0)


async def test_waits_as_long_as_a_rate_limited_server_asks(waits: list[float]) -> None:
    server = Server(rate_limited("20"), OK)

    completion = await server.provider().complete(MESSAGES)

    assert completion.text == "hi"
    (wait,) = waits
    assert 20 <= wait <= 22


async def test_does_not_sit_out_a_very_long_wait(waits: list[float]) -> None:
    server = Server(rate_limited("754"))

    with pytest.raises(ProviderError, match="asks to wait 13 minutes"):
        await server.provider().complete(MESSAGES)

    assert len(server.requests) == 1
    assert waits == []


@pytest.mark.parametrize("header", ["soon", "-5", "nan", "Wed, 21 Oct 2026 07:28:00 GMT"])
async def test_an_unusable_wait_is_ignored(header: str, waits: list[float]) -> None:
    await Server(rate_limited(header), OK).provider().complete(MESSAGES)

    (wait,) = waits
    assert 0 < wait < 1


async def test_a_timeout_is_retried_once() -> None:
    server = Server(httpx.ReadTimeout("slow"))

    with pytest.raises(ProviderError, match="timed out after 120s"):
        await server.provider().complete(MESSAGES)

    assert len(server.requests) == 2


async def test_a_server_that_cannot_be_reached_is_noticed_before_a_slow_answer_is() -> None:
    server = Server(OK)

    await server.provider().complete(MESSAGES)

    limits = server.requests[0].extensions["timeout"]
    assert limits["read"] == 120
    assert limits["connect"] <= 10


LOCAL = CONFIG.model_copy(update={"name": "ollama", "kind": "local"})


async def test_a_local_server_that_is_not_running_is_reported_at_once(waits: list[float]) -> None:
    server = Server(httpx.ConnectError("refused"))

    with pytest.raises(ProviderError, match="is Ollama running"):
        await server.provider(LOCAL).complete(MESSAGES)

    assert len(server.requests) == 1
    assert waits == []


async def test_a_local_server_that_restarts_is_waited_for() -> None:
    server = Server(OK, httpx.ConnectError("refused"), httpx.ConnectError("refused"), OK)
    provider = server.provider(LOCAL)
    await provider.complete(MESSAGES)

    completion = await provider.complete(MESSAGES)

    assert completion.text == "hi"


async def test_a_hosted_server_is_tried_again_even_the_first_time() -> None:
    completion = await Server(httpx.ConnectError("no network"), OK).provider().complete(MESSAGES)

    assert completion.text == "hi"
