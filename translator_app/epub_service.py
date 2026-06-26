from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Optional

import ebooklib
from ebooklib import epub

from .providers.base import BaseTranslator, TranslationStats
from .xhtml import translate_markup_document

ProgressCallback = Callable[[float, str], None]


class EpubTranslationService:
    def __init__(self, translator: BaseTranslator) -> None:
        self.translator = translator

    def translate_epub(
        self,
        input_path: str | Path,
        output_path: str | Path,
        source_lang: str | None,
        target_lang: str,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> TranslationStats:
        input_path = Path(input_path)
        output_path = Path(output_path)

        book = epub.read_epub(str(input_path))
        items = list(book.get_items())
        translatable_items = [
            item for item in items if self._is_translatable_item(item)
        ]

        stats = TranslationStats()
        total = max(len(translatable_items), 1)

        for index, item in enumerate(translatable_items, start=1):
            file_name = getattr(item, "file_name", item.get_name())
            content = item.get_content().decode("utf-8")
            translated_content = translate_markup_document(
                content=content,
                translator=self.translator,
                source_lang=source_lang,
                target_lang=target_lang,
                force_plain_text=file_name.lower().endswith(".ncx"),
            )
            item.set_content(translated_content.encode("utf-8"))

            stats.chapters_translated += 1
            stats.characters_processed += len(content)

            if progress_callback:
                progress_callback(
                    index / total,
                    f"Translated {index}/{total}: {file_name}",
                )

        self._ensure_item_uids(book)
        self._ensure_toc_uids(book)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        epub.write_epub(str(output_path), book)
        return stats

    @staticmethod
    def _is_translatable_item(item: epub.EpubItem) -> bool:
        media_type = item.media_type or ""
        is_document = item.get_type() == ebooklib.ITEM_DOCUMENT
        is_ncx = media_type == "application/x-dtbncx+xml"
        return is_document or is_ncx

    @staticmethod
    def _ensure_item_uids(book: epub.EpubBook) -> None:
        for index, item in enumerate(book.get_items(), start=1):
            if getattr(item, "uid", None):
                continue

            file_name = (
                getattr(item, "file_name", None)
                or getattr(item, "id", None)
                or f"item-{index}"
            )
            item.uid = EpubTranslationService._make_safe_uid(str(file_name), index)

    @staticmethod
    def _ensure_toc_uids(book: epub.EpubBook) -> None:
        def visit(node, counter: list[int]) -> None:
            if isinstance(node, (list, tuple)):
                for child in node:
                    visit(child, counter)
                return

            if hasattr(node, "uid") and not getattr(node, "uid", None):
                href = getattr(node, "href", None) or getattr(node, "title", None) or f"toc-{counter[0]}"
                node.uid = EpubTranslationService._make_safe_uid(str(href), counter[0])
                counter[0] += 1

            for attr_name in ("subitems", "children"):
                children = getattr(node, attr_name, None)
                if children:
                    visit(children, counter)

        visit(book.toc, [1])

    @staticmethod
    def _make_safe_uid(value: str, index: int) -> str:
        safe_uid = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-")
        return safe_uid or f"item-{index}"
