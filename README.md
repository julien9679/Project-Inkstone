<p align="center">
  <img src="Project_Inkstone_logo.png" alt="Project Inkstone" width="320">
</p>

<h1 align="center">Project Inkstone</h1>

<p align="center">
  A local, retrieval-augmented character tutor for Chinese, Japanese, and Korean.
</p>

---

Project Inkstone generates scholarly profiles of individual CJK characters — etymological decomposition, phonology, and attested compound vocabulary — drawn strictly from a curated database of open dictionaries. It runs entirely on local hardware and was built as a personal project for studying Han characters across the three languages that use them.

The guiding principle is data fidelity: the language model writes its analysis only from verified dictionary data retrieved for each character. Readings, romanisations, component meanings, and compound vocabulary are never invented — they come from the retrieval layer, not the model's parametric memory.

## Try it online

A hosted demo runs on Hugging Face Spaces — no local GPU or build required:

**🤗 [huggingface.co/spaces/julienp79/project-inkstone](https://huggingface.co/spaces/julienp79/project-inkstone)**

The Space keeps the same retrieval layer (structured lookup + dense vector search) running on CPU, but offloads generation to a serverless model (`google/gemma-3-12b-it`) in place of the local quantised Gemma, so it fits on free hardware. Its prose therefore differs slightly from a full local run.

## What it does

Given a character, Inkstone produces up to three independent profiles — Chinese, Japanese, and Korean Hanja — each with its own scholarly system prompt and each grounded in the appropriate sources:

- **Chinese** — traditional/simplified forms, Mandarin pinyin, HSK level, Kangxi radical, and CC-CEDICT compound vocabulary.
- **Japanese** — JLPT level, school grade, on'yomi (classified Go-on / Kan-on / Tō-on / Kan'yō-on) and kun'yomi, shinjitai/kyūjitai resolution, and JMdict compound vocabulary.
- **Korean Hanja** — Sino-Korean reading in Hangul with Revised Romanisation, educational grade, and authentic Korean vocabulary from Kengdic.

Asking about a bare character returns all three profiles. Including a language keyword in the query ("...in Japanese", "한자", "中文") scopes the response to that language alone.

The system also keeps a session memory. After a character has been profiled, follow-up questions ("which of those compounds is most common?", "how does the Japanese reading differ?") are answered conversationally from the stored context, rather than regenerating a full profile.

## How it works

Inkstone is a two-stage retrieval system over a precompiled character database and a dense vector index:

- A query containing CJK characters retrieves the structured record for each character and generates the per-language profiles directly.
- A query without any characters is embedded and matched against the vector index, so semantic questions ("the character for *gratitude*", "which kanji combines *water* and *blue*") resolve to candidate characters.

The character database is built once, offline, by merging a set of open dictionaries into a single enriched record per character, then compiling that into a runtime lookup table and an embedding index. The retrieval and generation paths read those artefacts at runtime; nothing is fetched online during a session.

A full module-by-module dependency map and the data-flow between build stages is in [`inkstone_schema.txt`](inkstone_schema.txt).

## Requirements

- A CUDA GPU with roughly 12 GB of VRAM. Inkstone was developed and tested on an RTX 3060 12 GB. The generation model is loaded in 4-bit NF4 quantisation; together with the embedding model and the vector index it fits comfortably within 12 GB.
- Python 3.11 or newer.
- PyTorch, Transformers, and bitsandbytes, plus a few smaller dependencies — see `requirements.txt`.

Two models are pulled from Hugging Face on first run:

- `google/gemma-4-e2b-it` — generation.
- `intfloat/multilingual-e5-base` — embeddings.

## Installation

Clone the repository and install the Python dependencies:

```bash
git clone https://github.com/julien9679/Project-Inkstone.git
cd Project-Inkstone
pip install -r requirements.txt
```

Then build the character database and vector index. The steps are ordered; each consumes the output of the previous one:

```bash
# 1. Download the open dictionaries (JMdict, Kanjidic2, KanjiVG,
#    CC-CEDICT, Kengdic, Unihan, HSK, Gyoyuk Hanja, Make Me a Hanzi).
python download_assets.py

# 2. Build the master record set: resolve traditional/shinjitai/simplified
#    variants and overlay the curated Jōyō reading data.
python init_master.py

# 3. Enrich each record with etymology, readings, grades, and the
#    verified compound vocabulary for all three languages.
python enrich_dictionary.py

# 4. Compile the runtime dictionary and the O(1) compound lookup map.
python build_assets.py

# 5. Encode every character record into the multilingual-e5-base
#    vector space. Requires CUDA; takes roughly 10–15 minutes.
python build_index.py
```

The two hand-curated input files (`joyokanji-onyomi.csv`, `joyokanji-kunyomi.csv`) are included in the repository — they are not downloaded by step 1.

## Usage

Run the interactive tutor:

```bash
python tutor_system_hf.py
```

```
Ask Project Inkstone a question (or type 'exit'): 朝

[*] CJK targets: 朝  |  Profiles: CHINESE + JAPANESE + KOREAN HANJA
======================================================================
  ◆  CHINESE PROFILE
  # Character: 朝 (正體字)
  ...
  ◆  JAPANESE PROFILE
  # Character: 朝
  ...
  ◆  KOREAN HANJA PROFILE
  # Character: 朝 (漢字 / 한자)
  ...
```

The retrieval engine can also be exercised on its own, without generation, for inspecting what the vector index returns:

```bash
python search_engine.py
```

## Architecture

The codebase is deliberately decoupled into single-purpose modules. In outline:

- **Build pipeline** — `download_assets.py`, `init_master.py`, `enrich_dictionary.py`, `build_assets.py`, `build_index.py`.
- **Parsers**, split by data source — `parsers_unihan.py`, `parsers_japanese.py`, `parsers_chinese.py`, `parsers_korean.py`.
- **Context builders**, split by language — `context_ja.py`, `context_zh.py`, `context_ko.py`, with `context_builder.py` as the dispatcher and `pinyin_utils.py` / `korean_utils.py` for romanisation.
- **Prompts**, one per language — `prompt_ja.py`, `prompt_zh.py`, `prompt_ko.py`.
- **Runtime** — `data_engine.py` (structured retrieval), `search_engine.py` (dense retrieval), `session.py` (conversational memory), `lang_detect.py` (language routing), and `tutor_system_hf.py` (the application entry point).

See [`inkstone_schema.txt`](inkstone_schema.txt) for the complete dependency graph, the per-script input/output files, and the partial-rebuild triggers.

## Data sources

Inkstone does not redistribute any of these datasets; `download_assets.py` fetches them from their original sources at build time. Each retains its own licence, and all credit belongs to the respective projects.

| Source | Provider | Licence | Used for |
|---|---|---|---|
| JMdict / JMdict_e | EDRDG | CC BY-SA 4.0 | Japanese compound vocabulary |
| Kanjidic2 | EDRDG | CC BY-SA 4.0 | Kanji metadata, readings, grades |
| KanjiVG | Ulrich Apel | CC BY-SA 3.0 | Visual component decomposition |
| CC-CEDICT | MDBG | CC BY-SA 4.0 | Chinese compound vocabulary |
| Kengdic | Joe Speigle / J. Nathan Matias | MPL 2.0 / LGPL | Korean Hanja vocabulary |
| Unihan Database | Unicode Consortium | Unicode Licence | Readings, variant mappings |
| Make Me a Hanzi | Shaunak Kishore | LGPL / Arphic PL | Character etymology |
| HSK 3.0 list | ivankra/hsk30 | see source | HSK character levels |
| Gyoyuk Hanja | rycont/hanja-grade | see source | Korean educational grades |

## Status and limitations

This is a personal research project, not a polished product. A few things are worth stating plainly:

- It has been built and tested on a single hardware configuration. Other GPUs should work, but are untested.
- The structured data (readings, grades, compounds) is verified; the surrounding scholarly *prose* is generated by the model from that data and is not itself fact-checked.
- Korean Hanja compound coverage is bounded by what Kengdic contains, which is uneven across characters.
- Output is currently English only. The model can read queries in other languages, but reliably producing its prose in the query language on a small local model is deferred to a later phase.

## Licence

The code in this repository is released under the MIT Licence (see `LICENSE`). The dictionary datasets it consumes are each governed by their own licences, listed above.

