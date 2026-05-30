# build_assets.py
import json
import os
import copy

OUTPUT_DICT_PATH = "kanji_dictionary.json"
JUKUGO_MAP_PATH = "jukugo_map.json"

def load_target_kanji():
    """Loads the base dictionary enriched by enrich_dictionary.py."""
    if not os.path.exists(OUTPUT_DICT_PATH):
        raise FileNotFoundError(f"Base dictionary asset '{OUTPUT_DICT_PATH}' missing. Run enrich_dictionary.py first.")
    with open(OUTPUT_DICT_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)
    
    # Create a set of all base kanji characters for vocabulary filtering
    kanji_set = {entry["kanji"] for entry in dictionary if "kanji" in entry}
    return dictionary, kanji_set

def parse_priority_vocabulary(kanji_set):
    """
    Placeholder stub - replace with your actual priority vocab parsing 
    logic (e.g., reading from a Jukugo CSV/JSON source).
    """
    return []

def generate_kyujitai_variants(dictionary):
    print("[*] Project Inkstone: Scanning for Shinjitai nodes to clone into Kyūjitai variants...")
    extended_entries = []
    
    for entry in dictionary:
        target_kanji = entry.get("kanji")
        if not target_kanji:
            continue
            
        etym = entry.get("historical_etymology", {}) or {}
        historical_glyph = etym.get("historical_glyph", target_kanji)
        is_bridged = etym.get("is_bridge_resolved", False)
        
        # Identify if this is a reformed Shinjitai entry that needs cloning
        if is_bridged and historical_glyph != target_kanji:
            # Deep copy the entire entry to preserve phonology and exemplars perfectly
            kyujitai_entry = copy.deepcopy(entry)
            
            # 1. Pivot the primary key identifier to the traditional glyph
            kyujitai_entry["kanji"] = historical_glyph
            
            # Update the systemic ID to keep it tracing cleanly
            if "id" in kyujitai_entry:
                kyujitai_entry["id"] = f"{kyujitai_entry['id']}_kyu"
            
            # 2. Modify the structural profile to reflect its true traditional architecture
            kyujitai_entry["components"] = etym.get("traditional_components", [historical_glyph])
            kyujitai_entry["component_definitions"] = etym.get("traditional_component_definitions", {})
            
            # Pivot the top-level cross-lingual readings block to the traditional data streams
            trad_readings = etym.get("traditional_readings", {})
            kyujitai_entry["pan_cjk_readings"] = {
                "mandarin": trad_readings.get("mandarin"),
                "hangul": trad_readings.get("hangul")
            }
            
            # Note: traditional_radical and radical_etymology are already safely nested 
            # inside historical_etymology via deepcopy, which data_engine.py natively targets.
            
            # 3. Align perfectly with the nested metadata schema layout
            if "metadata" not in kyujitai_entry or kyujitai_entry["metadata"] is None:
                kyujitai_entry["metadata"] = {"grade": None, "stroke_count": None, "jlpt_level": None}
                
            kyujitai_entry["metadata"]["jlpt_level"] = 1  # Force traditional variants to N1/Historical domain
            kyujitai_entry["metadata"]["grade"] = "Historical / Variant"
            
            # 4. Dynamically patch the RAG payload if present and valid
            old_payload = kyujitai_entry.get("rag_payload")
            if isinstance(old_payload, str) and old_payload:
                old_header = f"Kanji character: {target_kanji}"
                new_header = f"Kanji character: {historical_glyph} (Kyūjitai Variant)"
                
                if old_payload.startswith(old_header):
                    payload = old_payload.replace(old_header, new_header, 1)
                else:
                    payload = old_payload.replace("Kanji character:", f"Kanji character: {historical_glyph} | Ex-", 1)
                
                # Replace inherited modern readings line with the authentic ancestral data
                old_readings_line = f"Cross-Lingual Pan-CJK Readings - Mandarin: {entry['pan_cjk_readings']['mandarin'] or 'None'} | Hangul: {entry['pan_cjk_readings']['hangul'] or 'None'}"
                new_readings_line = f"Cross-Lingual Pan-CJK Readings - Mandarin: {trad_readings.get('mandarin') or 'None'} | Hangul: {trad_readings.get('hangul') or 'None'}"
                payload = payload.replace(old_readings_line, new_readings_line)
                
                kyujitai_entry["rag_payload"] = payload
            
            extended_entries.append(kyujitai_entry)
            
    print(f" [+] Generated {len(extended_entries)} authentic Kyūjitai entries.")
    return extended_entries

def compile_assets():
    dictionary, kanji_set = load_target_kanji()
    kanji_vocabulary_list = parse_priority_vocabulary(kanji_set)
    
    print(f"\n[*] Processing {len(dictionary)} baseline profiles...")
    print("[*] Synchronizing RAG payload blocks with premium high-utility exemplars...")
    runtime_lookup_map = {}
    vocab_map = dict(kanji_vocabulary_list)

    for entry in dictionary:
        kanji = entry.get("kanji")
        if not kanji:
            continue
            
        matches = vocab_map.get(kanji, [])
        matches.sort(key=lambda x: x.get("rank", 99999))
        premium_selection = matches[:5]
        
        formatted_exemplars = []
        for item in premium_selection:
            display_str = f"{item['word']} ({item['reading']}): {item['gloss']}"
            formatted_exemplars.append(display_str)
            runtime_lookup_map[item['word']] = item['reading']

        # Safe guard to prevent KeyError if the exemplars sub-object is missing
        if "exemplars" not in entry or entry["exemplars"] is None:
            entry["exemplars"] = {}
        entry["exemplars"]["general"] = formatted_exemplars

    # =====================================================================
    # EXTENSION: CLONE AND EXPAND DICTIONARY BEFORE WRITING TO DISK
    # =====================================================================
    kyujitai_entries = generate_kyujitai_variants(dictionary)
    dictionary.extend(kyujitai_entries)
    # =====================================================================

    print(f"[+] Writing high-frequency data back to {OUTPUT_DICT_PATH}... Total records: {len(dictionary)}")
    with open(OUTPUT_DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)

    print(f"[+] Writing compiled runtime lookup map to {JUKUGO_MAP_PATH}...")
    with open(JUKUGO_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(runtime_lookup_map, f, ensure_ascii=False, indent=2)

    print("[+] Pipeline asset compilation complete.")

if __name__ == "__main__":
    compile_assets()

