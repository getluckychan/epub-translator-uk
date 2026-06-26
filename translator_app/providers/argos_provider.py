from __future__ import annotations

from collections import deque
from typing import Dict, List, Sequence, Tuple

from .base import BaseTranslator, TranslationError


class ArgosTranslator(BaseTranslator):
    name = "argos"
    supports_html = False
    max_request_chars = 5_000

    def __init__(self, allow_model_download: bool = True) -> None:
        self.allow_model_download = allow_model_download
        self._translator_cache: Dict[Tuple[str, str], List[object]] = {}

    def translate_texts(
        self,
        texts: Sequence[str],
        source_lang: str | None,
        target_lang: str,
    ) -> List[str]:
        if not source_lang:
            raise TranslationError(
                "Argos Translate needs an explicit source language. "
                "Choose the book language instead of auto-detect."
            )
        if not texts:
            return []

        translators = self._get_translation_pipeline(source_lang, target_lang)
        translated = list(texts)

        for translator in translators:
            translated = [
                translator.translate(text) if text else text
                for text in translated
            ]

        return translated

    def _get_translation_pipeline(self, source_lang: str, target_lang: str) -> List[object]:
        key = (source_lang, target_lang)
        if key in self._translator_cache:
            return self._translator_cache[key]

        try:
            import argostranslate.package
            import argostranslate.translate
        except ImportError as exc:
            raise TranslationError(
                "Argos Translate is not installed. "
                "Run `pip install -r requirements-argos.txt` to enable the offline mode."
            ) from exc

        route = self._find_route(source_lang, target_lang)
        if route is None:
            raise TranslationError(
                f"Argos package path for {source_lang}->{target_lang} was not found in the package index."
            )

        translators: List[object] = []
        for step_source, step_target in zip(route, route[1:]):
            self._install_model(step_source, step_target)
            translators.append(
                self._get_installed_translator(
                    argostranslate.translate,
                    step_source,
                    step_target,
                )
            )

        self._translator_cache[key] = translators
        return translators

    def _install_model(self, source_lang: str, target_lang: str) -> None:
        if not self.allow_model_download:
            raise TranslationError(
                f"Argos model for {source_lang}->{target_lang} is missing and auto-download is disabled."
            )

        try:
            import argostranslate.package
            import argostranslate.translate
        except ImportError as exc:
            raise TranslationError(
                "Argos Translate is not installed. "
                "Run `pip install -r requirements-argos.txt` to enable the offline mode."
            ) from exc

        existing = self._get_installed_translator(
            argostranslate.translate,
            source_lang,
            target_lang,
            raise_if_missing=False,
        )
        if existing is not None:
            return

        argostranslate.package.update_package_index()
        packages = argostranslate.package.get_available_packages()
        package_to_install = next(
            (
                package
                for package in packages
                if package.from_code == source_lang and package.to_code == target_lang
            ),
            None,
        )

        if package_to_install is None:
            raise TranslationError(
                f"Argos package for {source_lang}->{target_lang} was not found in the package index."
            )

        download_path = package_to_install.download()
        argostranslate.package.install_from_path(download_path)

    @staticmethod
    def _get_installed_translator(
        translate_module,
        source_lang: str,
        target_lang: str,
        raise_if_missing: bool = True,
    ):
        installed_languages = translate_module.get_installed_languages()
        source = next((lang for lang in installed_languages if lang.code == source_lang), None)
        target = next((lang for lang in installed_languages if lang.code == target_lang), None)

        translator = source.get_translation(target) if source and target else None
        if translator is None and raise_if_missing:
            raise TranslationError(
                f"Argos translator for {source_lang}->{target_lang} is not installed."
            )
        return translator

    def _find_route(self, source_lang: str, target_lang: str) -> List[str] | None:
        if source_lang == target_lang:
            return [source_lang]

        try:
            import argostranslate.package
        except ImportError as exc:
            raise TranslationError(
                "Argos Translate is not installed. "
                "Run `pip install -r requirements-argos.txt` to enable the offline mode."
            ) from exc

        argostranslate.package.update_package_index()
        packages = argostranslate.package.get_available_packages()

        graph: Dict[str, List[str]] = {}
        for package in packages:
            graph.setdefault(package.from_code, []).append(package.to_code)

        queue = deque([[source_lang]])
        visited = {source_lang}

        while queue:
            path = queue.popleft()
            current = path[-1]
            for neighbor in graph.get(current, []):
                if neighbor in visited:
                    continue
                next_path = path + [neighbor]
                if neighbor == target_lang:
                    return next_path
                visited.add(neighbor)
                queue.append(next_path)

        return None
