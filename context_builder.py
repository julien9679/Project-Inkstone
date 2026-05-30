# context_builder.py

def compile_llm_context_matrix(payload):
    """
    Transforms the raw data payload into a high-utility context matrix.
    Exposes both modern visible layout configurations and ancestral properties 
    simultaneously while stripping out cross-lingual data contamination.
    """
    if not payload:
        return "RETRIEVED DICTIONARY DATA: No verified factual record found in current lexicon."

    # Parse academic metadata structures
    jlpt_map = {1: "JLPT N1", 2: "JLPT N2", 3: "JLPT N3", 4: "JLPT N4/N5"}
    jlpt_str = jlpt_map.get(payload["metadata"]["jlpt_level"], "Outside Standard Range")
    
    grade_val = payload["metadata"]["grade"]
    grade_str = f"Elementary School Grade {grade_val}" if grade_val in range(1, 7) else "Advanced/Secondary Literacy"
    
    kun_readings = payload["readings"]["kun_yomi"]
    kun_str = ", ".join(kun_readings) if isinstance(kun_readings, list) else str(kun_readings)

    # Sanitize cross-lingual data contamination from the database classification field
    raw_classification = payload["ancestral_lineage"]["classification"]
    clean_classification = raw_classification.replace("(形声)", "").replace("（形声）", "").strip()

    # 1. Base Core Data Injection
    matrix = [
        "=== RETRIEVED DICTIONARY DATA ===",
        f"- Target Character: {payload['target_character']}",
        f"- Ancestral Glyph Root: {payload['historical_glyph']}",
        f"- Structural State: {'Japanese Shinjitai (Simplified Shorthand)' if payload['is_shinjitai'] else 'Traditional Baseline Form'}",
        f"- Insert Target JLPT Level: {jlpt_str}",
        f"- Insert Official Academic Grade: {grade_str}",
        f"- Total Stroke Count: {payload['metadata']['stroke_count']}",
        f"- Documented On'yomi (Go-on): {payload['readings']['go_on']}",
        f"- Documented On'yomi (Kan-on): {payload['readings']['kan_on']}",
        f"- Documented On'yomi (Tō-on): {payload['readings']['to_on']}",
        f"- Native Kun'yomi Readings: {kun_str}\n",
        
        "=== VISIBLE LAYOUT COMPONENTS ===",
        f"- Visible Layout Components: {', '.join(payload['modern_visuals']['components'])}\n",
        
        "=== RETRIEVED COMPONENT MEANINGS ==="
    ]

    # 2. Surface Anatomy Dictionary Definitions with Automated Shorthand Interception
    for comp in payload["modern_visuals"]["components"]:
        if payload["is_shinjitai"] and comp not in payload["ancestral_lineage"]["components"]:
            definition = "Modern Shinjitai shorthand placeholder; a structural reduction and graphic abbreviation serving purely as a visual replacement with absolutely no independent semantic meaning or logical historical lineage."
        else:
            definition = payload["modern_visuals"]["definitions"].get(comp, "Structural component layout frame.")
        
        matrix.append(f"  * Element '{comp}': {definition}")

    # 3. Ancestral Lineage and Deep Ground Truth Integration
    matrix.extend([
        "\n=== CRITICAL ETYMOLOGICAL GROUND TRUTH ===",
        f"- Classification: {clean_classification}",
        f"- is_bridge_resolved = {payload['is_bridge_resolved']}",
        f"- Official Traditional Radical Group: {payload['ancestral_lineage']['traditional_radical']}",
        f"- Radical Etymology: {payload['ancestral_lineage']['radical_etymology']}",
        f"- Ancestral Structural Components: {', '.join(payload['ancestral_lineage']['components'])}\n",
        
        "HISTORICAL STRUCTURAL INTEGRITY LAYER:"
    ])
    
    if payload["is_shinjitai"]:
        matrix.extend([
            f"  * STRUCTURAL EVOLUTION NOTE: {payload['ancestral_lineage']['structural_evolution_note']}",
            f"  * COMPONENT DISCREPANCY WARNING: {payload['ancestral_lineage']['component_discrepancy_warning']}"
        ])
    else:
        matrix.append("  * Note: Modern structural distribution directly maps to ancestral etymological roots.")

    # 4. Traditional Ancestral Definitions Matrix
    matrix.append("\n=== ANCESTRAL COMPONENT DEFINITIONS ===")
    for comp, definition in payload["ancestral_lineage"]["definitions"].items():
        matrix.append(f"  * Element '{comp}': {definition}")

    return "\n".join(matrix)

