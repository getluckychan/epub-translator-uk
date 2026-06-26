from __future__ import annotations

import json
import re
from typing import List, Sequence

import requests

from .base import BaseTranslator, TranslationError

DEEPL_ENDPOINT_PATTERN = re.compile(r"https://api(?:-free)?\.deepl\.com", re.IGNORECASE)


class DeepLTranslator(BaseTranslator):
    name = "deepl"
    supports_html = True
    max_request_chars = 100_000
    max_request_body_bytes = 120 * 1024

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.deepl.com",
        timeout: int = 120,
    ) -> None:
        if not api_key.strip():
            raise TranslationError("DeepL API key is required.")
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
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
        headers = {
            "Authorization": f"DeepL-Auth-Key {self.api_key}",
            "Content-Type": "application/json",
        }
        active_base_url = self.base_url

        payload_template = {
            "target_lang": target_lang.upper(),
            "preserve_formatting": True,
        }
        if source_lang:
            payload_template["source_lang"] = source_lang.upper()
        if html_mode:
            payload_template["tag_handling"] = "html"

        if html_mode:
            batches = self._build_request_batches(list(texts), payload_template)
            for batch in batches:
                payload = dict(payload_template)
                payload["text"] = batch

                response, active_base_url = self._post_with_endpoint_fallback(
                    base_url=active_base_url,
                    headers=headers,
                    payload=payload,
                )

                data = response.json()
                translated.extend(item["text"] for item in data["translations"])
        else:
            expanded_texts, segment_counts = self._expand_plain_texts(
                list(texts),
                payload_template,
            )
            expanded_translations: List[str] = []

            for batch in self._build_request_batches(expanded_texts, payload_template):
                payload = dict(payload_template)
                payload["text"] = batch

                response, active_base_url = self._post_with_endpoint_fallback(
                    base_url=active_base_url,
                    headers=headers,
                    payload=payload,
                )

                data = response.json()
                expanded_translations.extend(
                    item["text"] for item in data["translations"]
                )

            cursor = 0
            for count in segment_counts:
                translated.append("".join(expanded_translations[cursor : cursor + count]))
                cursor += count

        self.base_url = active_base_url
        return translated

    def _post_with_endpoint_fallback(self, base_url: str, headers: dict, payload: dict):
        response = self._post_translate_request(base_url, headers, payload)
        if response.status_code < 400:
            return response, base_url

        suggested_base_url = self._extract_suggested_base_url(response.text)
        if suggested_base_url and suggested_base_url != base_url:
            retry_response = self._post_translate_request(
                suggested_base_url,
                headers,
                payload,
            )
            if retry_response.status_code < 400:
                return retry_response, suggested_base_url
            self._raise_api_error(retry_response)

        self._raise_api_error(response)

    def _post_translate_request(self, base_url: str, headers: dict, payload: dict):
        url = f"{base_url.rstrip('/')}/v2/translate"
        return requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=self.timeout,
        )

    @staticmethod
    def _extract_suggested_base_url(response_text: str) -> str | None:
        try:
            payload = json.loads(response_text)
            message = payload.get("message", "")
        except json.JSONDecodeError:
            message = response_text

        match = DEEPL_ENDPOINT_PATTERN.search(message)
        if not match:
            return None
        return match.group(0).rstrip("/")

    @staticmethod
    def _extract_message(response_text: str) -> str:
        try:
            payload = json.loads(response_text)
            message = payload.get("message", "")
            return message or response_text
        except json.JSONDecodeError:
            return response_text

    def _raise_api_error(self, response) -> None:
        message = self._extract_message(response.text)

        if response.status_code == 403 and "Forbidden" in message:
            raise TranslationError(
                "DeepL rejected this API key with 403 Forbidden. "
                "Check that you pasted an API key from DeepL's `API Keys` page, not your login password; "
                "if this is a developer key, make sure it has translation access and its usage limit is not 0. "
                "If you use DeepL API Free, the key often ends with `:fx`. "
                "DeepL docs: https://developers.deepl.com/docs/getting-started/auth"
            )

        raise TranslationError(
            f"DeepL API error {response.status_code}: {response.text}"
        )

    def _expand_plain_texts(
        self,
        texts: List[str],
        payload_template: dict,
    ) -> tuple[List[str], List[int]]:
        expanded: List[str] = []
        counts: List[int] = []

        for text in texts:
            segments = self._split_text_to_fit_payload(text, payload_template)
            expanded.extend(segments)
            counts.append(len(segments))

        return expanded, counts

    def _build_request_batches(
        self,
        texts: List[str],
        payload_template: dict,
    ) -> List[List[str]]:
        if not texts:
            return []

        batches: List[List[str]] = []
        current_batch: List[str] = []

        for text in texts:
            if self._payload_size_bytes(payload_template, [text]) > self.max_request_body_bytes:
                raise TranslationError(
                    'DeepL API error 413: {"message": "Payload too large."}'
                )

            candidate_batch = current_batch + [text]
            if (
                current_batch
                and self._payload_size_bytes(payload_template, candidate_batch)
                > self.max_request_body_bytes
            ):
                batches.append(current_batch)
                current_batch = [text]
            else:
                current_batch = candidate_batch

        if current_batch:
            batches.append(current_batch)

        return batches

    def _split_text_to_fit_payload(
        self,
        text: str,
        payload_template: dict,
    ) -> List[str]:
        if not text:
            return [text]
        if self._payload_size_bytes(payload_template, [text]) <= self.max_request_body_bytes:
            return [text]

        segments: List[str] = []
        remaining = text

        while remaining:
            cut_index = self._find_fitting_cut_index(remaining, payload_template)
            if cut_index <= 0:
                raise TranslationError(
                    'DeepL API error 413: {"message": "Payload too large."}'
                )
            segments.append(remaining[:cut_index])
            remaining = remaining[cut_index:]

        return segments

    def _find_fitting_cut_index(self, text: str, payload_template: dict) -> int:
        left = 1
        right = len(text)
        best = 0

        while left <= right:
            mid = (left + right) // 2
            candidate = text[:mid]
            if self._payload_size_bytes(payload_template, [candidate]) <= self.max_request_body_bytes:
                best = mid
                left = mid + 1
            else:
                right = mid - 1

        if best <= 0:
            return 0

        search_start = max(0, best - 1000)
        boundary_match = None
        for match in re.finditer(r"\n\n|\n|[.!?;:]\s+|,\s+|\s+", text[search_start:best]):
            boundary_match = match

        if boundary_match is not None:
            boundary_index = search_start + boundary_match.end()
            if boundary_index >= max(1, int(best * 0.6)):
                return boundary_index

        return best

    @staticmethod
    def _payload_size_bytes(payload_template: dict, texts: List[str]) -> int:
        payload = dict(payload_template)
        payload["text"] = texts
        # requests uses stdlib json.dumps with ensure_ascii=True by default,
        # so non-ASCII text expands into \\uXXXX escapes in the actual body.
        return len(json.dumps(payload, allow_nan=False).encode("utf-8"))
