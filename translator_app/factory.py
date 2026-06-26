from __future__ import annotations

from typing import Any, Dict

from .providers import ArgosTranslator, AzureTranslator, BaseTranslator, DeepLTranslator


def build_translator(provider_name: str, settings: Dict[str, Any]) -> BaseTranslator:
    provider_name = provider_name.lower()
    if provider_name == "argos":
        return ArgosTranslator(
            allow_model_download=bool(settings.get("allow_model_download", True))
        )
    if provider_name == "deepl":
        return DeepLTranslator(
            api_key=settings.get("api_key", ""),
            base_url=settings.get("base_url", "https://api.deepl.com"),
        )
    if provider_name == "azure":
        return AzureTranslator(
            api_key=settings.get("api_key", ""),
            endpoint=settings.get(
                "endpoint", "https://api.cognitive.microsofttranslator.com"
            ),
            region=settings.get("region") or None,
        )
    raise ValueError(f"Unknown provider: {provider_name}")

