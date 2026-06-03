#!/usr/bin/env python3
import csv
import json
import os

from overrides import apply_overrides

# --- Input Assets ---
UNIHAN_VARIANTS_PATH = "Unihan_Variants.txt"
UNIHAN_READINGS_PATH = "Unihan_Readings.txt"
ONYOMI_CSV_PATH = "joyokanji-onyomi.csv"
KUNYOMI_CSV_PATH = "joyokanji-kunyomi.csv"
HANZI_ETYMOLOGY_PATH = "dictionary.txt"

# --- Master Output Target ---
MASTER_DICT_PATH = "master_dictionary.json"


def parse_unihan_properties() -> dict:
    unihan_registry = {}
    targets = [UNIHAN_VARIANTS_PATH, UNIHAN_READINGS_PATH]
    print("[*] Ingesting raw Unihan structural mapping and phonology streams...")

    for path in targets:
        if not os.path.exists(path):
            print(f"    [!] Warning: Asset '{path}' missing.")
            continue

        with open(path, mode='r', encoding='utf-8') as f:
            for line in f:
                if line.startswith("#") or not line.strip():
                    continue

                parts = line.strip().split("\t")
                if len(parts) >= 3:
                    hex_str = parts[0]
                    prop_name = parts[1]
                    prop_value = parts[2]

                    try:
                        char = chr(int(hex_str[2:], 16))
                    except ValueError:
                        continue

                    if char not in unihan_registry:
                        unihan_registry[char] = {}
                    unihan_registry[char][prop_name] = prop_value

    return unihan_registry


def unicode_hex_to_chars(hex_space_string: str) -> list:
    """Converts space-delimited Unicode tokens, stripping source tags like <kJa."""
    if not hex_space_string:
        return []
    chars = []
    for token in hex_space_string.strip().split():
        if token.startswith("U+"):
            clean_token = token.split("<")[0]
            try:
                chars.append(chr(int(clean_token[2:], 16)))
            except ValueError:
                continue
    return chars


def initialize_master_topology():
    print("[*] Initializing Project Inkstone Core Master Ingestion Topology...")
    unihan_lookup = parse_unihan_properties()

    # 1. PARSE JŌYŌ CSV REFERENCE REGISTRIES
    joyo_registry = {}

    if os.path.exists(ONYOMI_CSV_PATH):
        with open(ONYOMI_CSV_PATH, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f)
            try: next(reader)
            except StopIteration: pass
            for row in reader:
                if row and row[0].strip():
                    glyph = row[0].strip()
                    joyo_registry[glyph] = {
                        "on_yomi": {
                            "go_on":    row[1].strip() if len(row) > 1 and row[1].strip() else None,
                            "kan_on":   row[2].strip() if len(row) > 2 and row[2].strip() else None,
                            "to_on":    row[3].strip() if len(row) > 3 and row[3].strip() else None,
                            "kanyo_on": row[4].strip() if len(row) > 4 and row[4].strip() else None,
                        },
                        "kun_yomi": []
                    }

    if os.path.exists(KUNYOMI_CSV_PATH):
        with open(KUNYOMI_CSV_PATH, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f)
            try: next(reader)
            except StopIteration: pass
            for row in reader:
                if row and row[0].strip():
                    glyph = row[0].strip()
                    raw_kun = row[1].strip() if len(row) > 1 else ""
                    readings = [r.strip() for r in raw_kun.replace(",", " ").split() if r.strip()]
                    if glyph not in joyo_registry:
                        joyo_registry[glyph] = {
                            "on_yomi": {"go_on": None, "kan_on": None, "to_on": None, "kanyo_on": None},
                            "kun_yomi": []
                        }
                    joyo_registry[glyph]["kun_yomi"] = readings

    # 2. COLLECT GOLD-STANDARD ROOT BOUNDARIES FROM DICTIONARY.TXT
    dict_characters = set()
    if os.path.exists(HANZI_ETYMOLOGY_PATH):
        print(f"[*] Scanning database boundaries from '{HANZI_ETYMOLOGY_PATH}'...")
        with open(HANZI_ETYMOLOGY_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip(): continue
                try:
                    data = json.loads(line)
                    char = data.get("character")
                    if char: dict_characters.add(char)
                except Exception: continue
    else:
        print(f"[!] Critical Error: '{HANZI_ETYMOLOGY_PATH}' missing.")
        return

    # 3. BUILD HYBRID VARIANT-TO-ROOT RESOLUTION MAP
    variant_to_root_map = {}
    all_source_glyphs = dict_characters.union(set(joyo_registry.keys()))

    # Priority Pass 1: Inbound Explicit Traditional Links (e.g. 気 -> 氣)
    for glyph in all_source_glyphs:
        glyph_props = unihan_lookup.get(glyph, {})
        trad_str = glyph_props.get("kTraditionalVariant")
        if trad_str:
            for trad_char in unicode_hex_to_chars(trad_str):
                if trad_char in dict_characters:
                    variant_to_root_map[glyph] = trad_char
                    break

    # Priority Pass 2: Inbound Semantic / Variant Alignment
    for glyph in all_source_glyphs:
        if glyph in variant_to_root_map:
            continue
        glyph_props = unihan_lookup.get(glyph, {})
        for prop in ["kSemanticVariant", "kSpecializedSemanticVariant", "kZVariant"]:
            if prop in glyph_props:
                for cand in unicode_hex_to_chars(glyph_props[prop]):
                    if cand in dict_characters:
                        variant_to_root_map[glyph] = cand
                        break
                if glyph in variant_to_root_map:
                    break

    # Static override injection: fills gaps where kTraditionalVariant is absent
    # or incorrect for known Tōyō/Shinjitai pairs. Applied here so overrides
    # participate in Priority Pass 3 self-anchoring and Pass 4 extension below.
    variant_to_root_map = apply_overrides(variant_to_root_map, dict_characters)

    # Priority Pass 3: Self-Anchoring Baseline Roots
    for root in dict_characters:
        if root not in variant_to_root_map:
            variant_to_root_map[root] = root

    # Priority Pass 4: Outbound Structural Extensions (Top-Down Fallback)
    for root in list(dict_characters):
        root_props = unihan_lookup.get(root, {})
        for prop in ["kSimplifiedVariant", "kSemanticVariant", "kSpecializedSemanticVariant", "kZVariant"]:
            if prop in root_props:
                for var_char in unicode_hex_to_chars(root_props[prop]):
                    if var_char not in variant_to_root_map:
                        variant_to_root_map[var_char] = root

    # 4. INSTANTIATE MASTER REGISTRY ENTRIES FROM RESOLVED ROOTS
    master_registry = {}
    for glyph, root in variant_to_root_map.items():
        if root not in master_registry and root in dict_characters:
            root_hex = f"U+{ord(root):04X}"
            root_props = unihan_lookup.get(root, {})

            simp_hex_str = root_props.get("kSimplifiedVariant")
            simplified_chars = unicode_hex_to_chars(simp_hex_str) if simp_hex_str else []
            simplified_chinese_glyph = simplified_chars[0] if simplified_chars else None

            mandarin_str = root_props.get("kMandarin")
            pinyin_list = [p.strip() for p in mandarin_str.split()] if mandarin_str else []

            master_registry[root] = {
                "traditional_root": root,
                "unicode_hex": root_hex,
                "metadata": {"is_joyo_anchored": False},
                "etymology": {"classification": "Unknown", "ancestral_components": [], "formation_detail": None},
                "regional_branches": {
                    "japanese_shinjitai": {
                        "glyph": root,
                        "is_joyo": False,
                        "readings": {
                            "on_yomi_classified": {"go_on": None, "kan_on": None, "to_on": None, "kanyo_on": None},
                            "kun_yomi": []
                        }
                    },
                    "simplified_chinese": {
                        "glyph": simplified_chinese_glyph,
                        "pinyin": pinyin_list
                    }
                },
                "rag_payload": f"Classical Ancestral Root: {root}\nUnicode Registry Hex: {root_hex}"
            }

    # 5. OVERLAY CURATED JŌYŌ DATA DIRECTLY USING THE HYBRID MAP
    print("[*] Overlaying Japanese Shinjitai branches onto resolved traditional roots...")
    for joyo_glyph, datasets in joyo_registry.items():
        root = variant_to_root_map.get(joyo_glyph)

        if not root or root not in master_registry:
            root = joyo_glyph
            if root not in master_registry:
                root_hex = f"U+{ord(root):04X}"
                root_props = unihan_lookup.get(root, {})
                mandarin_str = root_props.get("kMandarin")
                pinyin_list = [p.strip() for p in mandarin_str.split()] if mandarin_str else []

                master_registry[root] = {
                    "traditional_root": root,
                    "unicode_hex": root_hex,
                    "metadata": {"is_joyo_anchored": False},
                    "etymology": {"classification": "Unknown", "ancestral_components": [], "formation_detail": None},
                    "regional_branches": {
                        "japanese_shinjitai": {
                            "glyph": root,
                            "is_joyo": False,
                            "readings": {"on_yomi_classified": {"go_on": None, "kan_on": None, "to_on": None, "kanyo_on": None}, "kun_yomi": []}
                        },
                        "simplified_chinese": {"glyph": root, "pinyin": pinyin_list}
                    },
                    "rag_payload": f"Classical Ancestral Root: {root}\nUnicode Registry Hex: {root_hex}"
                }

        entry = master_registry[root]
        branch = entry["regional_branches"]["japanese_shinjitai"]
        branch["glyph"] = joyo_glyph
        branch["is_joyo"] = True
        branch["readings"]["on_yomi_classified"] = datasets["on_yomi"]
        branch["readings"]["kun_yomi"] = datasets["kun_yomi"]
        entry["metadata"]["is_joyo_anchored"] = True

    master_dictionary_output = list(master_registry.values())
    print(f"\n[+] Success! Instantiated {len(master_dictionary_output)} master records anchored by traditional rules.")

    with open(MASTER_DICT_PATH, mode='w', encoding='utf-8') as f:
        json.dump(master_dictionary_output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    initialize_master_topology()

