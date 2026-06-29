# Project Inkstone

A RAG-based kanji/hanzi/hanja phonology tutoring pipeline supporting **Japanese (日本語)**, **Chinese (中文 / 正體字)**, and **Korean (한자)** with automatic language detection and dual-profile routing for ambiguous queries.

Built on **Google Gemma 4** (E2B IT) with `multilingual-e5-base` dense vector retrieval.

## Pipeline

```
step 1: python3 download_assets.py    # download XML/CSV/Unihan data
step 2: python3 init_master.py        # build master_dictionary.json from CSVs + Unihan
step 3: python3 enrich_dictionary.py  # enrich with JMdict, HSK, CC-CEDICT, Gyoyuk Hanja
step 4: python3 build_assets.py       # generate kyūjitai clones + compound map
step 5: python3 build_index.py        # create runtime_index.pt via e5 embeddings
step 6: python3 tutor_system_hf.py    # launch interactive tutor
```

## Architecture

Decoupled single-purpose modules connected by serialized JSON/PT artifacts:

| File | Role |
|------|------|
| `download_assets.py` | Downloads all upstream datasets (JMdict, kanjidic2, Unihan, CC-CEDICT, HSK, Gyoyuk Hanja, Kengdic, dictionary.txt) |
| `init_master.py` | 4-pass topology inversion resolving Unihan variant chains into `master_dictionary.json` |
| `enrich_dictionary.py` | Augments entries with readings, compounds, HSK/Gyoyuk classifications, Kengdic Korean compounds, CC-CEDICT |
| `build_assets.py` | Kyūjitai cloning, jūkugo segmentation, compound map generation |
| `build_index.py` | Builds `runtime_index.pt` with `intfloat/multilingual-e5-base` embeddings; includes Korean compound examples |
| `tutor_system_hf.py` | Interactive tutor — language detection (JA/ZH/KO), PATH A (direct lookup) / PATH B (vector search), conversation history carry-forward |
| `context_builder.py` | Formats structured payload into LLM context strings with pinyin tone conversion; Kengdic gloss support |
| `data_engine.py` | Dictionary loader with traditional root + shinjitai/simplified secondary keys |
| `search_engine.py` | Hybrid vector search using `runtime_index.pt` + `compound_map.json` |
| `lexicon_parsers.py` | All XML/CSV/text parsers (JMdict, Unihan, kanjidic2, CC-CEDICT, HSK, Gyoyuk Hanja, Kengdic, etymology) |
| `korean_utils.py` | Unihan Yale → Hangul → Revised Romanization pipeline |
| `overrides.py` | Static shinjitai→traditional fallbacks for Unihan gaps |
| `prompts.py` | Japanese, Chinese, and Korean system prompts (philologist persona) |
| `config.py` | Model ID, temperature (0.35), top_p (0.9), asset paths, explicit single-GPU device map |
| `session.py` | Conversation turn history with CJK character tracking and assistant truncation |
| `bundle_codebase.py` | Concatenates all source files into a unified context block for LLM sessions |

## Key Features

- **Three-language support** — Japanese (Jōyō kanji), Chinese (traditional/simplified), Korean (Gyoyuk Hanja)
- **Automatic language detection** — routes queries to the correct prompt profile; dual-profile generation for ambiguous input
- **Conversation carry-forward** — follows up on previously discussed characters when new input contains no CJK
- **Kyūjitai bridging** — shinjitai→traditional root resolution via Unihan `kTraditionalVariant` + manual `overrides.py` fallbacks
- **Korean compound pipeline** — real Korean vocabulary from Kengdic (garfieldnate/kengdic), indexed by constituent Hanja, replacing synthetic CC-CEDICT-derived compounds
- **Korean reading pipeline** — Unihan kKorean Yale → Hangul (Unicode syllable formula) → Revised Romanization (RR)
- **Philologist persona** — "distinguished comparative philologist with four decades of scholarly practice" across all three language prompts

## Setup

```bash
pip install -r requirements.txt
```

Dependencies: `torch>=2.6.0`, `transformers>=5.8.1`, `accelerate>=1.13.0`, `bitsandbytes>=0.49.2`, `safetensors>=0.7.0`.

Requires a HuggingFace token with access to the Gemma 4 gated model.

## Repository

- **Forgejo:** `http://192.168.0.125:3000/julien/project-inkstone`
- **Local path:** `~/ragkanji/`

Generated/downloaded files (XML, JSON, PT, text datasets, session archives, Kengdic TSV) are gitignored — only source scripts and curated CSV data are tracked.
