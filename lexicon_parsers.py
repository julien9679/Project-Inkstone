# lexicon_parsers.py
import os
import re
import json
import xml.etree.ElementTree as ET

def load_hanzi_etymology(path="dictionary.txt"):
    """Ingests the full Make Me a Hanzi ground truth profiles."""
    etym_map = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Fallback to basic profiles.")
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
    Parses Unihan_Readings.txt to extract definitions and reading data.

    Japanese On'yomi (kGoOn, kKanOn, kToOn) feed the Japanese pipeline.
    Cantonese (kCantonese) feeds the Chinese display pipeline (Phase 1).
    Korean (kKorean) is extracted for Phase 2 readiness; not yet consumed
    by any prompt or context builder.

    Definition precedence: Kanjidic2 meanings always override Unihan kDefinition
    for the same character — applied unconditionally in load_kanjidic2().
    """
    unihan_readings = {}
    component_meanings = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return component_meanings, unihan_readings

    print(" -> Ingesting Unihan kDefinition and historical phonology arrays...")

    TARGET_TAGS = {"kGoOn", "kKanOn", "kToOn", "kCantonese", "kKorean"}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) >= 3:
                codepoint = parts[0].strip()
                tag       = parts[1].strip()
                value     = parts[2].strip()
                try:
                    char = chr(int(codepoint.replace("U+", ""), 16))
                except ValueError:
                    continue

                if tag == "kDefinition":
                    component_meanings[char] = value
                elif tag in TARGET_TAGS:
                    if char not in unihan_readings:
                        unihan_readings[char] = {}
                    unihan_readings[char][tag] = value

    return component_meanings, unihan_readings


def load_kanjidic2(path="kanjidic2.xml", component_meanings=None):
    """
    Parses Kanjidic2 to map metadata, readings (ja_on/ja_kun), and semantic meanings.
    Kanjidic2 meanings ALWAYS override Unihan kDefinition for the same character.
    """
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
            ja_on_readings = []
            ja_kun_readings = []
            meanings = []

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

                for var_node in misc_node.findall('variant'):
                    vt    = var_node.get('var_type')
                    vtext = var_node.text
                    if vt in ('jis208', 'jis212', 'jis213') and vtext:
                        decoded_char = None
                        try:
                            parts = list(map(int, vtext.split('-')))
                            if len(parts) == 2: ku, ten = parts; plane = 1
                            elif len(parts) == 3: plane, ku, ten = parts
                            else: continue
                            b1 = ku + 0x20 + 0x80
                            b2 = ten + 0x20 + 0x80
                            if vt == 'jis208':
                                decoded_char = bytes([b1, b2]).decode('euc_jp', errors='ignore')
                            elif vt == 'jis212':
                                decoded_char = bytes([0x8F, b1, b2]).decode('euc_jp', errors='ignore')
                            elif vt == 'jis213':
                                decoded_char = bytes([b1, b2]).decode('euc_jis_2004', errors='ignore') if plane == 1 \
                                          else bytes([0x8F, b1, b2]).decode('euc_jis_2004', errors='ignore')
                        except Exception:
                            pass
                        if decoded_char and decoded_char.strip() and decoded_char != lit:
                            kyujitai_variant = decoded_char
                            break

            rm_meaning_node = char_node.find('reading_meaning')
            if rm_meaning_node is not None:
                rmgroup_node = rm_meaning_node.find('rmgroup')
                if rmgroup_node is not None:
                    pinyin_nodes = [r for r in rmgroup_node if r.tag == 'reading' and r.get('r_type') == 'pinyin']
                    if not pinyin_nodes:
                        is_kokuji = True
                    for r_node in rmgroup_node.findall('reading'):
                        rt = r_node.get('r_type')
                        if rt == 'ja_on' and r_node.text:
                            ja_on_readings.append(r_node.text)
                        elif rt == 'ja_kun' and r_node.text:
                            ja_kun_readings.append(r_node.text)
                    for meaning_node in rmgroup_node:
                        if meaning_node.tag == 'meaning' and 'm_lang' not in meaning_node.attrib:
                            if meaning_node.text:
                                meanings.append(meaning_node.text)

            rad_num = None
            radical_node = char_node.find('radical')
            if radical_node is not None:
                for rad_value in radical_node:
                    if rad_value.tag == 'rad_value' and rad_value.get('rad_type') == 'classical':
                        if rad_value.text:
                            try: rad_num = int(rad_value.text)
                            except ValueError: pass
                        break

            if meanings:
                component_meanings[lit] = ", ".join(meanings[:3])

            kanjidic_meta[lit] = {
                "grade": grade, "jlpt": jlpt, "stroke_count": stroke_count,
                "radical_num": rad_num, "kyujitai": kyujitai_variant,
                "is_kokuji": is_kokuji, "ja_on": ja_on_readings, "ja_kun": ja_kun_readings
            }
    except Exception as e:
        print(f"[!] Error parsing Kanjidic2: {e}")

    return kanjidic_meta


def load_kanjivg_components(path="kanjivg.xml"):
    """Parses kanjivg.xml component maps."""
    kanjivg_map = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return kanjivg_map

    print(" -> Parsing kanjivg.xml hierarchical component maps...")
    try:
        tree = ET.parse(path)
        root = tree.getroot()
        kvg_ns = "{http://kanjivg.tagaini.net}"

        def extract_top_components(node, is_root=False):
            comps = []
            element  = node.get(f'{kvg_ns}element') or node.get('element')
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
                char_code  = int(kanji_id.split('_')[1], 16)
                kanji_char = chr(char_code)
            except ValueError:
                continue

            root_g = kanji_node.find('g')
            if root_g is None:
                continue
            root_element  = root_g.get(f'{kvg_ns}element') or root_g.get('element')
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


def load_jmdict(path="JMdict_e.xml"):
    """
    Parses JMdict (English subset, sanitized by download_assets.py) to build a
    verified compound vocabulary index.

    Returns:
        jmdict_map:     { cjk_char: [ {word, reading, meaning, high_priority}, ... ] }
        compound_index: { compound_word: {reading, meaning, high_priority} }
    """
    jmdict_map    = {}
    compound_index = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return jmdict_map, compound_index

    cjk_range            = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]')
    HIGH_PRIORITY_MARKERS = {"ichi1", "news1", "spec1", "gai1", "ichi2", "news2"}

    print(" -> Parsing JMdict_e.xml compound vocabulary index (iterparse)...")

    try:
        count = 0
        for event, elem in ET.iterparse(path, events=("end",)):
            if elem.tag != "entry":
                elem.clear()
                continue

            k_eles = elem.findall("k_ele")
            if not k_eles:
                elem.clear()
                continue

            kanji_forms    = []
            form_priorities = {}
            for k_ele in k_eles:
                keb = k_ele.find("keb")
                if keb is None or not keb.text:
                    continue
                word = keb.text.strip()
                kanji_forms.append(word)
                priorities = {pri.text for pri in k_ele.findall("ke_pri") if pri.text}
                form_priorities[word] = bool(priorities & HIGH_PRIORITY_MARKERS)

            if not kanji_forms:
                elem.clear()
                continue

            reading = None
            for r_ele in elem.findall("r_ele"):
                if r_ele.find("re_nokanji") is not None:
                    continue
                reb = r_ele.find("reb")
                if reb is not None and reb.text:
                    reading = reb.text.strip()
                    break

            if not reading:
                elem.clear()
                continue

            meaning_parts = []
            first_sense   = elem.find("sense")
            if first_sense is not None:
                for gloss in first_sense.findall("gloss"):
                    if gloss.text and gloss.text.strip():
                        meaning_parts.append(gloss.text.strip())
                        if len(meaning_parts) >= 3:
                            break

            if not meaning_parts:
                elem.clear()
                continue

            meaning = "; ".join(meaning_parts)

            for word in kanji_forms:
                is_high_priority = form_priorities.get(word, False)
                if word not in compound_index:
                    compound_index[word] = {
                        "reading": reading, "meaning": meaning,
                        "high_priority": is_high_priority
                    }
                for char in set(cjk_range.findall(word)):
                    if char not in jmdict_map:
                        jmdict_map[char] = []
                    if not any(c["word"] == word for c in jmdict_map[char]):
                        jmdict_map[char].append({
                            "word": word, "reading": reading,
                            "meaning": meaning, "high_priority": is_high_priority
                        })

            count += 1
            if count % 10000 == 0:
                print(f"    -> {count} entries processed...")
            elem.clear()

    except ET.ParseError as e:
        print(f"[!] JMdict parse error: {e}")
    except Exception as e:
        print(f"[!] Error parsing JMdict: {e}")

    print(
        f" -> JMdict complete: {count} entries | "
        f"{len(jmdict_map)} constituent chars | "
        f"{len(compound_index)} compound forms."
    )
    return jmdict_map, compound_index

