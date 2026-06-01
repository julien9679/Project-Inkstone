import json
import os
import copy

# --- I/O Pathing ---
INPUT_DICT_PATH = "enriched_master_dictionary.json"  # Agnostic input
OUTPUT_DICT_PATH = "final_runtime_dictionary.json"    # Final compiled RAG payload
JUKUGO_MAP_PATH = "jukugo_map.json"

def load_target_dataset():
    """Loads the enriched dictionary pipeline output."""
    if not os.path.exists(INPUT_DICT_PATH):
        raise FileNotFoundError(f"Asset '{INPUT_DICT_PATH}' missing. Run enrich_dictionary.py first.")
    with open(INPUT_DICT_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)
    
    # Generate surface set for vocabulary indexing
    surface_set = {entry["character"] for entry in dictionary if "character" in entry}
    return dictionary, surface_set

def generate_historical_clones(dictionary):
    """
    Scans the topology for bridged historical variants (e.g., Kyūjitai)
    and clones their profiles to ensure full index reachability.
    """
    print("[*] Project Inkstone: Scanning for structural bridge nodes to clone...")
    extended_entries = []
    
    for entry in dictionary:
        target_glyph = entry.get("character")
        etym = entry.get("historical_etymology", {}) or {}
        historical_glyph = etym.get("historical_glyph", target_glyph)
        
        # If the historical form differs from the active, we clone the entry
        # so RAG engines can find the record via the classical character
        if historical_glyph != target_glyph and etym.get("is_bridge_resolved"):
            clone = copy.deepcopy(entry)
            clone["character"] = historical_glyph
            clone["is_historical_clone"] = True
            extended_entries.append(clone)
            
    return extended_entries

def compile_assets():
    dictionary, surface_set = load_target_dataset()
    
    # 1. Expand topology with historical variants
    historical_clones = generate_historical_clones(dictionary)
    dictionary.extend(historical_clones)

    # 2. Compile Runtime Map
    runtime_lookup_map = {}
    for entry in dictionary:
        # Index for RAG retrieval
        runtime_lookup_map[entry["character"]] = entry.get("metadata", {}).get("jlpt_level", "N/A")

    # 3. Final Write
    print(f"[+] Compiling high-frequency RAG data... Total records: {len(dictionary)}")
    with open(OUTPUT_DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)

    with open(JUKUGO_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(runtime_lookup_map, f, ensure_ascii=False, indent=2)

    print(f"[+] Final pipeline complete. Ready for ingestion: {OUTPUT_DICT_PATH}")

if __name__ == "__main__":
    compile_assets()

