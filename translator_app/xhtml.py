from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

from lxml import etree

from .providers.base import BaseTranslator, TranslationError

SKIP_TAGS = {"script", "style", "code", "pre", "svg", "math"}
DOCTYPE_PATTERN = re.compile(r"<!DOCTYPE[^>]+>", re.IGNORECASE)


@dataclass
class TextTarget:
    node: etree._Element
    attribute: str
    original_text: str


def translate_markup_document(
    content: str,
    translator: BaseTranslator,
    source_lang: str | None,
    target_lang: str,
    force_plain_text: bool = False,
) -> str:
    if (
        translator.supports_html
        and not force_plain_text
        and len(content) <= translator.max_request_chars
    ):
        try:
            return translator.translate_html_fragments(
                [content],
                source_lang,
                target_lang,
            )[0]
        except TranslationError as exc:
            if not _should_fallback_to_text_nodes(exc):
                raise

    return translate_xml_text_nodes(content, translator, source_lang, target_lang)


def translate_xml_text_nodes(
    content: str,
    translator: BaseTranslator,
    source_lang: str | None,
    target_lang: str,
) -> str:
    parser = etree.XMLParser(recover=True, resolve_entities=False, remove_blank_text=False)
    root = etree.fromstring(content.encode("utf-8"), parser=parser)
    targets: List[TextTarget] = []
    _collect_text_targets(root, targets)

    if not targets:
        return content

    translated = translator.translate_texts(
        [target.original_text for target in targets],
        source_lang,
        target_lang,
    )

    for target, translated_text in zip(targets, translated):
        setattr(
            target.node,
            target.attribute,
            _preserve_edge_whitespace(target.original_text, translated_text),
        )

    has_xml_declaration = content.lstrip().startswith("<?xml")
    doctype_match = DOCTYPE_PATTERN.search(content)
    doctype = doctype_match.group(0) if doctype_match else None

    rendered = etree.tostring(
        root,
        encoding="utf-8",
        xml_declaration=has_xml_declaration,
        doctype=doctype,
    )
    return rendered.decode("utf-8")


def _collect_text_targets(node: etree._Element, targets: List[TextTarget], skip: bool = False) -> None:
    local_name = etree.QName(node).localname.lower() if isinstance(node.tag, str) else ""
    skip_here = skip or local_name in SKIP_TAGS

    if not skip_here and _is_meaningful_text(node.text):
        targets.append(TextTarget(node=node, attribute="text", original_text=node.text or ""))

    for child in node:
        _collect_text_targets(child, targets, skip_here)
        if not skip_here and _is_meaningful_text(child.tail):
            targets.append(TextTarget(node=child, attribute="tail", original_text=child.tail or ""))


def _is_meaningful_text(text: str | None) -> bool:
    if text is None:
        return False
    stripped = text.strip()
    if not stripped:
        return False
    if stripped.startswith("http://") or stripped.startswith("https://"):
        return False
    return True


def _preserve_edge_whitespace(original: str, translated: str) -> str:
    if not original.strip():
        return original

    translated_core = translated.strip()
    leading_match = re.match(r"^\s*", original)
    trailing_match = re.search(r"\s*$", original)
    leading = leading_match.group(0) if leading_match else ""
    trailing = trailing_match.group(0) if trailing_match else ""
    return f"{leading}{translated_core}{trailing}"


def _should_fallback_to_text_nodes(exc: TranslationError) -> bool:
    message = str(exc).lower()
    return "413" in message or "payload too large" in message
