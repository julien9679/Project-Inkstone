# context_builder.py

# ---------------------------------------------------------------------------
# Pinyin tone conversion (numbered -> diacritic)
# ---------------------------------------------------------------------------

_TONE_MAP = {
    'a': ('a\u0304','a\u0301','a\u030c','a\u0300','a'),
    'e': ('e\u0304','e\u0301','e\u030c','e\u0300','e'),
    'i': ('i\u0304','i\u0301','i\u030c','i\u0300','i'),
    'o': ('o\u0304','o\u0301','o\u030c','o\u0300','o'),
    'u': ('u\u0304','u\u0301','u\u030c','u\u0300','u'),
    '\u00fc': ('\u01d6','\u01d8','\u01da','\u01dc','\u00fc'),
    'v': ('\u01d6','\u01d8','\u01da','\u01dc','\u00fc'),
}

def _tone_syllable(syllable: str) -> str:
    if not syllable or not syllable[-1].isdigit():
        return syllable.lower()
    tone = int(syllable[-1])
    base = syllable[:-1].lower()
    if tone in (0, 5):
        return base
    if not 1 <= tone <= 4:
        return base
    for primary in ('a', 'e'):
        if primary in base:
            idx = base.index(primary)
            return base[:idx] + _TONE_MAP[primary][tone-1] + base[idx+1:]
    if 'ou' in base:
        idx = base.index('o')
        return base[:idx] + _TONE_MAP['o'][tone-1] + base[idx+1:]
    for i in range(len(base)-1, -1, -1):
        v = base[i]
        if v in _TONE_MAP:
            return base[:i] + _TONE_MAP[v][tone-1] + base[i+1:]
    return base


def _format_mandarin(readings: list) -> str:
    if not readings:
        return "None"
    return ", ".join(_tone_syllable(r) for r in readings if r)


def _format_compound_pinyin(pinyin_str: str) -> str:
    """Converts space-separated numbered-tone pinyin for a compound word.
    'dian4 hua4' -> 'dianhua' (syllables joined, each converted to diacritic)
    """
    return "".join(_tone_syllable(s) for s in pinyin_str.split() if s)


# ---------------------------------------------------------------------------
# Shared compound section builder (Japanese only -- CC-CEDICT handled separately)
# ---------------------------------------------------------------------------

def _compound_section(payload: dict) -> list:
    compounds = payload.get("verified_compounds", [])
    if not compounds:
        return []
    high  = [c for c in compounds if c.get("high_priority")]
    low   = [c for c in compounds if not c.get("high_priority")]
    lines = ["\n=== VERIFIED COMPOUND VOCABULARY ==="]
    for c in (high + low)[:10]:
        tag = " [high-frequency]" if c.get("high_priority") else ""
        lines.append(f"  * {c['word']} ({c['reading']}): {c['meaning']}{tag}")
    return lines


# ---------------------------------------------------------------------------
# Japanese context matrix
# ---------------------------------------------------------------------------

def _compile_japanese_context_matrix(payload: dict) -> str:
    meta     = payload.get("metadata", {}) or {}
    jlpt_map = {1:"JLPT N1", 2:"JLPT N2", 3:"JLPT N3", 4:"JLPT N4/N5"}
    jlpt_str = jlpt_map.get(meta.get("jlpt_level"), "Outside Standard Range")
    grade    = meta.get("grade")
    grade_str = f"Elementary School Grade {grade}" if grade in range(1,7) else "Advanced/Secondary Literacy"

    readings = payload.get("readings", {}) or {}
    kun      = readings.get("kun_yomi", [])
    kun_str  = ", ".join(kun) if isinstance(kun, list) else str(kun)

    char      = payload.get("target_character", "?")
    hist      = payload.get("historical_glyph", char)
    is_shin   = payload.get("is_shinjitai", False)

    mv   = payload.get("modern_visuals", {}) or {}
    mc   = mv.get("components", [])
    md   = mv.get("definitions", {}) or {}

    anc  = payload.get("ancestral_lineage", {}) or {}
    ac   = anc.get("components", [])
    ad   = anc.get("definitions", {}) or {}
    cls  = anc.get("classification","Unknown").replace("(\u5f62\u58f0)","").replace("\uff08\u5f62\u58f0\uff09","").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA ===",
        f"- Target Character: {char}",
        f"- Ancestral Glyph Root: {hist}",
        f"- Structural State: {'Japanese Shinjitai (Simplified Shorthand)' if is_shin else 'Traditional Baseline Form'}",
        f"- Insert Target JLPT Level: {jlpt_str}",
        f"- Insert Official Academic Grade: {grade_str}",
        f"- Total Stroke Count: {meta.get('stroke_count','N/A')}",
        f"- Documented On'yomi (Go-on):    {readings.get('go_on','None')}",
        f"- Documented On'yomi (Kan-on):   {readings.get('kan_on','None')}",
        f"- Documented On'yomi (To-on):    {readings.get('to_on','None')}",
        f"- Documented On'yomi (Kan'yo-on):{readings.get('kanyo_on','None')}",
        f"- Native Kun'yomi Readings: {kun_str}\n",
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(mc)}\n",
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]

    for comp in mc:
        if is_shin and comp not in ac:
            defn = ("Modern Shinjitai shorthand placeholder; structural reduction with no "
                    "independent semantic meaning or logical historical lineage.")
        else:
            defn = md.get(comp, "Structural component layout frame.")
        matrix.append(f"  * Element '{comp}': {defn}")

    matrix += [
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {cls}",
        f"- is_bridge_resolved = {payload.get('is_bridge_resolved', False)}",
        f"- Official Traditional Radical Group: {anc.get('traditional_radical','Unknown')}",
        f"- Radical Etymology: {anc.get('radical_etymology','Unknown')}",
        f"- Ancestral Structural Components: {', '.join(ac)}\n",
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:"
    ]
    if is_shin:
        matrix += [
            f"  * STRUCTURAL EVOLUTION NOTE: {anc.get('structural_evolution_note','')}",
            f"  * COMPONENT DISCREPANCY WARNING: {anc.get('component_discrepancy_warning','')}"
        ]
    else:
        matrix.append("  * Note: Modern structural distribution directly maps to ancestral etymological roots.")

    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp in ac:
        matrix.append(f"  * Element '{comp}': {ad.get(comp,'Ancestral structural foundation component.')}")

    matrix += _compound_section(payload)
    return "\n".join(matrix)


# ---------------------------------------------------------------------------
# Chinese context matrix
# ---------------------------------------------------------------------------

def _compile_chinese_context_matrix(payload: dict) -> str:
    meta        = payload.get("metadata", {}) or {}
    stroke      = meta.get("stroke_count", "N/A")
    hsk         = meta.get("hsk_level")
    hsk_str     = f"HSK Level {hsk}" if isinstance(hsk, int) else "Outside Standard HSK Range"

    char        = payload.get("target_character", "?")
    zh          = payload.get("simplified_chinese", {}) or {}
    simp        = zh.get("glyph")
    simp_str    = (simp if (simp and simp != char) else "Identical to traditional form")
    mandarin    = zh.get("pinyin", [])

    mv   = payload.get("modern_visuals", {}) or {}
    mc   = mv.get("components", [])
    md   = mv.get("definitions", {}) or {}

    anc  = payload.get("ancestral_lineage", {}) or {}
    ac   = anc.get("components", [])
    ad   = anc.get("definitions", {}) or {}
    cls  = anc.get("classification","Unknown").replace("(\u5f62\u58f0)","").replace("\uff08\u5f62\u58f0\uff09","").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA (CHINESE CONTEXT) ===",
        f"- Target Character (Traditional \u6b63\u9ad4\u5b57): {char}",
        f"- Simplified Form (\u7c21\u9ad4\u5b57): {simp_str}",
        f"- HSK Level: {hsk_str}",
        f"- Total Stroke Count: {stroke}",
        f"- Mandarin (\u666e\u901a\u8a71) Pinyin: {_format_mandarin(mandarin)}\n",
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(mc)}\n",
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]
    for comp in mc:
        matrix.append(f"  * Element '{comp}': {md.get(comp,'Structural component layout frame.')}")

    matrix += [
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {cls}",
        f"- Official Kangxi Radical: {anc.get('traditional_radical','Unknown')}",
        f"- Radical Etymology: {anc.get('radical_etymology','Unknown')}",
        f"- Ancestral Structural Components: {', '.join(ac)}\n",
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:",
        "  * Note: Traditional form analyzed in full ancestral lineage."
    ]
    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp in ac:
        matrix.append(f"  * Element '{comp}': {ad.get(comp,'Ancestral structural foundation component.')}")

    # Chinese compound vocabulary from CC-CEDICT
    zh_compounds = payload.get("verified_compounds_zh", [])
    if zh_compounds:
        matrix.append("\n=== VERIFIED COMPOUND VOCABULARY ===")
        for c in zh_compounds[:10]:
            trad_w  = c.get("trad", "")
            simp_w  = c.get("simp", "")
            pinyin  = _format_compound_pinyin(c.get("pinyin", ""))
            meaning = c.get("meaning", "")
            if simp_w and simp_w != trad_w:
                matrix.append(f"  * {trad_w} ({simp_w}, {pinyin}): {meaning}")
            else:
                matrix.append(f"  * {trad_w} ({pinyin}): {meaning}")

    return "\n".join(matrix)


# ---------------------------------------------------------------------------
# Korean Hanja context matrix
# Hangul reading is PRIMARY. RR is presented as a separate phonetic aid field.
# No Chinese data -- the Korean profile stands independently.
# ---------------------------------------------------------------------------

def _compile_korean_context_matrix(payload: dict) -> str:
    meta        = payload.get("metadata", {}) or {}
    stroke      = meta.get("stroke_count", "N/A")
    char        = payload.get("target_character", "?")

    ko          = payload.get("korean_hanja", {}) or {}
    hangul      = ko.get("hangul", "")
    rr          = ko.get("rr", "")
    gyoyuk      = ko.get("gyoyuk_grade")
    if gyoyuk == 'middle':
        gyoyuk_str = "Middle School Gyoyuk (중학교용)"
    elif gyoyuk == 'high':
        gyoyuk_str = "High School Gyoyuk (고등학교용)"
    elif gyoyuk and ('급' in str(gyoyuk) or '특' in str(gyoyuk)):
        gyoyuk_str = f"KLH Grade {gyoyuk} (한국어문회 {gyoyuk})"
    else:
        gyoyuk_str = "Non-Gyoyuk"

    mv   = payload.get("modern_visuals", {}) or {}
    mc   = mv.get("components", [])
    md   = mv.get("definitions", {}) or {}

    anc  = payload.get("ancestral_lineage", {}) or {}
    ac   = anc.get("components", [])
    ad   = anc.get("definitions", {}) or {}
    cls  = anc.get("classification","Unknown").replace("(\u5f62\u58f0)","").replace("\uff08\u5f62\u58f0\uff09","").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA (KOREAN HANJA CONTEXT) ===",
        f"- Target Character (\u6f22\u5b57 / \ud55c\uc790): {char}",
        f"- Sino-Korean Reading, Hangul (\ud55c\uc790\uc74c): {hangul if hangul else 'Not available in Unihan'}",
        f"- Sino-Korean Reading, Revised Romanization (RR): {rr if rr else 'N/A'}",
        f"- Gyoyuk Hanja: {gyoyuk_str}",
        f"- Total Stroke Count: {stroke}\n",
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(mc)}\n",
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]
    for comp in mc:
        matrix.append(f"  * Element '{comp}': {md.get(comp,'Structural component layout frame.')}")

    matrix += [
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {cls}",
        f"- Official Kangxi Radical: {anc.get('traditional_radical','Unknown')}",
        f"- Radical Etymology: {anc.get('radical_etymology','Unknown')}",
        f"- Ancestral Structural Components: {', '.join(ac)}\n",
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:",
        "  * Note: Traditional form analyzed in its full ancestral Kangxi lineage."
    ]
    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp in ac:
        matrix.append(f"  * Element '{comp}': {ad.get(comp,'Ancestral structural foundation component.')}")

    ko_compounds = payload.get("verified_compounds_ko", [])
    if ko_compounds:
        matrix.append("\n=== VERIFIED COMPOUND VOCABULARY (한자어) ===")
        for c in ko_compounds[:10]:
            trad_w   = c.get("trad", "")
            hangul_w = c.get("hangul", "")
            rr_w     = c.get("rr", "")
            meaning  = c.get("gloss") or c.get("meaning", "")
            matrix.append(f"  * {trad_w} ({hangul_w}, {rr_w}): {meaning}")

    return "\n".join(matrix)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def compile_llm_context_matrix(payload, lang: str = 'ja') -> str:
    """
    lang='zh' -> Chinese profile  (HSK, Mandarin pinyin, trad/simp)
    lang='ja' -> Japanese profile (JLPT, grade, on/kun'yomi, shinjitai logic)
    lang='ko' -> Korean Hanja profile (Hangul reading, RR, Gyoyuk)
    """
    if not payload:
        return "RETRIEVED DICTIONARY DATA: No verified factual record found in current lexicon."
    if lang == 'zh':
        return _compile_chinese_context_matrix(payload)
    if lang == 'ko':
        return _compile_korean_context_matrix(payload)
    return _compile_japanese_context_matrix(payload)

