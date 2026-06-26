from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st

from translator_app.config import (
    DEFAULT_OUTPUT_SUFFIX,
    DEFAULT_TARGET_LANGUAGE,
    LANGUAGE_OPTIONS,
)
from translator_app.epub_service import EpubTranslationService
from translator_app.factory import build_translator
from translator_app.providers.base import TranslationError

st.set_page_config(page_title="EPUB to Ukrainian", page_icon="📚", layout="wide")

PROVIDER_INFO = {
    "azure": {
        "label": "Azure Translator (cheap + free tier)",
        "quality": "Good quality, best price/value for full books.",
        "cost": "Usually the best budget cloud option.",
        "message_type": "success",
    },
    "deepl": {
        "label": "DeepL API (best quality among specialized MT tools)",
        "quality": "Best default choice when wording and literary tone matter.",
        "cost": "Higher quality, usually less budget-friendly than Azure.",
        "message_type": "info",
    },
    "argos": {
        "label": "Argos Translate (free, offline, lowest quality)",
        "quality": "Useful for zero-cost offline runs, but usually weak for books.",
        "cost": "Free and private.",
        "message_type": "warning",
    },
}
PROVIDER_ORDER = ["azure", "deepl", "argos"]


def language_label_to_code(label: str) -> str:
    for code, title in LANGUAGE_OPTIONS:
        if title == label:
            return code
    raise KeyError(label)


def main() -> None:
    st.title("EPUB Translator to Ukrainian")
    st.caption(
        "Upload an EPUB, choose a translator, and download a translated copy that keeps the book structure intact."
    )

    with st.sidebar:
        st.subheader("Provider")
        provider_name = st.selectbox(
            "Translation engine",
            options=PROVIDER_ORDER,
            index=0,
            format_func=lambda key: PROVIDER_INFO[key]["label"],
        )
        provider_info = PROVIDER_INFO[provider_name]

        st.caption(f"Quality: {provider_info['quality']}")
        st.caption(f"Cost: {provider_info['cost']}")

        if provider_info["message_type"] == "success":
            st.success("Recommended default for most EPUB books.")
        elif provider_info["message_type"] == "info":
            st.info("Use this when prose quality matters more than cost.")
        else:
            st.warning("Offline and free, but noticeably weaker for literary translation.")

        source_label = st.selectbox(
            "Source language",
            options=[title for _, title in LANGUAGE_OPTIONS],
            index=1,
            help="Argos needs an explicit source language. Azure and DeepL can use auto-detect.",
        )
        target_label = st.selectbox(
            "Target language",
            options=[title for _, title in LANGUAGE_OPTIONS if _ != "auto"],
            index=[
                title for code, title in LANGUAGE_OPTIONS if code != "auto"
            ].index("Ukrainian"),
        )

        provider_settings = {}
        if provider_name == "argos":
            provider_settings["allow_model_download"] = st.checkbox(
                "Auto-download Argos language model",
                value=True,
            )
        elif provider_name == "azure":
            provider_settings["api_key"] = st.text_input(
                "Azure API key",
                type="password",
            )
            provider_settings["region"] = st.text_input(
                "Azure region (optional but often needed)",
                value="",
            )
            provider_settings["endpoint"] = st.text_input(
                "Azure endpoint",
                value="https://api.cognitive.microsofttranslator.com",
            )
        elif provider_name == "deepl":
            provider_settings["api_key"] = st.text_input(
                "DeepL API key",
                type="password",
            )
            provider_settings["base_url"] = st.text_input(
                "DeepL base URL",
                value="https://api.deepl.com",
                help="Use https://api-free.deepl.com if your account uses the Free API endpoint. The app will also auto-retry there if DeepL returns a wrong-endpoint error.",
            )

        st.divider()
        st.markdown(
            """
            **Quick pick**

            `Azure` for the best budget/quality balance.

            `DeepL` when book wording matters most.

            `Argos` only when you need fully offline translation.
            """
        )

    uploaded_file = st.file_uploader("EPUB file", type=["epub"])

    source_code = language_label_to_code(source_label)
    target_code = language_label_to_code(target_label)
    normalized_source = None if source_code == "auto" else source_code
    output_suffix = DEFAULT_OUTPUT_SUFFIX if target_code == DEFAULT_TARGET_LANGUAGE else f"_{target_code}"

    translate_clicked = st.button("Translate EPUB", type="primary", disabled=uploaded_file is None)

    if provider_name == "argos":
        st.warning(
            "Argos is kept here as a free offline fallback. "
            "For novels and nonfiction, `Azure` or `DeepL` will usually read much better in Ukrainian."
        )
    elif provider_name == "azure":
        st.info(
            "This is the recommended default if you want a solid Ukrainian translation without paying too much."
        )
    else:
        st.info(
            "This is the best specialized MT option in the app when natural phrasing matters most."
        )

    if translate_clicked and uploaded_file is not None:
        try:
            translator = build_translator(provider_name, provider_settings)
            service = EpubTranslationService(translator)

            with tempfile.TemporaryDirectory() as temp_dir:
                temp_dir_path = Path(temp_dir)
                input_path = temp_dir_path / uploaded_file.name
                input_path.write_bytes(uploaded_file.getvalue())

                output_path = temp_dir_path / f"{input_path.stem}{output_suffix}.epub"
                progress = st.progress(0.0, text="Starting translation...")
                status_box = st.empty()

                def report_progress(value: float, message: str) -> None:
                    progress.progress(min(value, 1.0), text=message)
                    status_box.caption(message)

                stats = service.translate_epub(
                    input_path=input_path,
                    output_path=output_path,
                    source_lang=normalized_source,
                    target_lang=target_code,
                    progress_callback=report_progress,
                )

                progress.progress(1.0, text="Translation complete")
                output_bytes = output_path.read_bytes()

            st.success(
                f"Done. Translated {stats.chapters_translated} EPUB documents "
                f"and processed about {stats.characters_processed:,} characters."
            )
            st.download_button(
                "Download translated EPUB",
                data=output_bytes,
                file_name=f"{Path(uploaded_file.name).stem}{output_suffix}.epub",
                mime="application/epub+zip",
            )
        except TranslationError as exc:
            st.error(str(exc))
        except Exception as exc:  # pragma: no cover - safety net for UI runtime
            st.exception(exc)

    with st.expander("Why these engines?"):
        st.markdown(
            """
            - `Azure Translator` is the recommended default for whole books because it is usually the strongest budget option.
            - `DeepL API` is the strongest specialized machine translation option here for polished prose.
            - `Argos Translate` remains as a free offline fallback, not as the quality-first choice.
            """
        )


if __name__ == "__main__":
    main()
