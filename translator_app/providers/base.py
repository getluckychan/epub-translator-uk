from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable, List, Sequence


class TranslationError(RuntimeError):
    """Raised when a translation provider cannot complete a request."""


@dataclass
class TranslationStats:
    chapters_translated: int = 0
    characters_processed: int = 0


class BaseTranslator(ABC):
    name = "base"
    supports_html = False
    max_request_chars = 40_000

    @abstractmethod
    def translate_texts(
        self,
        texts: Sequence[str],
        source_lang: str | None,
        target_lang: str,
    ) -> List[str]:
        """Translate plain text strings."""

    def translate_html_fragments(
        self,
        fragments: Sequence[str],
        source_lang: str | None,
        target_lang: str,
    ) -> List[str]:
        raise TranslationError(f"{self.name} does not support HTML-aware translation.")

    @staticmethod
    def chunk_by_char_limit(
        texts: Sequence[str],
        max_chars: int,
        max_items: int | None = None,
    ) -> Iterable[Sequence[str]]:
        batch: List[str] = []
        batch_chars = 0

        for text in texts:
            text_len = len(text)
            if text_len > max_chars and not batch:
                yield [text]
                continue

            reached_item_limit = max_items is not None and len(batch) >= max_items
            reached_char_limit = batch and batch_chars + text_len > max_chars

            if reached_item_limit or reached_char_limit:
                yield batch
                batch = []
                batch_chars = 0

            batch.append(text)
            batch_chars += text_len

        if batch:
            yield batch

