# lexicon_parsers.py
import os
import re
import json
import xml.etree.ElementTree as ET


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


def load_unihan_data(path="Unihan_Readings.txt"):
    """
    Extracted tags:
      kGoOn, kKanOn, kToOn  — Japanese on'yomi
      kKorean               — Sino-Korean readings (Phase 2 readiness)
    Cantonese removed from pipeline scope.
    Kanjidic2 meanings unconditionally override Unihan kDefinition (in load_kanjidic2).
    """
    unihan_readings   = {}
    component_meanings = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return component_meanings, unihan_readings

    print(" -> Ingesting Unihan kDefinition and historical phonology arrays...")
    TARGET_TAGS = {"kGoOn", "kKanOn", "kToOn", "kKorean"}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            codepoint, tag, value = parts[0].strip(), parts[1].strip(), parts[2].strip()
            try:
                char = chr(int(codepoint.replace("U+", ""), 16))
            except ValueError:
                continue
            if tag == "kDefinition":
                component_meanings[char] = value
            elif tag in TARGET_TAGS:
                unihan_readings.setdefault(char, {})[tag] = value

    return component_meanings, unihan_readings


def load_kanjidic2(path="kanjidic2.xml", component_meanings=None):
    """Kanjidic2 meanings ALWAYS override Unihan kDefinition for the same character."""
    if component_meanings is None:
        component_meanings = {}
    kanjidic_meta = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return kanjidic_meta

    print(" -> Parsing Kanjidic2 EDRDG character structure mapping...")
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        for char_node in root:
            if char_node.tag != 'character':
                continue
            lit_node = char_node.find('literal')
            if lit_node is None or not lit_node.text:
                continue
            lit = lit_node.text

            grade = jlpt = stroke_count = None
            is_kokuji = False
            kyujitai_variant = None
            ja_on = []
            ja_kun = []
            meanings = []

            misc = char_node.find('misc')
            if misc is not None:
                for tag, attr in [('grade','grade'),('jlpt','jlpt'),('stroke_count','stroke_count')]:
                    node = misc.find(tag)
                    if node is not None and node.text:
                        try: val = int(node.text)
                        except ValueError: val = node.text
                        if tag == 'grade': grade = val
                        elif tag == 'jlpt': jlpt = val
                        else: stroke_count = val
                for var in misc.findall('variant'):
                    vt, vtext = var.get('var_type'), var.text
                    if vt in ('jis208','jis212','jis213') and vtext:
                        try:
                            parts = list(map(int, vtext.split('-')))
                            if len(parts) == 2: ku, ten = parts; plane = 1
                            elif len(parts) == 3: plane, ku, ten = parts
                            else: continue
                            b1, b2 = ku+0x20+0x80, ten+0x20+0x80
                            if vt == 'jis208':
                                dc = bytes([b1,b2]).decode('euc_jp', errors='ignore')
                            elif vt == 'jis212':
                                dc = bytes([0x8F,b1,b2]).decode('euc_jp', errors='ignore')
                            else:
                                enc = 'euc_jis_2004'
                                dc = (bytes([b1,b2]) if plane==1 else bytes([0x8F,b1,b2])).decode(enc, errors='ignore')
                            if dc and dc.strip() and dc != lit:
                                kyujitai_variant = dc; break
                        except Exception:
                            pass

            rm = char_node.find('reading_meaning')
            if rm is not None:
                rmg = rm.find('rmgroup')
                if rmg is not None:
                    if not [r for r in rmg if r.tag == 'reading' and r.get('r_type') == 'pinyin']:
                        is_kokuji = True
                    for r in rmg.findall('reading'):
                        rt = r.get('r_type')
                        if rt == 'ja_on' and r.text: ja_on.append(r.text)
                        elif rt == 'ja_kun' and r.text: ja_kun.append(r.text)
                    for m in rmg:
                        if m.tag == 'meaning' and 'm_lang' not in m.attrib and m.text:
                            meanings.append(m.text)

            rad_num = None
            radical = char_node.find('radical')
            if radical is not None:
                for rv in radical:
                    if rv.tag == 'rad_value' and rv.get('rad_type') == 'classical' and rv.text:
                        try: rad_num = int(rv.text)
                        except ValueError: pass
                        break

            if meanings:
                component_meanings[lit] = ", ".join(meanings[:3])
            kanjidic_meta[lit] = {
                "grade": grade, "jlpt": jlpt, "stroke_count": stroke_count,
                "radical_num": rad_num, "kyujitai": kyujitai_variant,
                "is_kokuji": is_kokuji, "ja_on": ja_on, "ja_kun": ja_kun
            }
    except Exception as e:
        print(f"[!] Kanjidic2 error: {e}")
    return kanjidic_meta


def load_kanjivg_components(path="kanjivg.xml"):
    kanjivg_map = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return kanjivg_map
    print(" -> Parsing kanjivg.xml hierarchical component maps...")
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        kvg_ns = "{http://kanjivg.tagaini.net}"

        def extract(node, is_root=False):
            element  = node.get(f'{kvg_ns}element') or node.get('element')
            original = node.get(f'{kvg_ns}original') or node.get('original')
            if not is_root and (original or element):
                return [original if original else element]
            comps = []
            for child in node:
                if child.tag == 'g':
                    comps.extend(extract(child))
            return comps

        for kn in root:
            if kn.tag != 'kanji': continue
            kid = kn.get('id')
            if not kid or '_' not in kid: continue
            try: kc = chr(int(kid.split('_')[1], 16))
            except ValueError: continue
            rg = kn.find('g')
            if rg is None: continue
            re_elem = rg.get(f'{kvg_ns}element') or rg.get('element')
            raw = extract(rg, is_root=True)
            comps = [c for c in raw if c and c != re_elem]
            seen = set()
            comps = [c for c in comps if not (c in seen or seen.add(c))]
            if comps:
                kanjivg_map[kc] = comps
    except Exception as e:
        print(f"[!] KanjiVG error: {e}")
    return kanjivg_map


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

    # Parse header row to locate columns by name (order-independent)
    header      = [col.strip().strip('"') for col in lines[0].split(',')]
    simp_col    = next((i for i, h in enumerate(header) if h.lower() in ('simplified', 'char', 'character')), 0)
    level_col   = next((i for i, h in enumerate(header) if h.lower() == 'level'), None)
    trad_col    = next((i for i, h in enumerate(header) if h.lower() == 'traditional'), None)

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

        # Parse level — handle "7-9" → 7
        level_str = parts[level_col].strip().strip('"') if level_col < len(parts) else ""
        if level_str == '7-9':
            level = 7
        else:
            try:
                level = int(level_str)
            except ValueError:
                continue

        # Index simplified character
        if simp not in hsk_map or level < hsk_map[simp]:
            hsk_map[simp] = level
        count += 1

        # Index traditional variants
        if trad_col is not None and trad_col < len(parts):
            trad_str = parts[trad_col].strip().strip('"')
            for variant in trad_str.split('/'):
                variant = variant.strip()
                for tc in cjk.findall(variant):
                    if tc not in hsk_map or level < hsk_map[tc]:
                        hsk_map[tc] = level

    print(f" -> HSK index: {len(hsk_map)} entries (simplified + traditional variants).")
    return hsk_map


def load_gyoyuk_data(path="gyoyuk_hanja.csv"):
    """
    Loads the Korean Ministry of Education Gyoyuk Hanja (교육한자) classification.

    Source: PANICBUTT0N/hanja_1800 on GitHub
    Contains 1800 characters: 900 middle school (중학교) + 900 high school (고등학교).

    The parser is format-tolerant: it locates the Hanja character column and the
    grade/level column by scanning headers and cell content rather than assuming
    fixed positions. Grade is normalised to 'middle' or 'high'.

    Returns: {hanja_char: 'middle' | 'high'}
    """
    gyoyuk = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return gyoyuk

    print(f" -> Loading Gyoyuk Hanja classification from '{path}'...")

    def _normalise_grade(val: str) -> str:
        v  = val.strip()
        vl = v.lower()
        # Ministry of Education binary classification
        if any(m in vl for m in ('중학교', '중', 'middle', 'junior')):
            return 'middle'
        if any(h in vl for h in ('고등학교', '고등', '고', 'high', 'senior')):
            return 'high'
        # 한국어문회 (KLH) grade format: '8급', '4급', '준3급', '특급', etc.
        if '급' in v or '특' in v:
            return v   # store as-is
        # Fallback: bare numerals used in some CSVs (1 = middle, 2 = high)
        if v == '1':
            return 'middle'
        if v == '2':
            return 'high'
        return ''

    with open(path, encoding='utf-8') as f:
        lines = f.readlines()

    if not lines:
        return gyoyuk

    # Detect header and column indices
    header = [c.strip().strip('"') for c in lines[0].split(',')]

    # Find hanja column: first column whose header contains 'hanja', 'char', '한자'
    # or fall back to column 0
    hanja_col = 0
    for i, h in enumerate(header):
        if any(k in h.lower() for k in ('hanja', 'char', '한자', '자')):
            hanja_col = i
            break

    # Find level column: any column whose header contains level/grade keywords
    level_col = None
    for i, h in enumerate(header):
        if any(k in h.lower() for k in ('level', 'grade', 'school', '급', '학교', '등급')):
            level_col = i
            break

    cjk = re.compile(r'[\u4e00-\u9fff]')
    count = 0

    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        parts = [p.strip().strip('"') for p in line.split(',')]

        # Extract Hanja character — first CJK char found in the hanja column
        hanja_cell = parts[hanja_col] if hanja_col < len(parts) else ''
        chars = cjk.findall(hanja_cell)
        if not chars:
            # Scan all columns for first CJK character
            for p in parts:
                chars = cjk.findall(p)
                if chars:
                    break
        if not chars:
            continue
        char = chars[0]

        # Extract grade
        grade = ''
        if level_col is not None and level_col < len(parts):
            grade = _normalise_grade(parts[level_col])
        if not grade:
            # Scan all columns for a grade keyword
            for p in parts:
                grade = _normalise_grade(p)
                if grade:
                    break

        if char and grade:
            gyoyuk[char] = grade
            count += 1

    print(f" -> Gyoyuk index: {count} characters classified ({sum(1 for v in gyoyuk.values() if v=='middle')} middle, {sum(1 for v in gyoyuk.values() if v=='high')} high).")
    return gyoyuk



def load_kengdic(path="kengdic.tsv"):
    """
    Load Kengdic Korean/English dictionary (garfieldnate/kengdic, MPL 2.0/LGPL).

    The TSV has columns: id, surface (Hangul word), hanja, gloss (English),
    level, created, source.

    Returns a dict keyed by each constituent Hanja character in the compound:
        { '作': [{"hangul": "작품", "hanja": "作品", "gloss": "A work of art"}, ...],
          '品': [{"hangul": "작품", "hanja": "作品", "gloss": "A work of art"}, ...] }

    Only entries where 'hanja' is populated and contains CJK characters are
    indexed. Entries mixing Hanja and Hangul in the hanja column (e.g. '改作하다')
    are skipped — those are grammatical forms, not pure compound vocabulary.
    """
    import csv as _csv

    kengdic_map = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return kengdic_map

    print(f" -> Loading Kengdic from '{path}'...")

    cjk_re   = re.compile(r'[\u4e00-\u9fff]')
    hangul_re = re.compile(r'[\uAC00-\uD7A3]')
    count    = 0

    with open(path, encoding='utf-8') as f:
        reader = _csv.DictReader(f, delimiter='\t')
        for row in reader:
            hanja_str  = (row.get('hanja')   or '').strip()
            hangul_str = (row.get('surface') or '').strip()
            gloss_str  = (row.get('gloss')   or '').strip()

            if not hanja_str or not hangul_str:
                continue

            # Skip entries mixing Hanja + Hangul in the hanja field (grammatical forms)
            if hangul_re.search(hanja_str):
                continue

            hanja_chars = cjk_re.findall(hanja_str)
            if not hanja_chars:
                continue

            entry = {"hangul": hangul_str, "hanja": hanja_str, "gloss": gloss_str}

            for char in set(hanja_chars):
                kengdic_map.setdefault(char, []).append(entry)
                count += 1

    total_chars = len(kengdic_map)
    total_with_gloss = sum(
        1 for entries in kengdic_map.values()
        for e in entries if e["gloss"]
    )
    print(f" -> Kengdic: {total_chars} characters indexed, "
          f"{count} compound entries ({total_with_gloss} with English gloss).")
    return kengdic_map


def load_cedict(path="cedict.txt"):
    """
    Parses CC-CEDICT to build a Chinese compound vocabulary index.

    Format (one entry per line, comments start with #):
        Traditional Simplified [pinyin] /def1/def2/.../

    Only multi-character entries are indexed — single-character entries are
    character-level data, not compounds. Definitions are cleaned of CC-CEDICT
    metadata markers (CL: classifiers, 'see ...', 'also written ...' etc.).

    Pinyin is stored as space-separated numbered-tone syllables (e.g. "dian4 hua4").
    context_builder._format_compound_pinyin() converts these to diacritics at
    display time.

    Returns:
        cedict_map:     {cjk_char: [{trad, simp, pinyin, meaning}, ...]}
                        Indexed by each constituent traditional CJK character.
        compound_index: {trad_word: {simp, pinyin, meaning}}
                        O(1) lookup by traditional compound form.
    """
    cedict_map    = {}
    compound_index = {}
    cjk           = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf]')

    # Patterns to strip from CC-CEDICT definition fields
    _cls_strip  = re.compile(r'CL:[^\s/]+')          # classifier notation
    _see_strip  = re.compile(r'see [^\s/]+(\[[^\]]+\])?')  # cross-references
    _also_strip = re.compile(r'also written [^\s/]+(\[[^\]]+\])?')
    _bracket    = re.compile(r'\[[^\]]+\]')           # bracketed content in defs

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

            # Split: Traditional Simplified [pinyin] /defs/
            try:
                # Pinyin is between first [ and ]
                bracket_start = line.index('[')
                bracket_end   = line.index(']', bracket_start)
                pinyin        = line[bracket_start + 1:bracket_end].strip()

                # Traditional and Simplified are before the bracket
                pre           = line[:bracket_start].strip().split()
                if len(pre) < 2:
                    continue
                trad, simp = pre[0], pre[1]

                # Definitions are after the closing ] between slashes
                def_section = line[bracket_end + 1:].strip()
                if not def_section.startswith('/'):
                    continue
                raw_defs = [d.strip() for d in def_section.split('/') if d.strip()]

                # Clean definitions — remove classifier notations and cross-refs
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

            # Only index multi-character compounds
            if len(trad) < 2:
                continue

            compound_entry = {
                "trad":    trad,
                "simp":    simp,
                "pinyin":  pinyin,
                "meaning": meaning
            }

            if trad not in compound_index:
                compound_index[trad] = {"simp": simp, "pinyin": pinyin, "meaning": meaning}

            # Index under each constituent traditional CJK character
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


def load_jmdict(path="JMdict_e.xml"):
    """
    Parses sanitized JMdict_e.xml (produced by download_assets.py).
    Returns (jmdict_map, compound_index) — empty on failure.
    """
    jmdict_map    = {}
    compound_index = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return jmdict_map, compound_index

    cjk              = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]')
    HIGH_PRI_MARKERS  = {"ichi1","news1","spec1","gai1","ichi2","news2"}

    print(" -> Parsing JMdict_e.xml compound vocabulary index (iterparse)...")
    try:
        count = 0
        for event, elem in ET.iterparse(path, events=("end",)):
            if elem.tag != "entry":
                continue  # Do NOT clear — child elements (keb, reb, gloss…) must remain
                          # in the tree until the parent <entry> end event is processed.
                          # elem.clear() on a child removes its own sub-elements, so by the
                          # time we reach </entry>, k_ele.find("keb") would return None.
                          # entry.clear() at the end of each iteration frees everything.

            k_eles = elem.findall("k_ele")
            if not k_eles:
                elem.clear(); continue

            forms     = []
            form_prio = {}
            for ke in k_eles:
                keb = ke.find("keb")
                if keb is None or not keb.text: continue
                w = keb.text.strip()
                forms.append(w)
                pris = {p.text for p in ke.findall("ke_pri") if p.text}
                form_prio[w] = bool(pris & HIGH_PRI_MARKERS)

            if not forms:
                elem.clear(); continue

            reading = None
            for re_ in elem.findall("r_ele"):
                if re_.find("re_nokanji") is not None: continue
                reb = re_.find("reb")
                if reb is not None and reb.text:
                    reading = reb.text.strip(); break

            if not reading:
                elem.clear(); continue

            parts = []
            sense = elem.find("sense")
            if sense is not None:
                for g in sense.findall("gloss"):
                    if g.text and g.text.strip():
                        parts.append(g.text.strip())
                        if len(parts) >= 3: break

            if not parts:
                elem.clear(); continue

            meaning = "; ".join(parts)

            for word in forms:
                hi = form_prio.get(word, False)
                if word not in compound_index:
                    compound_index[word] = {"reading": reading, "meaning": meaning, "high_priority": hi}
                for char in set(cjk.findall(word)):
                    if char not in jmdict_map:
                        jmdict_map[char] = []
                    if not any(c["word"] == word for c in jmdict_map[char]):
                        jmdict_map[char].append({"word": word, "reading": reading,
                                                  "meaning": meaning, "high_priority": hi})
            count += 1
            if count % 10000 == 0:
                print(f"    -> {count} entries...")
            elem.clear()

    except ET.ParseError as e:
        print(f"[!] JMdict parse error: {e}")
    except Exception as e:
        print(f"[!] JMdict error: {e}")

    print(f" -> JMdict: {count} entries | {len(jmdict_map)} chars | {len(compound_index)} compounds.")
    return jmdict_map, compound_index

