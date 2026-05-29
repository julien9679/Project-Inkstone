import json
import os
import xml.etree.ElementTree as ET

KANJI_DICT_PATH = "kanji_dictionary.json"
KANJIDIC2_XML_PATH = "kanjidic2.xml"
UNIHAN_READINGS_PATH = "Unihan_Readings.txt"
UNIHAN_IRG_PATH = "Unihan_IRGSources.txt"
KANJIVG_XML_PATH = "kanjivg.xml"
HANZI_ETYMOLOGY_PATH = "dictionary.txt"  # From Make Me a Hanzi project
OUTPUT_DICT_PATH = "kanji_dictionary.json"

def load_hanzi_etymology():
    """Ingests the Make Me a Hanzi ground truth etymological mappings."""
    etym_map = {}
    if not os.path.exists(HANZI_ETYMOLOGY_PATH):
        print(f"[!] Warning: '{HANZI_ETYMOLOGY_PATH}' missing. Fallback to basic profiles.")
        return etym_map
        
    print(" -> Ingesting Make Me a Hanzi structural etymology mapping...")
    with open(HANZI_ETYMOLOGY_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                char = data.get("character")
                etym_data = data.get("etymology")
                if char and etym_data:
                    etym_map[char] = etym_data
            except Exception:
                continue
    return etym_map

def load_curated_lexicons():
    print("[*] Compiling curated open-source linguistic data streams...")
    component_meanings = {}

    if os.path.exists(UNIHAN_READINGS_PATH):
        print(" -> Ingesting Unihan kDefinition anchors...")
        with open(UNIHAN_READINGS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                parts = line.split("\t")
                if len(parts) >= 3 and parts[1] == "kDefinition":
                    codepoint = parts[0].strip()
                    definition = parts[2].strip()
                    try:
                        char_code = int(codepoint.replace("U+", ""), 16)
                        component_meanings[chr(char_code)] = definition
                    except ValueError:
                        continue

    kanjidic_meta = {}
    if os.path.exists(KANJIDIC2_XML_PATH):
        print(" -> Parsing Kanjidic2 EDRDG character structure mapping...")
        try:
            tree = ET.parse(KANJIDIC2_XML_PATH)
            root = tree.getroot()
            
            for char_node in root:
                if char_node.tag != 'character':
                    continue
                    
                lit_node = char_node.find('literal')
                if lit_node is None or not lit_node.text:
                    continue
                lit = lit_node.text
                
                grade = None
                jlpt = None
                is_kokuji = False
                kyujitai_variant = None
                
                misc_node = char_node.find('misc')
                if misc_node is not None:
                    g_node = misc_node.find('grade')
                    if g_node is not None and g_node.text:
                        try: grade = int(g_node.text)
                        except ValueError: grade = g_node.text
                    j_node = misc_node.find('jlpt')
                    if j_node is not None and j_node.text:
                        try: jlpt = int(j_node.text)
                        except ValueError: jlpt = j_node.text
                
                # Extract explicit Kyujitai variants and Kokuji markings
                variant_nodes = char_node.findall('variant')
                for var_node in variant_nodes:
                    if var_node.get('type') == 'kyujitai' and var_node.text:
                        kyujitai_variant = var_node.text
                        break
                        
                # Identify Kokuji via lack of classical Pinyin readings or specific tags
                rm_meaning_node = char_node.find('reading_meaning')
                if rm_meaning_node is not None:
                    rmgroup_node = rm_meaning_node.find('rmgroup')
                    if rmgroup_node is not None:
                        pinyin_nodes = [r for r in rmgroup_node if r.tag == 'reading' and r.get('r_type') == 'pinyin']
                        if not pinyin_nodes:
                            # No historical Chinese pronunciation context -> Highly probable Kokuji
                            is_kokuji = True

                rad_num = None
                radical_node = char_node.find('radical')
                if radical_node is not None:
                    for rad_value in radical_node:
                        if rad_value.tag == 'rad_value' and rad_value.get('rad_type') == 'classical':
                            if rad_value.text:
                                try: rad_num = int(rad_value.text)
                                except ValueError: pass
                            break

                meanings = []
                if rm_meaning_node is not None:
                    rmgroup_node = rm_meaning_node.find('rmgroup')
                    if rmgroup_node is not None:
                        for meaning_node in rmgroup_node:
                            if meaning_node.tag == 'meaning' and 'm_lang' not in meaning_node.attrib:
                                if meaning_node.text:
                                    meanings.append(meaning_node.text)

                if meanings and lit not in component_meanings:
                    component_meanings[lit] = ", ".join(meanings[:3])
                
                kanjidic_meta[lit] = {
                    "grade": grade, 
                    "jlpt": jlpt, 
                    "radical_num": rad_num, 
                    "kyujitai": kyujitai_variant,
                    "is_kokuji": is_kokuji
                }
        except Exception as e:
            print(f"[!] Error parsing Kanjidic2: {e}")

    return component_meanings, kanjidic_meta

def load_kanjivg_components():
    print(" -> Parsing kanjivg.xml hierarchical component maps...")
    kanjivg_map = {}
    if not os.path.exists(KANJIVG_XML_PATH):
        print(f"[!] Warning: '{KANJIVG_XML_PATH}' missing.")
        return kanjivg_map

    try:
        tree = ET.parse(KANJIVG_XML_PATH)
        root = tree.getroot()
        kvg_ns = "{http://kanjivg.tagaini.net}"
        
        def extract_top_components(node, is_root=False):
            comps = []
            element = node.get(f'{kvg_ns}element') or node.get('element')
            original = node.get(f'{kvg_ns}original') or node.get('original')
            
            if not is_root and (original or element):
                return [original if original else element]
                
            for child in node:
                if child.tag == 'g':
                    comps.extend(extract_top_components(child, is_root=False))
            return comps

        for kanji_node in root:
            if kanji_node.tag != 'kanji':
                continue
            kanji_id = kanji_node.get('id')
            if not kanji_id or '_' not in kanji_id:
                continue
            try:
                char_code = int(kanji_id.split('_')[1], 16)
                kanji_char = chr(char_code)
            except ValueError:
                continue
            
            root_g = kanji_node.find('g')
            if root_g is None:
                continue
                
            root_element = root_g.get(f'{kvg_ns}element') or root_g.get('element')
            raw_components = extract_top_components(root_g, is_root=True)
            
            components = []
            for comp in raw_components:
                if comp and comp != root_element and comp not in components:
                    components.append(comp)
            if components:
                kanjivg_map[kanji_char] = components
    except Exception as e:
        print(f"[!] Error parsing KanjiVG: {e}")
    return kanjivg_map

def enrich_pipeline():
    if not os.path.exists(KANJI_DICT_PATH):
        print(f"[!] Error: Base '{KANJI_DICT_PATH}' file not found.")
        return

    with open(KANJI_DICT_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)

    master_lexicon, kanjidic_meta = load_curated_lexicons()
    hanzi_etym_db = load_hanzi_etymology()
    kanjivg_map = load_kanjivg_components()

    print("\n[*] Structuring historical variant resolution bridge...")
    enriched_count = 0

    for entry in dictionary:
        kanji = entry.get("kanji")
        if not kanji:
            continue
            
        if kanji in kanjivg_map:
            entry["components"] = kanjivg_map[kanji]
        
        # Initialize default etymology fields
        entry["historical_etymology"] = {
            "classification": "Phono-Semantic Compound (形声)",
            "semantic_anchor": "Unknown",
            "phonetic_anchor": "Unknown",
            "is_bridge_resolved": False,
            "historical_glyph": kanji
        }

        if kanji in kanjidic_meta:
            meta = kanjidic_meta[kanji]
            if meta["grade"] is not None: entry["grade"] = meta["grade"]
            if meta["jlpt"] is not None: entry["jlpt"] = meta["jlpt"]
            
            # Explicit Kokuji intercept
            if meta["is_kokuji"]:
                entry["historical_etymology"] = {
                    "classification": "Japanese Kokuji (国字)",
                    "semantic_anchor": "Native Japanese Graphic Composite",
                    "phonetic_anchor": "None (No Chinese ancestral phonology)",
                    "is_bridge_resolved": True,
                    "historical_glyph": kanji
                }
            else:
                # Resolve using the Shinjitai -> Kyujitai chain if direct lookup lacks data
                lookup_target = kanji
                is_bridged = False
                if kanji not in hanzi_etym_db and meta["kyujitai"]:
                    lookup_target = meta["kyujitai"]
                    is_bridged = True
                
                # Fetch structural metadata from the Hanzi dataset
                if lookup_target in hanzi_etym_db:
                    etym = hanzi_etym_db[lookup_target]
                    raw_type = etym.get("type", "pictophonetic")
                    
                    class_map = {
                        "pictophonetic": "Phono-Semantic Compound (形声)",
                        "indicative": "Simple Ideograph / Indicative (指事)",
                        "pictographic": "Pictograph (象形)",
                        "compound": "Compound Ideograph (会意)"
                    }
                    
                    entry["historical_etymology"] = {
                        "classification": class_map.get(raw_type, "Phono-Semantic Compound (形声)"),
                        "semantic_anchor": etym.get("semantic", "Unknown"),
                        "phonetic_anchor": etym.get("phonetic", "Unknown"),
                        "is_bridge_resolved": is_bridged,
                        "historical_glyph": lookup_target
                    }

        components = entry.get("components", [])
        component_definitions = {}
        for comp in components:
            meaning = master_lexicon.get(comp, "Structural graphic component / primitive shape")
            component_definitions[comp] = meaning
        entry["component_definitions"] = component_definitions
        enriched_count += 1

    with open(OUTPUT_DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)
    print(f"[+] Successfully structured and variant-bridged {enriched_count} characters.")

if __name__ == "__main__":
    enrich_pipeline()

