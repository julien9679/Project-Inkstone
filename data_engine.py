# data_engine.py
import json

class InkstoneDataEngine:
    def __init__(self, dict_path="kanji_dictionary.json"):
        print(f"[*] Ingesting character database from '{dict_path}'...")
        with open(dict_path, "r", encoding="utf-8") as f:
            joyo_list = json.load(f)
        
        # Aligned explicitly with the unified "character" layout structure
        self.dictionary = {}
        for entry in joyo_list:
            key = entry.get("character") or entry.get("traditional_root")
            if key:
                self.dictionary[key] = entry
                
        self.character_map = self.dictionary
        self.valid_characters = set(self.dictionary.keys())

    def get_entry(self, character):
        return self.dictionary.get(character, None)

    def retrieve_character_payload(self, target_char):
        """
        Extracts raw, decoupled data structures for a target character.
        Preserves both modern visual layers and ancestral etymological roots 
        side-by-side without blending, masking, or obliterating structural facts.
        """
        match = self.get_entry(target_char)
        if not match:
            return None

        etym = match.get("historical_etymology", {}) or {}
        historical_glyph = etym.get("historical_glyph", target_char)
        is_bridge_resolved = etym.get("is_bridge_resolved", False)
        is_shinjitai = is_bridge_resolved and (historical_glyph != target_char)

        # 1. Extract pure surface visuals (What the user physically sees on screen)
        modern_components = match.get("components", [])
        modern_definitions = match.get("component_definitions", {}) or {}

        # 2. Extract deep ancestral lineage (The ground truth etymology source)
        ancestral_match = self.get_entry(historical_glyph) if is_shinjitai else match
        
        if is_shinjitai and ancestral_match:
            ancestral_components = ancestral_match.get("components", [])
            ancestral_definitions = ancestral_match.get("component_definitions", {}) or {}
            final_etym = ancestral_match.get("historical_etymology", {}) or etym
        elif "traditional_components" in etym:
            ancestral_components = etym.get("traditional_components", [])
            ancestral_definitions = etym.get("traditional_component_definitions", {}) or {}
            final_etym = etym
        else:
            ancestral_components = modern_components
            ancestral_definitions = modern_definitions
            final_etym = etym

        # 3. Pull pristine metadata fields
        meta = match.get("metadata", {}) or {}
        readings = match.get("readings", {}) or {}
        on_classified = readings.get("on_yomi_classified", {}) or {}

        return {
            "target_character": target_char,
            "historical_glyph": historical_glyph,
            "is_shinjitai": is_shinjitai,
            "is_bridge_resolved": is_bridge_resolved,
            "metadata": {
                "jlpt_level": meta.get("jlpt_level"),
                "grade": meta.get("grade"),
                "stroke_count": meta.get("stroke_count", "N/A")
            },
            "readings": {
                "go_on": on_classified.get("go_on", "None"),
                "kan_on": on_classified.get("kan_on", "None"),
                "to_on": on_classified.get("to_on", "None"),
                "kun_yomi": readings.get("kun_yomi", [])
            },
            "modern_visuals": {
                "components": modern_components,
                "definitions": modern_definitions
            },
            "ancestral_lineage": {
                "components": ancestral_components,
                "definitions": ancestral_definitions,
                "classification": final_etym.get("classification", "Unknown"),
                "traditional_radical": etym.get("traditional_radical", "Unknown"),
                "radical_etymology": etym.get("radical_etymology", "Unclassified"),
                "structural_evolution_note": etym.get("structural_evolution_note", ""),
                "component_discrepancy_warning": etym.get("component_discrepancy_warning", "")
            }
        }

