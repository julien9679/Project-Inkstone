# context_builder.py

def compile_llm_context_matrix(payload):
    """
    Transforms the curated payload from InkstoneDataEngine into a high-utility 
    context matrix, separating modern visual anatomy from deep ancestral lineage.
    """
    if not payload:
        return "RETRIEVED DICTIONARY DATA: No verified factual record found in current lexicon."

    # 1. Parse Academic Metadata Structures Safely
    meta_block = payload.get("metadata", {}) or {}
    jlpt_map = {1: "JLPT N1", 2: "JLPT N2", 3: "JLPT N3", 4: "JLPT N4/N5"}
    jlpt_str = jlpt_map.get(meta_block.get("jlpt_level"), "Outside Standard Range")
    
    grade_val = meta_block.get("grade")
    grade_str = f"Elementary School Grade {grade_val}" if grade_val in range(1, 7) else "Advanced/Secondary Literacy"
    
    # 2. Extract Phonology Structures
    readings_block = payload.get("readings", {}) or {}
    kun_readings = readings_block.get("kun_yomi", [])
    kun_str = ", ".join(kun_readings) if isinstance(kun_readings, list) else str(kun_readings)

    # 3. Target Glyphs and States
    target_char = payload.get("target_character", "?")
    hist_glyph = payload.get("historical_glyph", target_char)
    is_shinjitai = payload.get("is_shinjitai", False)

    # 4. Process Modern Structural Layout
    modern_visuals = payload.get("modern_visuals", {}) or {}
    modern_components = modern_visuals.get("components", [])
    modern_defs = modern_visuals.get("definitions", {}) or {}

    # 5. Process Deep Ancestral Lineage Layout
    ancestral = payload.get("ancestral_lineage", {}) or {}
    ancestral_components = ancestral.get("components", [])
    ancestral_defs = ancestral.get("definitions", {}) or {}
    
    raw_classification = ancestral.get("classification", "Unknown")
    clean_classification = raw_classification.replace("(形声)", "").replace("（形声）", "").strip()

    # Build the matrix presentation
    matrix = [
        "=== RETRIEVED DICTIONARY DATA ===",
        f"- Target Character: {target_char}",
        f"- Ancestral Glyph Root: {hist_glyph}",
        f"- Structural State: {'Japanese Shinjitai (Simplified Shorthand)' if is_shinjitai else 'Traditional Baseline Form'}",
        f"- Insert Target JLPT Level: {jlpt_str}",
        f"- Insert Official Academic Grade: {grade_str}",
        f"- Total Stroke Count: {meta_block.get('stroke_count', 'N/A')}",
        f"- Documented On'yomi (Go-on): {readings_block.get('go_on', 'None')}",
        f"- Documented On'yomi (Kan-on): {readings_block.get('kan_on', 'None')}",
        f"- Documented On'yomi (Tō-on): {readings_block.get('to_on', 'None')}",
        f"- Native Kun'yomi Readings: {kun_str}\n",
        
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(modern_components)}\n",
        
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]

    for comp in modern_components:
        if is_shinjitai and comp not in ancestral_components:
            definition = "Modern Shinjitai shorthand placeholder; a structural reduction and graphic abbreviation serving purely as a visual replacement with absolutely no independent semantic meaning or logical historical lineage."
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

    return "\n".join(matrix)

