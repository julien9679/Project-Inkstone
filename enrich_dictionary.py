#!/usr/bin/env python3
import json
import os
import copy

from lexicon_parsers import (
    load_hanzi_etymology,
    load_unihan_data,
    load_kanjidic2,
    load_kanjivg_components,
    load_jmdict
)

INPUT_MASTER_PATH   = "master_dictionary.json"
OUTPUT_ENRICHED_PATH = "enriched_master_dictionary.json"
COMPOUNDS_PER_ENTRY_CAP = 50


def enrich_pipeline():
    if not os.path.exists(INPUT_MASTER_PATH):
        print(f"[!] Error: Base '{INPUT_MASTER_PATH}' not found. Run init_master.py first.")
        return

    with open(INPUT_MASTER_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)

    print(f"[*] Loaded {len(dictionary)} entries from master topology inversion.")

    master_lexicon, unihan_readings = load_unihan_data()
    kanjidic_meta  = load_kanjidic2(component_meanings=master_lexicon)
    hanzi_etym_db  = load_hanzi_etymology()
    kanjivg_map    = load_kanjivg_components()
    jmdict_map, _  = load_jmdict()

    print("\n[*] Processing structural enrichments anchored by Traditional Roots...")
    enriched_count = 0

    for entry in dictionary:
        trad_root      = entry.get("traditional_root")
        shinjitai_glyph = entry.get("regional_branches", {}).get("japanese_shinjitai", {}).get("glyph")

        entry["character"] = trad_root

        if "metadata" not in entry or entry["metadata"] is None:
            entry["metadata"] = {}
        for key in ["grade", "stroke_count", "jlpt_level"]:
            if key not in entry["metadata"]:
                entry["metadata"][key] = None

        j_branch = entry.get("regional_branches", {}).get("japanese_shinjitai", {})
        if j_branch and j_branch.get("is_joyo"):
            entry["readings"] = copy.deepcopy(j_branch["readings"])
        else:
            entry["readings"] = {
                "on_yomi_classified": {"go_on": None, "kan_on": None, "to_on": None, "kanyo_on": None},
                "kun_yomi": []
            }

        if trad_root in kanjivg_map:
            entry["components"] = kanjivg_map[trad_root]
        else:
            entry["components"] = [trad_root]

        entry["historical_etymology"] = {
            "classification": "Phono-Semantic Compound (形声)",
            "semantic_anchor": "Unknown", "phonetic_anchor": "Unknown",
            "is_bridge_resolved": False, "historical_glyph": trad_root,
            "traditional_components": [trad_root], "traditional_radical": "Unknown",
            "radical_etymology": "Unknown", "traditional_component_definitions": {},
            "structural_evolution_note": f"The character '{trad_root}' maintains its original structural lineage.",
            "component_discrepancy_warning": "None."
        }

        meta = kanjidic_meta.get(shinjitai_glyph) or kanjidic_meta.get(trad_root)
        unihan_char_data = unihan_readings.get(trad_root) or unihan_readings.get(shinjitai_glyph, {})

        if meta:
            if meta["grade"]        is not None: entry["metadata"]["grade"]        = meta["grade"]
            if meta["jlpt"]         is not None: entry["metadata"]["jlpt_level"]   = meta["jlpt"]
            if meta["stroke_count"] is not None: entry["metadata"]["stroke_count"] = meta["stroke_count"]
            if meta.get("ja_kun"):
                entry["readings"]["kun_yomi"] = sorted(list(set(
                    entry["readings"]["kun_yomi"] + meta["ja_kun"]
                )))

        if trad_root in hanzi_etym_db:
            hanzi_node = hanzi_etym_db[trad_root]
            etym_block = hanzi_node.get("etymology", {}) or {}
            raw_type   = etym_block.get("type", "pictophonetic") if isinstance(etym_block, dict) else "pictophonetic"
            class_map  = {
                "pictophonetic": "Phono-Semantic Compound (形声)",
                "indicative":    "Simple Ideograph / Indicative (指事)",
                "pictographic":  "Pictograph (象形)",
                "compound":      "Compound Ideograph (会意)"
            }
            entry["historical_etymology"].update({
                "classification": class_map.get(raw_type, "Phono-Semantic Compound (形声)"),
                "semantic_anchor": etym_block.get("semantic", "Unknown") if isinstance(etym_block, dict) else "Unknown",
                "phonetic_anchor": etym_block.get("phonetic", "Unknown") if isinstance(etym_block, dict) else "Unknown",
                "is_bridge_resolved": (trad_root != shinjitai_glyph),
                "historical_glyph": trad_root
            })
            trad_comps = kanjivg_map.get(trad_root) or hanzi_etym_db[trad_root].get("decomposition") or [trad_root]
            entry["historical_etymology"]["traditional_components"] = trad_comps
            trad_defs  = {tc: master_lexicon.get(tc, "Graphic primitive shape") for tc in trad_comps}
            entry["historical_etymology"]["traditional_component_definitions"] = trad_defs
            trad_rad   = hanzi_etym_db[trad_root].get("radical") or \
                         (f"Radical {meta['radical_num']}" if meta and meta["radical_num"] else "Unknown")
            entry["historical_etymology"]["traditional_radical"]  = trad_rad
            entry["historical_etymology"]["radical_etymology"]    = f"Ancestral structural foundation for {trad_root}"
            if trad_root != shinjitai_glyph:
                entry["historical_etymology"]["structural_evolution_note"] = (
                    f"CRITICAL VISUAL DISTINCTION: The modern Japanese Shinjitai form is '{shinjitai_glyph}'. "
                    f"Visually, its layout has been modified. Historically, it evolved from '{trad_root}' "
                    f"which contains the authentic ancestral components {trad_comps}."
                )
                entry["historical_etymology"]["component_discrepancy_warning"] = (
                    f"CRITICAL: The modern character '{shinjitai_glyph}' does not visually preserve traditional components."
                )

        if unihan_char_data:
            on_cls = entry["readings"]["on_yomi_classified"]
            if not on_cls.get("go_on")  and unihan_char_data.get("kGoOn"):
                on_cls["go_on"]  = unihan_char_data["kGoOn"]
            if not on_cls.get("kan_on") and unihan_char_data.get("kKanOn"):
                on_cls["kan_on"] = unihan_char_data["kKanOn"]

            # --- Chinese branch: populate Cantonese from kCantonese ---
            cantonese_str = unihan_char_data.get("kCantonese", "")
            if cantonese_str:
                zh_branch = entry.get("regional_branches", {}).get("simplified_chinese", {}) or {}
                zh_branch["cantonese"] = [r.strip() for r in cantonese_str.split() if r.strip()]
                entry.setdefault("regional_branches", {})["simplified_chinese"] = zh_branch

            # kKorean stored in unihan_readings but not yet written to entries.
            # Will be routed to a dedicated korean_hanja branch in Phase 2.

        components = entry.get("components", [])
        entry["component_definitions"] = {c: master_lexicon.get(c, "Graphic primitive shape") for c in components}

        # --- Verified JMdict compounds ---
        lookup_glyph = shinjitai_glyph if shinjitai_glyph else trad_root
        raw_compounds = jmdict_map.get(lookup_glyph, [])
        if not raw_compounds and trad_root and trad_root != lookup_glyph:
            raw_compounds = jmdict_map.get(trad_root, [])
        entry["verified_compounds"] = sorted(
            raw_compounds,
            key=lambda c: (not c.get("high_priority", False), c.get("word", ""))
        )[:COMPOUNDS_PER_ENTRY_CAP]

        enriched_count += 1

    print(f"\n[*] Writing non-lossy unified arrays to: {OUTPUT_ENRICHED_PATH}")
    with open(OUTPUT_ENRICHED_PATH, mode="w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)
    print(f"[+] Successfully structured and enriched {enriched_count} core entries.")


if __name__ == "__main__":
    enrich_pipeline()

