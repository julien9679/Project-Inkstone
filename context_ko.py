# context_ko.py


def _compile_korean_context_matrix(payload: dict) -> str:
    meta   = payload.get("metadata", {}) or {}
    stroke = meta.get("stroke_count", "N/A")
    char   = payload.get("target_character", "?")

    ko     = payload.get("korean_hanja", {}) or {}
    hangul = ko.get("hangul", "")
    rr     = ko.get("rr", "")
    gyoyuk = ko.get("gyoyuk_grade")
    if gyoyuk == 'middle':
        gyoyuk_str = "Middle School Gyoyuk (중학교용)"
    elif gyoyuk == 'high':
        gyoyuk_str = "High School Gyoyuk (고등학교용)"
    elif gyoyuk and ('급' in str(gyoyuk) or '특' in str(gyoyuk)):
        gyoyuk_str = f"KLH Grade {gyoyuk} (한국어문회 {gyoyuk})"
    else:
        gyoyuk_str = "Non-Gyoyuk"

    mv  = payload.get("modern_visuals", {}) or {}
    mc  = mv.get("components", [])
    md  = mv.get("definitions", {}) or {}

    anc = payload.get("ancestral_lineage", {}) or {}
    ac  = anc.get("components", [])
    ad  = anc.get("definitions", {}) or {}
    cls = anc.get("classification","Unknown").replace("(形声)","").replace("（形声）","").strip()

    matrix = [
        "=== RETRIEVED DICTIONARY DATA (KOREAN HANJA CONTEXT) ===",
        f"- Target Character (漢字 / 한자): {char}",
        f"- Sino-Korean Reading, Hangul (한자음): {hangul if hangul else 'Not available in Unihan'}",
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

