from __future__ import annotations

import sys
import types

import pytest

from translator_app.providers.argos_provider import ArgosTranslator
from translator_app.providers.base import TranslationError


class FakePackage:
    def __init__(self, from_code, to_code):
        self.from_code = from_code
        self.to_code = to_code

    def download(self):
        return f"{self.from_code}->{self.to_code}"


class FakeTranslator:
    def __init__(self, fn):
        self._fn = fn

    def translate(self, text):
        return self._fn(text)


class FakeLanguage:
    def __init__(self, code, registry):
        self.code = code
        self._registry = registry

    def get_translation(self, target):
        fn = self._registry.get((self.code, target.code))
        if fn is None:
            return None
        return FakeTranslator(fn)


@pytest.fixture
def fake_argos(monkeypatch):
    installed_pairs = {}
    available_packages = [
        FakePackage("ru", "en"),
        FakePackage("en", "uk"),
    ]

    translation_fns = {
        ("ru", "en"): lambda text: text.replace("Privet", "Hello"),
        ("en", "uk"): lambda text: text.replace("Hello", "Pryvit"),
    }

    package_module = types.ModuleType("argostranslate.package")
    translate_module = types.ModuleType("argostranslate.translate")
    root_module = types.ModuleType("argostranslate")

    def update_package_index():
        return None

    def get_available_packages():
        return list(available_packages)

    def install_from_path(path):
        source, target = path.split("->")
        installed_pairs[(source, target)] = translation_fns[(source, target)]

    def get_installed_languages():
        codes = sorted(
            {
                code
                for pair in installed_pairs.keys()
                for code in pair
            }
        )
        return [FakeLanguage(code, installed_pairs) for code in codes]

    package_module.update_package_index = update_package_index
    package_module.get_available_packages = get_available_packages
    package_module.install_from_path = install_from_path
    translate_module.get_installed_languages = get_installed_languages

    root_module.package = package_module
    root_module.translate = translate_module

    monkeypatch.setitem(sys.modules, "argostranslate", root_module)
    monkeypatch.setitem(sys.modules, "argostranslate.package", package_module)
    monkeypatch.setitem(sys.modules, "argostranslate.translate", translate_module)

    return available_packages


def test_argos_uses_multi_step_route_when_direct_pair_is_missing(fake_argos):
    translator = ArgosTranslator()

    result = translator.translate_texts(["Privet"], "ru", "uk")

    assert result == ["Pryvit"]


def test_argos_raises_clear_error_when_no_route_exists(fake_argos):
    fake_argos[:] = [FakePackage("ru", "en")]
    translator = ArgosTranslator()

    with pytest.raises(TranslationError) as exc_info:
        translator.translate_texts(["Privet"], "ru", "uk")

    assert "path for ru->uk was not found" in str(exc_info.value)

