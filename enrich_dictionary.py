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
    """Ingests the full Make Me a Hanzi ground truth profiles to retain structural components."""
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
                if char:
                    # Store the complete document node to extract traditional decompositions later
                    etym_map[char] = data
            except Exception:
                continue
    return etym_map

def load_curated_lexicons():
    print("[*] Compiling curated open-source linguistic data streams...")
    component_meanings = {}
    unihan_readings = {}

    if os.path.exists(UNIHAN_READINGS_PATH):
        print(" -> Ingesting Unihan definitions and readings in a single pass...")
        with open(UNIHAN_READINGS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue
                parts = line.split("\t")
                if len(parts) >= 3:
                    codepoint = parts[0].strip()
                    field = parts[1].strip()
                    value = parts[2].strip()
                    
                    if field in ("kDefinition", "kMandarin", "kHangul"):
                        try:
                            char_code = int(codepoint.replace("U+", ""), 16)
                            char = chr(char_code)
                            
                            if field == "kDefinition":
                                component_meanings[char] = value
                            else:
                                if char not in unihan_readings:
                                    unihan_readings[char] = {"kMandarin": None, "kHangul": None}
                                unihan_readings[char][field] = value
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
                stroke_count = None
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
                    sc_node = misc_node.find('stroke_count')
                    if sc_node is not None and sc_node.text:
                        try: stroke_count = int(sc_node.text)
                        except ValueError: stroke_count = sc_node.text

                # Extract explicit Kyujitai variants and Kokuji markings
                if misc_node is not None:
                    for var_node in misc_node.findall('variant'):
                        vt = var_node.get('var_type')
                        vtext = var_node.text
                        if vt in ('jis208', 'jis212', 'jis213') and vtext:
                            decoded_char = None
                            try:
                                parts = list(map(int, vtext.split('-')))
                                if len(parts) == 2:
                                    ku, ten = parts
                                    plane = 1
                                elif len(parts) == 3:
                                    plane, ku, ten = parts
                                else:
                                    continue
                                
                                # Convert Kuten offsets to EUC byte values
                                b1 = ku + 0x20 + 0x80
                                b2 = ten + 0x20 + 0x80
                                
                                if vt == 'jis208':
                                    decoded_char = bytes([b1, b2]).decode('euc_jp', errors='ignore')
                                elif vt == 'jis212':
                                    decoded_char = bytes([0x8F, b1, b2]).decode('euc_jp', errors='ignore')
                                elif vt == 'jis213':
                                    if plane == 1:
                                        decoded_char = bytes([b1, b2]).decode('euc_jis_2004', errors='ignore')
                                    elif plane == 2:
                                        decoded_char = bytes([0x8F, b1, b2]).decode('euc_jis_2004', errors='ignore')
                            except Exception:
                                pass
                            
                            if decoded_char and decoded_char.strip() and decoded_char != lit:
                                kyujitai_variant = decoded_char
                                break

                # Identify Kokuji via lack of classical Pinyin readings or specific tags
                rm_meaning_node = char_node.find('reading_meaning')
                if rm_meaning_node is not None:
                    rmgroup_node = rm_meaning_node.find('rmgroup')
                    if rmgroup_node is not None:
                        pinyin_nodes = [r for r in rmgroup_node if r.tag == 'reading' and r.get('r_type') == 'pinyin']
                        if not pinyin_nodes:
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
                    "stroke_count": stroke_count,
                    "radical_num": rad_num, 
                    "kyujitai": kyujitai_variant,
                    "is_kokuji": is_kokuji
                }
        except Exception as e:
            print(f"[!] Error parsing Kanjidic2: {e}")

    return component_meanings, kanjidic_meta, unihan_readings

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

    master_lexicon, kanjidic_meta, unihan_readings = load_curated_lexicons()
    hanzi_etym_db = load_hanzi_etymology()
    kanjivg_map = load_kanjivg_components()

    print("\n[*] Structuring historical variant resolution bridge...")
    enriched_count = 0

    for entry in dictionary:
        kanji = entry.get("kanji")
        if not kanji:
            continue
            
        if "metadata" not in entry or entry["metadata"] is None:
            entry["metadata"] = {"grade": None, "stroke_count": None, "jlpt_level": None}
            
        if kanji in kanjivg_map:
            entry["components"] = kanjivg_map[kanji]
        
        # Populate top-level cross-lingual block for modern characters
        entry["pan_cjk_readings"] = {
            "mandarin": unihan_readings.get(kanji, {}).get("kMandarin"),
            "hangul": unihan_readings.get(kanji, {}).get("kHangul")
        }
        
        entry["historical_etymology"] = {
            "classification": "Phono-Semantic Compound (形声)",
            "semantic_anchor": "Unknown",
            "phonetic_anchor": "Unknown",
            "is_bridge_resolved": False,
            "historical_glyph": kanji,
            "traditional_components": [kanji],
            "traditional_radical": "Unknown",
            "radical_etymology": "Unknown",
            "traditional_component_definitions": {},
            "traditional_readings": {
                "mandarin": unihan_readings.get(kanji, {}).get("kMandarin"),
                "hangul": unihan_readings.get(kanji, {}).get("kHangul")
            },
            "structural_evolution_note": f"The character '{kanji}' preserves its historical structural layout, or no ancestral visual variants are mapped.",
            "component_discrepancy_warning": "None. Modern layout components align directly with ancestral etymology."
        }

        if kanji in kanjidic_meta:
            meta = kanjidic_meta[kanji]
            
            if meta["grade"] is not None: entry["metadata"]["grade"] = meta["grade"]
            if meta["jlpt"] is not None: entry["metadata"]["jlpt_level"] = meta["jlpt"]
            if meta["stroke_count"] is not None: entry["metadata"]["stroke_count"] = meta["stroke_count"]
            
            if meta["is_kokuji"]:
                entry["historical_etymology"].update({
                    "classification": "Japanese Kokuji (国字)",
                    "semantic_anchor": "Native Japanese Graphic Composite",
                    "phonetic_anchor": "None (No Chinese ancestral phonology)",
                    "is_bridge_resolved": True,
                    "historical_glyph": kanji,
                    "radical_etymology": "Native Japanese graphic development",
                    "structural_evolution_note": f"The character '{kanji}' is a native Japanese Kokuji created inside Japan; it did not evolve from a traditional Chinese text lineage.",
                    "component_discrepancy_warning": "None. Structure was built natively as a stable visual composite."
                })
            else:
                lookup_target = kanji
                is_bridged = False
                
                if meta["kyujitai"] and meta["kyujitai"] != kanji:
                    lookup_target = meta["kyujitai"]
                    is_bridged = True
                elif kanji not in hanzi_etym_db and meta["kyujitai"]:
                    lookup_target = meta["kyujitai"]
                    is_bridged = True
                
                # Map ancestral readings into the historical block based on variant resolution
                entry["historical_etymology"]["traditional_readings"] = {
                    "mandarin": unihan_readings.get(lookup_target, {}).get("kMandarin"),
                    "hangul": unihan_readings.get(lookup_target, {}).get("kHangul")
                }

                if lookup_target in hanzi_etym_db:
                    hanzi_node = hanzi_etym_db[lookup_target]
                    etym_block = hanzi_node.get("etymology", {}) or {}
                    raw_type = etym_block.get("type", "pictophonetic") if isinstance(etym_block, dict) else "pictophonetic"
                    
                    class_map = {
                        "pictophonetic": "Phono-Semantic Compound (形声)",
                        "indicative": "Simple Ideograph / Indicative (指事)",
                        "pictographic": "Pictograph (象形)",
                        "compound": "Compound Ideograph (会意)"
                    }
                    
                    entry["historical_etymology"].update({
                        "classification": class_map.get(raw_type, "Phono-Semantic Compound (形声)"),
                        "semantic_anchor": etym_block.get("semantic", "Unknown") if isinstance(etym_block, dict) else "Unknown",
                        "phonetic_anchor": etym_block.get("phonetic", "Unknown") if isinstance(etym_block, dict) else "Unknown",
                        "is_bridge_resolved": is_bridged,
                        "historical_glyph": lookup_target
                    })

                trad_glyph = meta["kyujitai"] if meta["kyujitai"] else kanji
                
                trad_comps = kanjivg_map.get(trad_glyph)
                if not trad_comps and trad_glyph in hanzi_etym_db:
                    trad_comps = hanzi_etym_db[trad_glyph].get("decomposition")
                if not trad_comps:
                    trad_comps = [trad_glyph]
                    
                entry["historical_etymology"]["traditional_components"] = trad_comps
                
                trad_defs = {}
                for tc in trad_comps:
                    trad_defs[tc] = master_lexicon.get(tc, "Structural graphic component / primitive shape")
                entry["historical_etymology"]["traditional_component_definitions"] = trad_defs
                
                trad_rad = None
                if trad_glyph in hanzi_etym_db:
                    trad_rad = hanzi_etym_db[trad_glyph].get("radical")
                if not trad_rad and meta["radical_num"]:
                    trad_rad = f"Radical {meta['radical_num']}"
                    
                entry["historical_etymology"]["traditional_radical"] = trad_rad if trad_rad else "Unknown"
                entry["historical_etymology"]["radical_etymology"] = f"Ancestral structural foundation for {trad_glyph}"
                
                modern_comps = entry.get("components", [])
                if is_bridged and modern_comps != trad_comps:
                    entry["historical_etymology"]["structural_evolution_note"] = (
                        f"CRITICAL VISUAL DISTINCTION: The modern character '{kanji}' is a simplified Shinjitai form. "
                        f"Visually, its active physical layout contains only the components {modern_comps}. "
                        f"Historically, it evolved from the traditional Kyūjitai form '{lookup_target}', "
                        f"which contains the ancestral components {trad_comps}. Notice that the historical components "
                        f"internal to '{lookup_target}' are NOT visible anywhere inside the modern character '{kanji}' "
                        f"and have been completely replaced or reduced."
                    )
                    entry["historical_etymology"]["component_discrepancy_warning"] = (
                        f"CRITICAL: The modern character '{kanji}' does NOT visually contain the historical components "
                        f"{list(set(trad_comps) - set(modern_comps))}. Do not confuse these ancestral elements with the "
                        f"modern character's layout. They exist solely inside the historical root '{lookup_target}'."
                        )
                elif is_bridged:
                    entry["historical_etymology"]["structural_evolution_note"] = (
                        f"The character '{kanji}' matches the traditional root '{lookup_target}', "
                        f"sharing a visually identical visual layout layout: {modern_comps}."
                    )

        components = entry.get("components", [])
        component_definitions = {}
        for comp in components:
            meaning = master_lexicon.get(comp, "Structural graphic component / primitive shape")
            component_definitions[comp] = meaning
        entry["component_definitions"] = component_definitions
        
        # Safely append cross-lingual regularities to the RAG text stream payload
        if "rag_payload" not in entry or not isinstance(entry["rag_payload"], str):
            entry["rag_payload"] = f"Kanji character: {kanji}"
            
        m_read = entry["pan_cjk_readings"]["mandarin"] or "None"
        h_read = entry["pan_cjk_readings"]["hangul"] or "None"
        entry["rag_payload"] += f"\nCross-Lingual Pan-CJK Readings - Mandarin: {m_read} | Hangul: {h_read}"
        
        enriched_count += 1

    with open(OUTPUT_DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)
    print(f"[+] Successfully structured and variant-bridged {enriched_count} characters.")

if __name__ == "__main__":
    enrich_pipeline()

