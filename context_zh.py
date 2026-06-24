# context_zh.py
from pinyin_utils import format_mandarin, format_compound_pinyin


def _compile_chinese_context_matrix(payload: dict) -> str:
    meta     = payload.get("metadata", {}) or {}
    stroke   = meta.get("stroke_count", "N/A")
    hsk      = meta.get("hsk_level")
    hsk_str  = f"HSK Level {hsk}" if isinstance(hsk, int) else "Outside Standard HSK Range"

    char     = payload.get("target_character", "?")
    zh       = payload.get("simplified_chinese", {}) or {}
    simp     = zh.get("glyph")
    simp_str = (simp if (simp and simp != char) else "Identical to traditional form")
    mandarin = zh.get("pinyin", [])

    mv  = payload.get("modern_visuals", {}) or {}
    mc  = mv.get("components", [])
    md  = mv.get("definitions", {}) or {}

    anc = payload.get("ancestral_lineage", {}) or {}
    ac  = anc.get("components", [])
    ad  = anc.get("definitions", {}) or {}
    cls = anc.get("classification","Unknown").replace("(形声)","").replace("（形声）","").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA (CHINESE CONTEXT) ===",
        f"- Target Character (Traditional 正體字): {char}",
        f"- Simplified Form (簡體字): {simp_str}",
        f"- HSK Level: {hsk_str}",
        f"- Total Stroke Count: {stroke}",
        f"- Mandarin (普通話) Pinyin: {format_mandarin(mandarin)}\n",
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

    zh_compounds = payload.get("verified_compounds_zh", [])
    if zh_compounds:
        matrix.append("\n=== VERIFIED COMPOUND VOCABULARY ===")
        for c in zh_compounds[:10]:
            trad_w  = c.get("trad", "")
            simp_w  = c.get("simp", "")
            pinyin  = format_compound_pinyin(c.get("pinyin", ""))
            meaning = c.get("meaning", "")
            if simp_w and simp_w != trad_w:
                matrix.append(f"  * {trad_w} ({simp_w}, {pinyin}): {meaning}")
            else:
                matrix.append(f"  * {trad_w} ({pinyin}): {meaning}")

    return "\n".join(matrix)

