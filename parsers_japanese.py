# parsers_japanese.py
import os
import re
import xml.etree.ElementTree as ET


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


def load_jmdict(path="JMdict_e.xml"):
    """
    Parses sanitized JMdict_e.xml (produced by download_assets.py).
    Returns (jmdict_map, compound_index) — empty on failure.
    """
    jmdict_map     = {}
    compound_index = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return jmdict_map, compound_index

    cjk             = re.compile(r'[\u4e00-\u9fff\u3400-\u4dbf\uf900-\ufaff]')
    HIGH_PRI_MARKERS = {"ichi1","news1","spec1","gai1","ichi2","news2"}

    print(" -> Parsing JMdict_e.xml compound vocabulary index (iterparse)...")
    try:
        count = 0
        for event, elem in ET.iterparse(path, events=("end",)):
            if elem.tag != "entry":
                continue  # Do NOT clear — child elements must remain until </entry>.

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

