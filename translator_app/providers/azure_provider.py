from __future__ import annotations

from typing import List, Sequence

import requests

from .base import BaseTranslator, TranslationError


class AzureTranslator(BaseTranslator):
    name = "azure"
    supports_html = True
    max_request_chars = 45_000

    def __init__(
        self,
        api_key: str,
        endpoint: str = "https://api.cognitive.microsofttranslator.com",
        region: str | None = None,
        timeout: int = 120,
    ) -> None:
        if not api_key.strip():
            raise TranslationError("Azure Translator API key is required.")
        self.api_key = api_key.strip()
        self.endpoint = endpoint.rstrip("/")
        self.region = region.strip() if region else None
        self.timeout = timeout

    def translate_texts(
        self,
        texts: Sequence[str],
        source_lang: str | None,
        target_lang: str,
    ) -> List[str]:
        return self._translate(texts, source_lang, target_lang, html_mode=False)

    def translate_html_fragments(
        self,
        fragments: Sequence[str],
        source_lang: str | None,
        target_lang: str,
    ) -> List[str]:
        return self._translate(fragments, source_lang, target_lang, html_mode=True)

    def _translate(
        self,
        texts: Sequence[str],
        source_lang: str | None,
        target_lang: str,
        html_mode: bool,
    ) -> List[str]:
        if not texts:
            return []

        translated: List[str] = []
        url = f"{self.endpoint}/translate"
        headers = {
            "Ocp-Apim-Subscription-Key": self.api_key,
            "Content-Type": "application/json; charset=UTF-8",
        }
        if self.region:
            headers["Ocp-Apim-Subscription-Region"] = self.region

        params = {
            "api-version": "3.0",
            "to": target_lang,
            "textType": "html" if html_mode else "plain",
        }
        if source_lang:
            params["from"] = source_lang

        for batch in self.chunk_by_char_limit(texts, self.max_request_chars, max_items=1000):
            payload = [{"Text": text} for text in batch]
            response = requests.post(
                url,
                headers=headers,
                params=params,
                json=payload,
                timeout=self.timeout,
            )
            if response.status_code >= 400:
                raise TranslationError(
                    f"Azure Translator error {response.status_code}: {response.text}"
                )

            data = response.json()
            translated.extend(item["translations"][0]["text"] for item in data)

        return translated

