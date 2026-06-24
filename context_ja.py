# context_ja.py


def _compound_section(payload: dict) -> list:
    """Shared JMdict compound section builder (Japanese profiles only)."""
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


def _compile_japanese_context_matrix(payload: dict) -> str:
    meta     = payload.get("metadata", {}) or {}
    jlpt_map = {1:"JLPT N1", 2:"JLPT N2", 3:"JLPT N3", 4:"JLPT N4/N5"}
    jlpt_str = jlpt_map.get(meta.get("jlpt_level"), "Outside Standard Range")
    grade    = meta.get("grade")
    grade_str = f"Elementary School Grade {grade}" if grade in range(1,7) else "Advanced/Secondary Literacy"

    readings = payload.get("readings", {}) or {}
    kun      = readings.get("kun_yomi", [])
    kun_str  = ", ".join(kun) if isinstance(kun, list) else str(kun)

    char    = payload.get("target_character", "?")
    hist    = payload.get("historical_glyph", char)
    is_shin = payload.get("is_shinjitai", False)

    mv  = payload.get("modern_visuals", {}) or {}
    mc  = mv.get("components", [])
    md  = mv.get("definitions", {}) or {}

    anc = payload.get("ancestral_lineage", {}) or {}
    ac  = anc.get("components", [])
    ad  = anc.get("definitions", {}) or {}
    cls = anc.get("classification","Unknown").replace("(形声)","").replace("（形声）","").strip()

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

