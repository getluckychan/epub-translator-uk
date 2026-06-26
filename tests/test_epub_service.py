from __future__ import annotations

from pathlib import Path

from ebooklib import epub

from translator_app.epub_service import EpubTranslationService
from translator_app.providers.base import BaseTranslator


class FakeBookTranslator(BaseTranslator):
    name = "fake-book"
    supports_html = True
    max_request_chars = 10_000

    def translate_texts(self, texts, source_lang, target_lang):
        return [text.replace("Hello", "Привіт") for text in texts]

    def translate_html_fragments(self, fragments, source_lang, target_lang):
        return [
            fragment.replace("Hello", "Привіт").replace("Chapter", "Розділ")
            for fragment in fragments
        ]


def build_sample_epub(path: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("demo-book")
    book.set_title("Demo")
    book.set_language("en")

    chapter = epub.EpubHtml(title="Chapter", file_name="chapter.xhtml", lang="en")
    chapter.content = "<h1>Chapter</h1><p>Hello world.</p>"

    book.add_item(chapter)
    book.toc = (chapter,)
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", chapter]

    epub.write_epub(str(path), book)


def test_translate_epub_end_to_end(tmp_path):
    input_path = tmp_path / "book.epub"
    output_path = tmp_path / "book_uk.epub"
    build_sample_epub(input_path)

    service = EpubTranslationService(FakeBookTranslator())
    stats = service.translate_epub(input_path, output_path, "en", "uk")

    translated_book = epub.read_epub(str(output_path))
    chapter = translated_book.get_item_with_href("chapter.xhtml")
    chapter_content = chapter.get_content().decode("utf-8")

    assert output_path.exists()
    assert stats.chapters_translated >= 1
    assert "Привіт world." in chapter_content
