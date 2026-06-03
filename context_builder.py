# context_builder.py

# ---------------------------------------------------------------------------
# Pinyin tone conversion (numbered → diacritic)
# Used exclusively by _compile_chinese_context_matrix().
# ---------------------------------------------------------------------------

_TONE_MAP = {
    'a': ('ā', 'á', 'ǎ', 'à', 'a'),
    'e': ('ē', 'é', 'ě', 'è', 'e'),
    'i': ('ī', 'í', 'ǐ', 'ì', 'i'),
    'o': ('ō', 'ó', 'ǒ', 'ò', 'o'),
    'u': ('ū', 'ú', 'ǔ', 'ù', 'u'),
    'ü': ('ǖ', 'ǘ', 'ǚ', 'ǜ', 'ü'),
    'v': ('ǖ', 'ǘ', 'ǚ', 'ǜ', 'ü'),   # 'v' used as ü in some Unihan encodings
}

def _tone_syllable(syllable: str) -> str:
    """
    Converts a single numbered-tone pinyin syllable to diacritic form.
    Examples: 'hua4' → 'huà', 'bei3' → 'běi', 'zhong1' → 'zhōng'
    Tone 5 / 0 (neutral): no diacritic, base form returned.

    Placement rules (standard):
      1. a or e always takes the mark.
      2. 'ou' → mark on o.
      3. Otherwise: mark on the last vowel in the syllable.
    """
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
            return base[:idx] + _TONE_MAP[primary][tone - 1] + base[idx + 1:]

    if 'ou' in base:
        idx = base.index('o')
        return base[:idx] + _TONE_MAP['o'][tone - 1] + base[idx + 1:]

    for i in range(len(base) - 1, -1, -1):
        v = base[i]
        if v in _TONE_MAP:
            return base[:i] + _TONE_MAP[v][tone - 1] + base[i + 1:]

    return base  # No vowel found — shouldn't occur in valid pinyin


def _format_mandarin(readings: list) -> str:
    """Converts a list of numbered-tone pinyin strings to a diacritic display string."""
    if not readings:
        return "None"
    return ", ".join(_tone_syllable(r) for r in readings if r)


# ---------------------------------------------------------------------------
# Japanese context matrix (original pipeline)
# ---------------------------------------------------------------------------

def _compile_japanese_context_matrix(payload):
    meta_block = payload.get("metadata", {}) or {}
    jlpt_map   = {1: "JLPT N1", 2: "JLPT N2", 3: "JLPT N3", 4: "JLPT N4/N5"}
    jlpt_str   = jlpt_map.get(meta_block.get("jlpt_level"), "Outside Standard Range")
    grade_val  = meta_block.get("grade")
    grade_str  = f"Elementary School Grade {grade_val}" if grade_val in range(1, 7) else "Advanced/Secondary Literacy"

    readings_block = payload.get("readings", {}) or {}
    kun_readings   = readings_block.get("kun_yomi", [])
    kun_str        = ", ".join(kun_readings) if isinstance(kun_readings, list) else str(kun_readings)

    target_char = payload.get("target_character", "?")
    hist_glyph  = payload.get("historical_glyph", target_char)
    is_shinjitai = payload.get("is_shinjitai", False)

    modern_visuals    = payload.get("modern_visuals", {}) or {}
    modern_components = modern_visuals.get("components", [])
    modern_defs       = modern_visuals.get("definitions", {}) or {}

    ancestral           = payload.get("ancestral_lineage", {}) or {}
    ancestral_components = ancestral.get("components", [])
    ancestral_defs      = ancestral.get("definitions", {}) or {}
    raw_classification  = ancestral.get("classification", "Unknown")
    clean_classification = raw_classification.replace("(形声)", "").replace("（形声）", "").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA ===",
        f"- Target Character: {target_char}",
        f"- Ancestral Glyph Root: {hist_glyph}",
        f"- Structural State: {'Japanese Shinjitai (Simplified Shorthand)' if is_shinjitai else 'Traditional Baseline Form'}",
        f"- Insert Target JLPT Level: {jlpt_str}",
        f"- Insert Official Academic Grade: {grade_str}",
        f"- Total Stroke Count: {meta_block.get('stroke_count', 'N/A')}",
        f"- Documented On'yomi (Go-on):    {readings_block.get('go_on',    'None')}",
        f"- Documented On'yomi (Kan-on):   {readings_block.get('kan_on',   'None')}",
        f"- Documented On'yomi (Tō-on):    {readings_block.get('to_on',    'None')}",
        f"- Documented On'yomi (Kan'yō-on):{readings_block.get('kanyo_on', 'None')}",
        f"- Native Kun'yomi Readings: {kun_str}\n",
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(modern_components)}\n",
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]

    for comp in modern_components:
        if is_shinjitai and comp not in ancestral_components:
            definition = (
                "Modern Shinjitai shorthand placeholder; a structural reduction and graphic "
                "abbreviation serving purely as a visual replacement with absolutely no independent "
                "semantic meaning or logical historical lineage."
            )
        else:
            definition = modern_defs.get(comp, "Structural component layout frame.")
        matrix.append(f"  * Element '{comp}': {definition}")

    matrix.extend([
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {clean_classification}",
        f"- is_bridge_resolved = {payload.get('is_bridge_resolved', False)}",
        f"- Official Traditional Radical Group: {ancestral.get('traditional_radical', 'Unknown')}",
        f"- Radical Etymology: {ancestral.get('radical_etymology', 'Unknown')}",
        f"- Ancestral Structural Components: {', '.join(ancestral_components)}\n",
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:"
    ])

    if is_shinjitai:
        matrix.extend([
            f"  * STRUCTURAL EVOLUTION NOTE: {ancestral.get('structural_evolution_note', '')}",
            f"  * COMPONENT DISCREPANCY WARNING: {ancestral.get('component_discrepancy_warning', '')}"
        ])
    else:
        matrix.append("  * Note: Modern structural distribution directly maps to ancestral etymological roots.")

    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp in ancestral_components:
        definition = ancestral_defs.get(comp, "Ancestral structural foundation component.")
        matrix.append(f"  * Element '{comp}': {definition}")

    compounds = payload.get("verified_compounds", [])
    if compounds:
        high_prio = [c for c in compounds if c.get("high_priority")]
        low_prio  = [c for c in compounds if not c.get("high_priority")]
        display   = (high_prio + low_prio)[:10]
        matrix.append("\n=== VERIFIED COMPOUND VOCABULARY ===")
        for c in display:
            tag = " [high-frequency]" if c.get("high_priority") else ""
            matrix.append(f"  * {c['word']} ({c['reading']}): {c['meaning']}{tag}")

    return "\n".join(matrix)


# ---------------------------------------------------------------------------
# Chinese context matrix (Phase 1)
# ---------------------------------------------------------------------------

def _compile_chinese_context_matrix(payload):
    meta_block   = payload.get("metadata", {}) or {}
    stroke_count = meta_block.get("stroke_count", "N/A")
    hsk_level    = meta_block.get("hsk_level")
    hsk_str      = f"HSK Level {hsk_level}" if isinstance(hsk_level, int) else "Outside Standard HSK Range"

    target_char = payload.get("target_character", "?")

    # simplified_chinese branch: populated by init_master.py (pinyin/glyph)
    # and enrich_dictionary.py (cantonese). kMandarin arrives as 'pinyin'.
    zh_branch         = payload.get("simplified_chinese", {}) or {}
    simplified_glyph  = zh_branch.get("glyph")
    simp_str          = (
        simplified_glyph
        if (simplified_glyph and simplified_glyph != target_char)
        else "Identical to traditional form"
    )
    mandarin_readings  = zh_branch.get("pinyin", [])
    cantonese_readings = zh_branch.get("cantonese", [])

    modern_visuals    = payload.get("modern_visuals", {}) or {}
    modern_components = modern_visuals.get("components", [])
    modern_defs       = modern_visuals.get("definitions", {}) or {}

    ancestral            = payload.get("ancestral_lineage", {}) or {}
    ancestral_components = ancestral.get("components", [])
    ancestral_defs       = ancestral.get("definitions", {}) or {}
    raw_classification   = ancestral.get("classification", "Unknown")
    clean_classification = raw_classification.replace("(形声)", "").replace("（形声）", "").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA (CHINESE CONTEXT) ===",
        f"- Target Character (Traditional 正體字): {target_char}",
        f"- Simplified Form (簡體字): {simp_str}",
        f"- HSK Level: {hsk_str}",
        f"- Total Stroke Count: {stroke_count}",
        f"- Mandarin (普通話) Pinyin: {_format_mandarin(mandarin_readings)}",
        f"- Cantonese (廣東話) Jyutping: {', '.join(cantonese_readings) if cantonese_readings else 'None'}\n",
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(modern_components)}\n",
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]

    for comp in modern_components:
        definition = modern_defs.get(comp, "Structural component layout frame.")
        matrix.append(f"  * Element '{comp}': {definition}")

    matrix.extend([
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {clean_classification}",
        f"- Official Kangxi Radical: {ancestral.get('traditional_radical', 'Unknown')}",
        f"- Radical Etymology: {ancestral.get('radical_etymology', 'Unknown')}",
        f"- Ancestral Structural Components: {', '.join(ancestral_components)}\n",
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:",
        "  * Note: Traditional form analyzed in full ancestral lineage. Components reflect Kangxi etymological classification."
    ])

    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp in ancestral_components:
        definition = ancestral_defs.get(comp, "Ancestral structural foundation component.")
        matrix.append(f"  * Element '{comp}': {definition}")

    compounds = payload.get("verified_compounds", [])
    if compounds:
        high_prio = [c for c in compounds if c.get("high_priority")]
        low_prio  = [c for c in compounds if not c.get("high_priority")]
        display   = (high_prio + low_prio)[:10]
        matrix.append("\n=== VERIFIED COMPOUND VOCABULARY ===")
        for c in display:
            tag = " [high-frequency]" if c.get("high_priority") else ""
            matrix.append(f"  * {c['word']} ({c['reading']}): {c['meaning']}{tag}")

    return "\n".join(matrix)


# ---------------------------------------------------------------------------
# Public entry point — language-dispatched
# ---------------------------------------------------------------------------

def compile_llm_context_matrix(payload, lang: str = 'ja') -> str:
    """
    Builds the context matrix injected into the LLM prompt.

    lang='ja'  → Japanese profile (JLPT, grade, on/kun'yomi, shinjitai logic)
    lang='zh'  → Chinese profile  (HSK, Mandarin pinyin, Cantonese jyutping,
                                   traditional/simplified distinction)

    Both paths share the same component decomposition and etymology data;
    only the phonological and metadata sections differ.
    """
    if not payload:
        return "RETRIEVED DICTIONARY DATA: No verified factual record found in current lexicon."

    if lang == 'zh':
        return _compile_chinese_context_matrix(payload)
    return _compile_japanese_context_matrix(payload)

