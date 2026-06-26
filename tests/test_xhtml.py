from __future__ import annotations

from translator_app.providers.base import BaseTranslator, TranslationError
from translator_app.xhtml import translate_markup_document, translate_xml_text_nodes


class FakeTextTranslator(BaseTranslator):
    name = "fake-text"

    def translate_texts(self, texts, source_lang, target_lang):
        replacements = {
            "Book title": "Назва книги",
            "Hello ": "Привіт ",
            "world": "світе",
            "!": "!",
            "Outside text.": "Зовнішній текст.",
        }
        return [replacements.get(text, f"[{target_lang}]{text}") for text in texts]


class FakeHtmlTranslator(FakeTextTranslator):
    name = "fake-html"
    supports_html = True
    max_request_chars = 10_000

    def translate_html_fragments(self, fragments, source_lang, target_lang):
        return [fragment.replace("Hello", "Привіт").replace("Book title", "Назва книги") for fragment in fragments]


class FakeHtmlTooLargeTranslator(FakeTextTranslator):
    name = "fake-html-too-large"
    supports_html = True
    max_request_chars = 10_000

    def translate_html_fragments(self, fragments, source_lang, target_lang):
        raise TranslationError('DeepL API error 413: {"message": "Payload too large."}')


def test_translate_xml_text_nodes_preserves_markup():
    content = """<?xml version="1.0" encoding="utf-8"?>
    <html xmlns="http://www.w3.org/1999/xhtml">
      <head><title>Book title</title></head>
      <body><p>Hello <em>world</em>!</p><script>ignore_me()</script></body>
    </html>"""

    translated = translate_xml_text_nodes(content, FakeTextTranslator(), "en", "uk")

    assert "Назва книги" in translated
    assert "<em>світе</em>" in translated
    assert "ignore_me()" in translated


def test_translate_markup_document_prefers_html_when_available():
    content = "<html><body><p>Hello world</p></body></html>"

    translated = translate_markup_document(content, FakeHtmlTranslator(), "en", "uk")

    assert "Привіт world" in translated


def test_translate_markup_document_falls_back_to_plain_text_for_large_documents():
    content = "<html><body><p>Hello <em>world</em>!</p></body></html>"
    translator = FakeHtmlTranslator()
    translator.max_request_chars = 5

    translated = translate_markup_document(content, translator, "en", "uk")

    assert "Привіт" in translated
    assert "<em>світе</em>" in translated


def test_translate_markup_document_falls_back_when_html_provider_returns_413():
    content = "<html><body><p>Hello <em>world</em>!</p></body></html>"

    translated = translate_markup_document(
        content,
        FakeHtmlTooLargeTranslator(),
        "en",
        "uk",
    )

    assert "Привіт" in translated
    assert "<em>світе</em>" in translated
