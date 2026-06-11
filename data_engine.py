# data_engine.py
import json

class InkstoneDataEngine:
    def __init__(self, dict_path="kanji_dictionary.json"):
        print(f"[*] Ingesting character database from '{dict_path}'...")
        with open(dict_path, "r", encoding="utf-8") as f:
            joyo_list = json.load(f)

        self.dictionary = {}
        for entry in joyo_list:
            # Primary key: traditional root (= entry["character"])
            key = entry.get("character") or entry.get("traditional_root")
            if key:
                self.dictionary[key] = entry

            branches = entry.get("regional_branches", {}) or {}

            # Secondary key 1: Japanese shinjitai glyph
            # Allows querying 気 to resolve 氣's entry.
            shinjitai = (branches.get("japanese_shinjitai", {}) or {}).get("glyph")
            if shinjitai and shinjitai != key and shinjitai not in self.dictionary:
                self.dictionary[shinjitai] = entry

            # Secondary key 2: Simplified Chinese glyph
            # Allows querying 话 to resolve 話's entry.
            # The not-in check preserves characters that have their own
            # independent entries (e.g. 广 as Kangxi radical 53).
            simp_zh = (branches.get("simplified_chinese", {}) or {}).get("glyph")
            if simp_zh and simp_zh != key and simp_zh not in self.dictionary:
                self.dictionary[simp_zh] = entry

        self.character_map    = self.dictionary
        self.valid_characters = set(self.dictionary.keys())

    def get_entry(self, character):
        return self.dictionary.get(character, None)

    def retrieve_character_payload(self, target_char):
        match = self.get_entry(target_char)
        if not match:
            return None

        etym              = match.get("historical_etymology", {}) or {}
        historical_glyph  = etym.get("historical_glyph", target_char)
        is_bridge_resolved = etym.get("is_bridge_resolved", False)
        is_shinjitai      = is_bridge_resolved and (historical_glyph != target_char)

        modern_components  = match.get("components", [])
        modern_definitions = match.get("component_definitions", {}) or {}

        ancestral_match = self.get_entry(historical_glyph) if is_shinjitai else match

        if is_shinjitai and ancestral_match:
            ancestral_components  = ancestral_match.get("components", [])
            ancestral_definitions = ancestral_match.get("component_definitions", {}) or {}
            final_etym = ancestral_match.get("historical_etymology", {}) or etym
        elif "traditional_components" in etym:
            ancestral_components  = etym.get("traditional_components", [])
            ancestral_definitions = etym.get("traditional_component_definitions", {}) or {}
            final_etym = etym
        else:
            ancestral_components  = modern_components
            ancestral_definitions = modern_definitions
            final_etym = etym

        meta          = match.get("metadata", {}) or {}
        readings      = match.get("readings", {}) or {}
        on_classified = readings.get("on_yomi_classified", {}) or {}
        branches      = match.get("regional_branches", {}) or {}
        zh_branch     = branches.get("simplified_chinese", {}) or {}

        return {
            "target_character":   target_char,
            "historical_glyph":   historical_glyph,
            "is_shinjitai":       is_shinjitai,
            "is_bridge_resolved": is_bridge_resolved,
            "metadata": {
                "jlpt_level":   meta.get("jlpt_level"),
                "grade":        meta.get("grade"),
                "stroke_count": meta.get("stroke_count", "N/A"),
                "hsk_level":    meta.get("hsk_level")
            },
            "readings": {
                "go_on":    on_classified.get("go_on",    "None"),
                "kan_on":   on_classified.get("kan_on",   "None"),
                "to_on":    on_classified.get("to_on",    "None"),
                "kanyo_on": on_classified.get("kanyo_on", "None"),
                "kun_yomi": readings.get("kun_yomi", [])
            },
            "modern_visuals": {
                "components":  modern_components,
                "definitions": modern_definitions
            },
            "ancestral_lineage": {
                "components":                    ancestral_components,
                "definitions":                   ancestral_definitions,
                "classification":                final_etym.get("classification", "Unknown"),
                "traditional_radical":           etym.get("traditional_radical", "Unknown"),
                "radical_etymology":             etym.get("radical_etymology", "Unclassified"),
                "structural_evolution_note":     etym.get("structural_evolution_note", ""),
                "component_discrepancy_warning": etym.get("component_discrepancy_warning", "")
            },
            # Chinese display data and compound vocabulary (CC-CEDICT sourced)
            "simplified_chinese":    zh_branch,
            "verified_compounds":    match.get("verified_compounds",    []),
            "verified_compounds_zh": match.get("verified_compounds_zh", []),
            # Korean compound vocabulary (generated from CC-CEDICT + korean_utils)
            "verified_compounds_ko": match.get("verified_compounds_ko", []),
            # Korean Hanja branch -- Hangul + RR reading from Unihan kKorean
            "korean_hanja":          (branches.get("korean_hanja") or {})
        }

