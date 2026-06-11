#!/usr/bin/env python3
import json
import os
import copy

from lexicon_parsers import (
    load_hanzi_etymology,
    load_unihan_data,
    load_kanjidic2,
    load_kanjivg_components,
    load_jmdict,
    load_hsk_data,
    load_cedict,
    load_gyoyuk_data
)
from korean_utils import format_korean_reading

INPUT_MASTER_PATH    = "master_dictionary.json"
OUTPUT_ENRICHED_PATH = "enriched_master_dictionary.json"
COMPOUNDS_PER_ENTRY_CAP = 50

_CJK_RANGE = range(0x4E00, 0xA000)   # covers CJK Unified + Extension A


def _cedict_sort_key(trad_word: str, trad_root: str, hsk_data: dict) -> tuple:
    """
    Sort key for CC-CEDICT compound entries (ascending = higher priority).

    Criteria in order:
      1. Word length          — shorter compounds are more basic
      2. HSK sum              — sum of HSK levels of constituent CJK characters;
                                characters absent from hsk_data default to 7
                                (penalised relative to any in-HSK character)
      3. Headword position    — 0 if trad_root starts the compound, 1 otherwise;
                                headword compounds (話題, 電X) rank above tail ones (X話)
                                at equal HSK sum
      4. Unicode codepoints   — stability tiebreaker
    """
    cjk_chars = [c for c in trad_word if ord(c) in _CJK_RANGE]
    hsk_sum   = sum(hsk_data.get(c, 7) for c in cjk_chars)
    headword  = 0 if trad_word.startswith(trad_root) else 1
    return (len(trad_word), hsk_sum, headword, trad_word)


def enrich_pipeline():
    if not os.path.exists(INPUT_MASTER_PATH):
        print(f"[!] '{INPUT_MASTER_PATH}' not found. Run init_master.py first.")
        return

    with open(INPUT_MASTER_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)
    print(f"[*] Loaded {len(dictionary)} entries.")

    master_lexicon, unihan_readings = load_unihan_data()
    kanjidic_meta  = load_kanjidic2(component_meanings=master_lexicon)
    hanzi_etym_db  = load_hanzi_etymology()
    kanjivg_map    = load_kanjivg_components()
    jmdict_map, _  = load_jmdict()
    hsk_data       = load_hsk_data()
    cedict_map, _  = load_cedict()
    gyoyuk_data    = load_gyoyuk_data()

    print("\n[*] Processing structural enrichments...")
    enriched_count = 0

    for entry in dictionary:
        trad_root       = entry.get("traditional_root")
        shinjitai_glyph = entry.get("regional_branches", {}).get("japanese_shinjitai", {}).get("glyph")

        entry["character"] = trad_root

        entry.setdefault("metadata", {})
        for k in ["grade", "stroke_count", "jlpt_level", "hsk_level"]:
            entry["metadata"].setdefault(k, None)

        j_branch = entry.get("regional_branches", {}).get("japanese_shinjitai", {})
        if j_branch and j_branch.get("is_joyo"):
            entry["readings"] = copy.deepcopy(j_branch["readings"])
        else:
            entry["readings"] = {
                "on_yomi_classified": {"go_on": None, "kan_on": None, "to_on": None, "kanyo_on": None},
                "kun_yomi": []
            }

        entry["components"] = kanjivg_map.get(trad_root, [trad_root])

        entry["historical_etymology"] = {
            "classification": "Phono-Semantic Compound (形声)",
            "semantic_anchor": "Unknown", "phonetic_anchor": "Unknown",
            "is_bridge_resolved": False, "historical_glyph": trad_root,
            "traditional_components": [trad_root], "traditional_radical": "Unknown",
            "radical_etymology": "Unknown", "traditional_component_definitions": {},
            "structural_evolution_note": f"'{trad_root}' maintains its original structural lineage.",
            "component_discrepancy_warning": "None."
        }

        meta = kanjidic_meta.get(shinjitai_glyph) or kanjidic_meta.get(trad_root)
        unihan_char = unihan_readings.get(trad_root) or unihan_readings.get(shinjitai_glyph, {})

        if meta:
            if meta["grade"]        is not None: entry["metadata"]["grade"]        = meta["grade"]
            if meta["jlpt"]         is not None: entry["metadata"]["jlpt_level"]   = meta["jlpt"]
            if meta["stroke_count"] is not None: entry["metadata"]["stroke_count"] = meta["stroke_count"]
            if meta.get("ja_kun"):
                entry["readings"]["kun_yomi"] = sorted(set(
                    entry["readings"]["kun_yomi"] + meta["ja_kun"]
                ))

        if trad_root in hanzi_etym_db:
            node      = hanzi_etym_db[trad_root]
            etym_blk  = node.get("etymology", {}) or {}
            raw_type  = etym_blk.get("type", "pictophonetic") if isinstance(etym_blk, dict) else "pictophonetic"
            cls_map   = {
                "pictophonetic": "Phono-Semantic Compound (形声)",
                "indicative":    "Simple Ideograph / Indicative (指事)",
                "pictographic":  "Pictograph (象形)",
                "compound":      "Compound Ideograph (会意)"
            }
            entry["historical_etymology"].update({
                "classification":   cls_map.get(raw_type, "Phono-Semantic Compound (形声)"),
                "semantic_anchor":  etym_blk.get("semantic", "Unknown") if isinstance(etym_blk, dict) else "Unknown",
                "phonetic_anchor":  etym_blk.get("phonetic", "Unknown") if isinstance(etym_blk, dict) else "Unknown",
                "is_bridge_resolved": (trad_root != shinjitai_glyph),
                "historical_glyph": trad_root
            })
            trad_comps = kanjivg_map.get(trad_root) or node.get("decomposition") or [trad_root]
            entry["historical_etymology"]["traditional_components"] = trad_comps
            entry["historical_etymology"]["traditional_component_definitions"] = {
                tc: master_lexicon.get(tc, "Graphic primitive shape") for tc in trad_comps
            }
            trad_rad = node.get("radical") or \
                       (f"Radical {meta['radical_num']}" if meta and meta["radical_num"] else "Unknown")
            entry["historical_etymology"]["traditional_radical"]  = trad_rad
            entry["historical_etymology"]["radical_etymology"]    = f"Ancestral structural foundation for {trad_root}"
            if trad_root != shinjitai_glyph:
                entry["historical_etymology"]["structural_evolution_note"] = (
                    f"CRITICAL VISUAL DISTINCTION: Modern Japanese Shinjitai form is '{shinjitai_glyph}'. "
                    f"Evolved from traditional root '{trad_root}' with ancestral components {trad_comps}."
                )
                entry["historical_etymology"]["component_discrepancy_warning"] = (
                    f"CRITICAL: '{shinjitai_glyph}' does not visually preserve traditional components."
                )

        if unihan_char:
            on = entry["readings"]["on_yomi_classified"]
            if not on.get("go_on")  and unihan_char.get("kGoOn"):  on["go_on"]  = unihan_char["kGoOn"]
            if not on.get("kan_on") and unihan_char.get("kKanOn"): on["kan_on"] = unihan_char["kKanOn"]

            # --- Korean Hanja branch ---
            yale = unihan_char.get("kKorean", "")
            if yale:
                hangul, rr = format_korean_reading(yale)
                gyoyuk_grade = gyoyuk_data.get(trad_root)
                entry.setdefault("regional_branches", {})["korean_hanja"] = {
                    "yale":         yale,
                    "hangul":       hangul,
                    "rr":           rr,
                    "gyoyuk_grade": gyoyuk_grade
                }
            else:
                entry.setdefault("regional_branches", {}).setdefault("korean_hanja", {})

        entry["component_definitions"] = {
            c: master_lexicon.get(c, "Graphic primitive shape")
            for c in entry.get("components", [])
        }

        # --- HSK level ---
        # HSK wordlists use Simplified Chinese; check both trad root and simplified glyph.
        simp_glyph = (entry.get("regional_branches", {}) or {}).get("simplified_chinese", {}).get("glyph")
        hsk_level  = hsk_data.get(trad_root) or (hsk_data.get(simp_glyph) if simp_glyph else None)
        if hsk_level is not None:
            entry["metadata"]["hsk_level"] = hsk_level

        # --- Verified JMdict compounds (Japanese) ---
        lookup = shinjitai_glyph or trad_root
        raw_c  = jmdict_map.get(lookup, [])
        if not raw_c and trad_root != lookup:
            raw_c = jmdict_map.get(trad_root, [])
        entry["verified_compounds"] = sorted(
            raw_c,
            key=lambda c: (
                not c.get("high_priority", False),
                len(c.get("word", "")),    # shorter compounds are more basic
                c.get("word", "")          # Unicode tiebreaker
            )
        )[:COMPOUNDS_PER_ENTRY_CAP]

        # --- Verified CC-CEDICT compounds (Chinese) ---
        # Indexed by traditional root. Sort by word length ascending (shorter = more basic),
        # then alphabetically for stability.
        simp_glyph = (entry.get("regional_branches", {}) or {}).get("simplified_chinese", {}).get("glyph")
        raw_zh = cedict_map.get(trad_root, [])
        if not raw_zh and simp_glyph:
            raw_zh = cedict_map.get(simp_glyph, [])
        entry["verified_compounds_zh"] = sorted(
            raw_zh,
            key=lambda c: _cedict_sort_key(c.get("trad", ""), trad_root, hsk_data)
        )[:COMPOUNDS_PER_ENTRY_CAP]

        # --- Verified Korean Hanja compounds (generated from CC-CEDICT + korean_utils) ---
        # For each CC-CEDICT compound, look up kKorean from unihan_readings for every
        # constituent character and concatenate Hangul syllables.
        # Compounds where any character lacks kKorean data are skipped.
        # Note: 두음법칙 (initial sound rule) is not applied in this pass.
        raw_ko = []
        for cedict_entry in entry.get("verified_compounds_zh", []):
            trad_w  = cedict_entry.get("trad", "")
            hangul_w = ""
            rr_w     = ""
            valid    = True
            for ch in trad_w:
                if '\u4e00' <= ch <= '\u9fff':
                    ch_yale = (unihan_readings.get(ch) or {}).get("kKorean", "")
                    if not ch_yale:
                        valid = False
                        break
                    # Take the first listed reading (primary pronunciation)
                    primary_yale = ch_yale.split()[0]
                    h, r = format_korean_reading(primary_yale)
                    hangul_w += h
                    rr_w     += r
            if valid and hangul_w:
                raw_ko.append({
                    "trad":    trad_w,
                    "simp":    cedict_entry.get("simp", ""),
                    "hangul":  hangul_w,
                    "rr":      rr_w,
                    "meaning": cedict_entry.get("meaning", "")
                })
        entry["verified_compounds_ko"] = raw_ko[:COMPOUNDS_PER_ENTRY_CAP]

        enriched_count += 1

    print(f"\n[*] Writing to: {OUTPUT_ENRICHED_PATH}")
    with open(OUTPUT_ENRICHED_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)
    print(f"[+] Enriched {enriched_count} entries.")


if __name__ == "__main__":
    enrich_pipeline()

