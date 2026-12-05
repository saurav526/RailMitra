"""Unit tests for the Gemini LLM client scaffold (no real API calls)."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.chatbot.llm.client import GeminiClient


class _FakeModels:
    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def generate_content(self, model: str, contents: str) -> object:
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class _FakeSDK:
    def __init__(self, responses: list[object]) -> None:
        self.models = _FakeModels(responses)


def test_llm_disabled_returns_none_immediately(monkeypatch) -> None:
    monkeypatch.setenv("LLM_ENABLED", "false")
    from app.config import get_settings

    get_settings.cache_clear()
    client = GeminiClient(sdk_client=_FakeSDK([]))
    assert asyncio.run(client.generate("hello")) is None
    assert asyncio.run(client.health_status()) == "disabled"
    get_settings.cache_clear()


def test_llm_success_and_429_retry(monkeypatch) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.0-flash-lite")
    from app.config import get_settings

    get_settings.cache_clear()

    sdk = _FakeSDK([RuntimeError("429 RESOURCE_EXHAUSTED"), SimpleNamespace(text="ok reply")])
    client = GeminiClient(sdk_client=sdk)

    fake_redis = SimpleNamespace(
        get=AsyncMock(return_value=None),
        set=AsyncMock(return_value=True),
    )
    with (
        patch("app.chatbot.llm.client.get_redis_client", return_value=fake_redis),
        patch("app.chatbot.llm.client.check_rate_limit", new=AsyncMock(return_value=(True, 9))),
    ):
        result = asyncio.run(client.generate("Where is 12951?"))

    assert result == "ok reply"
    assert sdk.models.calls == 2
    get_settings.cache_clear()


def test_llm_rate_limited_returns_none(monkeypatch) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.0-flash-lite")
    from app.config import get_settings

    get_settings.cache_clear()
    sdk = _FakeSDK([SimpleNamespace(text="should not be called")])
    client = GeminiClient(sdk_client=sdk)

    fake_redis = SimpleNamespace(get=AsyncMock(return_value=None), set=AsyncMock())
    with (
        patch("app.chatbot.llm.client.get_redis_client", return_value=fake_redis),
        patch("app.chatbot.llm.client.check_rate_limit", new=AsyncMock(return_value=(False, 0))),
    ):
        assert asyncio.run(client.generate("hello")) is None
        assert sdk.models.calls == 0
    get_settings.cache_clear()


def test_llm_timeout_returns_none(monkeypatch) -> None:
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.0-flash-lite")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "0.01")
    from app.config import get_settings

    get_settings.cache_clear()

    def _slow(*args, **kwargs):
        import time

        time.sleep(0.2)
        return SimpleNamespace(text="late")

    slow_sdk = SimpleNamespace(models=SimpleNamespace(generate_content=_slow))
    client = GeminiClient(sdk_client=slow_sdk)
    fake_redis = SimpleNamespace(get=AsyncMock(return_value=None), set=AsyncMock())
    with (
        patch("app.chatbot.llm.client.get_redis_client", return_value=fake_redis),
        patch("app.chatbot.llm.client.check_rate_limit", new=AsyncMock(return_value=(True, 9))),
    ):
        assert asyncio.run(client.generate("hello", max_retries=0)) is None
    get_settings.cache_clear()
