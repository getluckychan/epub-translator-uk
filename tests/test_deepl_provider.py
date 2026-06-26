from __future__ import annotations

import json

import pytest

from translator_app.providers.base import TranslationError
from translator_app.providers.deepl_provider import DeepLTranslator


class FakeResponse:
    def __init__(self, status_code, text, json_data):
        self.status_code = status_code
        self.text = text
        self._json_data = json_data

    def json(self):
        return self._json_data


def test_deepl_switches_to_free_endpoint_when_api_requests_wrong_endpoint(monkeypatch):
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append(url)
        if url.startswith("https://api.deepl.com"):
            return FakeResponse(
                403,
                '{"message":"Wrong endpoint. Use https://api-free.deepl.com. You can find more info in our docs."}',
                {},
            )
        return FakeResponse(
            200,
            "",
            {"translations": [{"text": "Привіт"}]},
        )

    monkeypatch.setattr("translator_app.providers.deepl_provider.requests.post", fake_post)

    translator = DeepLTranslator(api_key="test-key")
    result = translator.translate_texts(["Hello"], "en", "uk")

    assert result == ["Привіт"]
    assert calls == [
        "https://api.deepl.com/v2/translate",
        "https://api-free.deepl.com/v2/translate",
    ]
    assert translator.base_url == "https://api-free.deepl.com"


def test_deepl_raises_original_error_when_no_endpoint_hint_exists(monkeypatch):
    def fake_post(url, headers, json, timeout):
        return FakeResponse(403, '{"message":"Invalid auth key"}', {})

    monkeypatch.setattr("translator_app.providers.deepl_provider.requests.post", fake_post)

    translator = DeepLTranslator(api_key="test-key")

    with pytest.raises(TranslationError) as exc_info:
        translator.translate_texts(["Hello"], "en", "uk")

    assert "DeepL API error 403" in str(exc_info.value)


def test_deepl_shows_actionable_message_for_forbidden_auth(monkeypatch):
    def fake_post(url, headers, json, timeout):
        return FakeResponse(
            403,
            '{"message":"Forbidden. You can find more info in our docs: https://developers.deepl.com/docs/getting-started/auth"}',
            {},
        )

    monkeypatch.setattr("translator_app.providers.deepl_provider.requests.post", fake_post)

    translator = DeepLTranslator(api_key="test-key")

    with pytest.raises(TranslationError) as exc_info:
        translator.translate_texts(["Hello"], "en", "uk")

    assert "DeepL rejected this API key with 403 Forbidden" in str(exc_info.value)


def test_deepl_splits_large_plain_text_requests_by_payload_size(monkeypatch):
    calls = []

    def fake_post(url, headers, json, timeout):
        body_size = len(__import__("json").dumps(json, allow_nan=False).encode("utf-8"))
        calls.append(body_size)
        if body_size > 120 * 1024:
            return FakeResponse(
                413,
                '{"message":"Payload too large."}',
                {},
            )
        return FakeResponse(
            200,
            "",
            {"translations": [{"text": text.upper()} for text in json["text"]]},
        )

    monkeypatch.setattr("translator_app.providers.deepl_provider.requests.post", fake_post)

    translator = DeepLTranslator(api_key="test-key")
    long_text = "привіт " * 25_000

    result = translator.translate_texts([long_text], "ru", "uk")

    assert result == [long_text.upper()]
    assert len(calls) >= 2
    assert all(size <= 120 * 1024 for size in calls)


def test_deepl_payload_size_matches_requests_json_encoding():
    translator = DeepLTranslator(api_key="test-key")
    payload_template = {"target_lang": "UK", "preserve_formatting": True}
    texts = ["привіт " * 50]

    measured = translator._payload_size_bytes(payload_template, texts)
    expected = len(
        json.dumps(
            {"target_lang": "UK", "preserve_formatting": True, "text": texts},
            allow_nan=False,
        ).encode("utf-8")
    )

    assert measured == expected
