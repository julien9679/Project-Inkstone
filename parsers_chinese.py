# parsers_chinese.py
import os
import re
import json


def load_hanzi_etymology(path="dictionary.txt"):
    etym_map = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return etym_map
    print(" -> Ingesting Make Me a Hanzi structural etymology mapping...")
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                data = json.loads(line)
                char = data.get("character")
                if char:
                    etym_map[char] = data
            except Exception:
                continue
    return etym_map


def load_hsk_data(path="hsk30-chars.csv"):
    """
    Loads HSK 3.0 character-level data from ivankra/hsk30's hsk30-chars.csv.

    File: https://raw.githubusercontent.com/ivankra/hsk30/master/hsk30-chars.csv
    Format: CSV with header row.
    Relevant columns (located by header name, order-independent):
      - Simplified  : the character in simplified Chinese script
      - Level       : HSK 3.0 level — integer 1-6 or the string "7-9" (advanced)
      - Traditional : traditional variants, /-separated

    Both simplified forms and traditional variants are indexed.
    Level "7-9" is stored as 7.

    enrich_dictionary.py looks up by trad_root first, then simp_glyph,
    so traditional entries (話, 氣, etc.) are correctly resolved.
    """
    hsk_map = {}
    cjk     = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return hsk_map

    print(f" -> Building HSK character index from '{path}'...")

    with open(path, encoding="utf-8") as f:
        lines = f.readlines()

    if not lines:
        return hsk_map

    header    = [col.strip().strip('"') for col in lines[0].split(',')]
    simp_col  = next((i for i, h in enumerate(header) if h.lower() in ('simplified', 'char', 'character')), 0)
    level_col = next((i for i, h in enumerate(header) if h.lower() == 'level'), None)
    trad_col  = next((i for i, h in enumerate(header) if h.lower() == 'traditional'), None)

    if level_col is None:
        print(f"    [!] 'Level' column not found in header: {header}")
        return hsk_map

    count = 0
    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split(',')

        simp = parts[simp_col].strip().strip('"') if simp_col < len(parts) else ""
        if not simp:
            continue

        level_str = parts[level_col].strip().strip('"') if level_col < len(parts) else ""
        if level_str == '7-9':
            level = 7
        else:
            try:
                level = int(level_str)
            except ValueError:
                continue

        if simp not in hsk_map or level < hsk_map[simp]:
            hsk_map[simp] = level
        count += 1

        if trad_col is not None and trad_col < len(parts):
            trad_str = parts[trad_col].strip().strip('"')
            for variant in trad_str.split('/'):
                variant = variant.strip()
                for tc in cjk.findall(variant):
                    if tc not in hsk_map or level < hsk_map[tc]:
                        hsk_map[tc] = level

    print(f" -> HSK index: {len(hsk_map)} entries (simplified + traditional variants).")
    return hsk_map


def load_cedict(path="cedict.txt"):
    """
    Parses CC-CEDICT to build a Chinese compound vocabulary index.

    Format (one entry per line, comments start with #):
        Traditional Simplified [pinyin] /def1/def2/.../

    Only multi-character entries are indexed. Definitions are cleaned of
    CC-CEDICT metadata markers (CL: classifiers, 'see ...', 'also written ...' etc.).

    Pinyin is stored as space-separated numbered-tone syllables (e.g. "dian4 hua4").
    pinyin_utils._format_compound_pinyin() converts these to diacritics at display time.

    Returns:
        cedict_map:     {cjk_char: [{trad, simp, pinyin, meaning}, ...]}
        compound_index: {trad_word: {simp, pinyin, meaning}}
    """
    cedict_map     = {}
    compound_index = {}
    cjk            = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')

    _cls_strip  = re.compile(r'CL:[^\s/]+')
    _see_strip  = re.compile(r'see [^\s/]+(\[[^\]]+\])?')
    _also_strip = re.compile(r'also written [^\s/]+(\[[^\]]+\])?')
    _bracket    = re.compile(r'\[[^\]]+\]')

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return cedict_map, compound_index

    print(f" -> Parsing CC-CEDICT Chinese compound vocabulary from '{path}'...")

    count = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            try:
                bracket_start = line.index('[')
                bracket_end   = line.index(']', bracket_start)
                pinyin        = line[bracket_start + 1:bracket_end].strip()

                pre = line[:bracket_start].strip().split()
                if len(pre) < 2:
                    continue
                trad, simp = pre[0], pre[1]

                def_section = line[bracket_end + 1:].strip()
                if not def_section.startswith('/'):
                    continue
                raw_defs = [d.strip() for d in def_section.split('/') if d.strip()]

                clean_defs = []
                for d in raw_defs:
                    d = _cls_strip.sub('', d).strip()
                    d = _see_strip.sub('', d).strip()
                    d = _also_strip.sub('', d).strip()
                    d = _bracket.sub('', d).strip()
                    d = d.strip('(), ')
                    if d:
                        clean_defs.append(d)

                if not clean_defs:
                    continue

                meaning = "; ".join(clean_defs[:3])

            except (ValueError, IndexError):
                continue

            if len(trad) < 2:
                continue

            compound_entry = {"trad": trad, "simp": simp, "pinyin": pinyin, "meaning": meaning}

            if trad not in compound_index:
                compound_index[trad] = {"simp": simp, "pinyin": pinyin, "meaning": meaning}

            for char in set(cjk.findall(trad)):
                cedict_map.setdefault(char, [])
                if not any(c["trad"] == trad for c in cedict_map[char]):
                    cedict_map[char].append(compound_entry)

            count += 1

    print(
        f" -> CC-CEDICT: {count} compound entries | "
        f"{len(cedict_map)} constituent chars | "
        f"{len(compound_index)} compound forms."
    )
    return cedict_map, compound_index

