# overrides.py
"""
Static shinjitai override mappings for cases where Unihan kTraditionalVariant
is absent or incomplete, but a verified simplified→traditional pair is known.

Scope: Japan-specific Tōyō/Shinjitai rationalizations not fully captured by
the standard Unihan kTraditionalVariant property. Populated incrementally as
pipeline evaluation reveals false negatives (i.e. is_bridge_resolved incorrectly
remains False for a pair that is a real simplification).

Format: { shinjitai_glyph: traditional_root_glyph }

To verify whether a pair is missing from Unihan: check that running the topology
inversion in init_master.py does NOT produce trad_root != shinjitai_glyph for
the expected pair. If the pair collapses to the same node, add it here.
"""

SHINJITAI_OVERRIDES = {
    # Tōyō kanji simplifications confirmed missing or unreliable in Unihan kTraditionalVariant
    "涙": "淚",   # tears
    "頬": "頰",   # cheek
    "繋": "繫",   # to tie, connect
    "麺": "麵",   # noodles
    "噛": "嚙",   # to bite
    "掴": "摑",   # to grasp, seize
    "剥": "剝",   # to peel, strip
    "遡": "溯",   # to go upstream, trace back
    "填": "塡",   # to fill in
    "頚": "頸",   # neck (alternate shinjitai spelling)
    # Extend this table as pipeline evaluation reveals additional false negatives.
    # Each addition should be verified: confirm the traditional root is present in
    # dictionary.txt (Make Me a Hanzi) before adding, otherwise apply_overrides
    # will silently skip it.
}


def apply_overrides(variant_to_root_map: dict, dict_characters: set) -> dict:
    """
    Injects static override pairs into the variant resolution map built by init_master.py.

    Only applies a pair when the traditional root is confirmed present in the
    dictionary boundary set (dict_characters). Overrides take priority over any
    previously Unihan-derived mapping for the same shinjitai glyph.

    Called immediately after Priority Pass 2 in init_master.py, before
    the self-anchoring pass (Priority Pass 3).
    """
    applied = 0
    skipped = 0
    for simplified, traditional in SHINJITAI_OVERRIDES.items():
        if traditional in dict_characters:
            if variant_to_root_map.get(simplified) != traditional:
                variant_to_root_map[simplified] = traditional
                applied += 1
        else:
            skipped += 1

    if applied:
        print(f"[*] Shinjitai overrides applied: {applied} pair(s).")
    if skipped:
        print(f"[!] Shinjitai overrides skipped: {skipped} traditional root(s) absent from dictionary.txt boundary.")
    return variant_to_root_map

