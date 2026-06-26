# EPUB Translator to Ukrainian

Small Streamlit app that translates `.epub` books while preserving EPUB structure.

It includes three backends:

- `Azure Translator` as the default recommendation for price/quality.
- `DeepL API` for the highest-quality specialized machine translation.
- `Argos Translate` as a free offline fallback.

## Why these providers

Checked on June 26, 2026 from official sources:

- `Argos Translate` is open-source, offline, and usable as a Python library.
- `Azure Translator` has an `F0` free tier with 2 million characters per month.
- `Google Cloud Translation` offers 500,000 free characters per month, but it is pricier than Azure for normal text translation, so it is not the default cloud recommendation here.
- `DeepL API Free` allows up to 500,000 characters per month, but DeepL's official plan page says that this plan can no longer be purchased by new customers.

For actual book-quality Ukrainian, this app now treats:

- `Azure` as the default practical choice.
- `DeepL` as the quality-first choice.
- `Argos` as the emergency offline choice, not the recommended literary translator.

Sources:

- https://www.argosopentech.com/
- https://azure.microsoft.com/en-us/pricing/details/translator/
- https://learn.microsoft.com/en-us/azure/ai-services/translator/service-limits
- https://cloud.google.com/translate/pricing
- https://www.deepl.com/en/products/api
- https://support.deepl.com/hc/en-us/articles/360021200939-DeepL-API-plans
- https://support.deepl.com/hc/en-us/articles/360020685720-Usage-count-and-billing-in-DeepL-API

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open the local Streamlit URL in your browser, upload an EPUB, choose a provider, and download the translated file.

To enable the fully free offline `Argos` mode, install the extra dependencies too:

```bash
pip install -r requirements-argos.txt
```

## DeepL API Free

If you already have access to a `DeepL API Free` account:

1. Sign in to your DeepL account.
2. Open the `API Keys & Limits` tab in your account.
3. Click `Create key`.
4. Give the key a name and confirm creation.
5. Copy the new key and paste it into the app.
6. Use the `https://api-free.deepl.com` endpoint.

Notes:

- DeepL documents that `API Free` authentication keys can be recognized by the `:fx` suffix.
- Do not commit your key to git or paste it into client-side code.
- In this app, the `DeepL base URL` should be `https://api-free.deepl.com` for Free API accounts.

Important:

- As of June 26, 2026, DeepL's official plan page says `DeepL API Free` can no longer be purchased by new customers.
- If you do not already have a DeepL API account, the most practical free cloud option in this project is `Azure Translator F0`, which includes 2 million characters per month.

Official references:

- https://support.deepl.com/hc/en-us/articles/360021200939-DeepL-API-plans
- https://support.deepl.com/hc/en-us/articles/360020695820-API-key-for-DeepL-API
- https://developers.deepl.com/docs/getting-started/auth
- https://developers.deepl.com/docs/getting-started/managing-api-keys

## Notes

- `Argos Translate` needs an explicit source language and may download a language model the first time.
- `Argos Translate` is optional in the install because its offline NLP stack is much heavier than the cloud-backed providers.
- The current Argos package index is heavily English-centric, so some pairs such as `ru -> uk` may be translated through an automatic bridge route like `ru -> en -> uk`.
- `Azure Translator` can auto-detect the source language and supports HTML translation.
- `DeepL` can auto-detect the source language and also supports HTML-aware translation.
- For very large XHTML files inside an EPUB, the app falls back to text-node translation to stay within provider request limits.
