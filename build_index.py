# build_index.py
import json
import os
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel

# --- Configuration ---
MODEL_ID = "intfloat/multilingual-e5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

INPUT_PAYLOAD_PATH = "final_runtime_dictionary.json"
OUTPUT_INDEX_PATH = "runtime_index.pt"


def mean_pooling(model_output, attention_mask):
    token_embeddings = model_output[0]
    input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)


def get_embedding(text: str, tokenizer, model):
    # Multilingual-E5 models require the 'passage: ' prefix for dense indexing blocks
    payload = f"passage: {text}"
    encoded = tokenizer(payload, padding=True, truncation=True, return_tensors='pt').to(DEVICE)
    with torch.no_grad():
        outputs = model(**encoded)
    vector = mean_pooling(outputs, encoded['attention_mask'])
    return F.normalize(vector, p=2, dim=1)


def main():
    if not os.path.exists(INPUT_PAYLOAD_PATH):
        raise FileNotFoundError(f"[!] Target asset '{INPUT_PAYLOAD_PATH}' missing. Run build_assets.py first.")

    print(f"Loading agnostic source data from {INPUT_PAYLOAD_PATH}...")
    with open(INPUT_PAYLOAD_PATH, "r", encoding="utf-8") as f:
        payload_data = json.load(f)

    print(f"Loading encoder '{MODEL_ID}' onto {DEVICE}...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModel.from_pretrained(MODEL_ID).to(DEVICE)
    model.eval()

    print(f"Encoding {len(payload_data)} character assets into unified vector space...")
    vectors = []

    for i, entry in enumerate(payload_data):
        if not isinstance(entry, dict) or "character" not in entry:
            continue

        glyph = entry.get("character")
        trad_root = entry.get("traditional_root", glyph)
        meta = entry.get("metadata", {}) or {}
        etym = entry.get("historical_etymology", {}) or {}
        comp_defs = entry.get("component_definitions", {}) or {}
        components = entry.get("components", []) or []

        comp_str = ", ".join([f"{c} ({comp_defs.get(c, 'primitive')})" for c in components]) if components else "None"

        branches = entry.get("regional_branches", {}) or {}
        zh_branch = branches.get("simplified_chinese", {}) or {}

        ja_readings = entry.get("readings", {}) or {}
        on_classified = ja_readings.get("on_yomi_classified", {}) or {}
        kun_readings = ja_readings.get("kun_yomi", []) or []

        go_on    = on_classified.get("go_on")    or "None documented"
        kan_on   = on_classified.get("kan_on")   or "None documented"
        to_on    = on_classified.get("to_on")    or "None documented"
        kanyo_on = on_classified.get("kanyo_on") or "None documented"
        kun_str  = ", ".join(kun_readings) if isinstance(kun_readings, list) else str(kun_readings)
        pinyin_str = ", ".join(zh_branch.get("pinyin", [])) if zh_branch.get("pinyin") else "None"

        text_to_encode = (
            f"GLYPH NODE: {glyph}\n"
            f"Traditional Root Anchor: {trad_root}\n"
            f"Is Historical Clone/Variant: {entry.get('is_historical_clone', False)}\n"
            f"JLPT Level: {meta.get('jlpt_level', 'N/A')} | Stroke Count: {meta.get('stroke_count', 'N/A')}\n"
            f"Mainland Mandarin Phonology (Pinyin): {pinyin_str}\n"
            f"Sino-Japanese Phonology (On'yomi):\n"
            f"  - Go-on (Wu reading lineage):               {go_on}\n"
            f"  - Kan-on (Han reading lineage):             {kan_on}\n"
            f"  - Tō-on (Tang reading lineage):             {to_on}\n"
            f"  - Kan'yō-on (irregular/conventional):       {kanyo_on}\n"
            f"Native Japanese Vocabulary (Kun'yomi): {kun_str if kun_str else 'None'}\n"
            f"HSK Level: {meta.get('hsk_level', 'N/A')}\n"
            f"Modern Layout Components: {comp_str}\n"
            f"Etymological Classification: {etym.get('classification', 'Unknown')}\n"
            f"Structural Evolution Notes: {etym.get('structural_evolution_note', '')}\n"
            f"Visual Discrepancy Warnings: {etym.get('component_discrepancy_warning', 'None')}"
        )

        # Append Chinese compound examples from CC-CEDICT so that semantic
        # queries like "Chinese word for telephone" or "compounds with 話"
        # resolve correctly in Path B (dense vector retrieval).
        zh_compounds = entry.get("verified_compounds_zh", [])
        if zh_compounds:
            zh_sample = "; ".join(
                f"{c['trad']} ({c['pinyin']}): {c['meaning']}"
                for c in zh_compounds[:5]
            )
            text_to_encode += f"\nChinese Compound Examples (CC-CEDICT): {zh_sample}"

        # Kengdic Korean Hanja compound examples — authentic Korean vocabulary
        ko_compounds = entry.get("verified_compounds_ko", [])
        if ko_compounds:
            ko_sample = "; ".join(
                f"{c['hangul']} ({c['trad']}, {c['rr']})"
                + (f": {c['gloss']}" if c.get("gloss") else "")
                for c in ko_compounds[:5]
            )
            text_to_encode += f"\nKorean Hanja Compound Examples (Kengdic): {ko_sample}"

        entry["rag_payload"] = text_to_encode

        vec = get_embedding(text_to_encode, tokenizer, model)
        vectors.append(vec)

        if (i + 1) % 500 == 0 or (i + 1) == len(payload_data):
            print(f" -> Processed {i + 1}/{len(payload_data)} records")

    vector_matrix = torch.cat(vectors, dim=0)

    index_payload = {
        "vector_matrix": vector_matrix.cpu(),
        "metadata": payload_data
    }

    print(f"Saving compiled binary matrix index to '{OUTPUT_INDEX_PATH}'...")
    torch.save(index_payload, OUTPUT_INDEX_PATH)
    print("Success! Offline semantic vector compilation complete.")


if __name__ == "__main__":
    main()

