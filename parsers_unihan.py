# parsers_unihan.py
import os


def load_unihan_data(path="Unihan_Readings.txt"):
    """
    Extracted tags:
      kGoOn, kKanOn, kToOn  — Japanese on'yomi
      kKorean               — Sino-Korean readings (Phase 2 readiness)
    Cantonese removed from pipeline scope.
    Kanjidic2 meanings unconditionally override Unihan kDefinition (in load_kanjidic2).
    """
    unihan_readings    = {}
    component_meanings = {}
    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing.")
        return component_meanings, unihan_readings

    print(" -> Ingesting Unihan kDefinition and historical phonology arrays...")
    TARGET_TAGS = {"kGoOn", "kKanOn", "kToOn", "kKorean"}

    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            codepoint, tag, value = parts[0].strip(), parts[1].strip(), parts[2].strip()
            try:
                char = chr(int(codepoint.replace("U+", ""), 16))
            except ValueError:
                continue
            if tag == "kDefinition":
                component_meanings[char] = value
            elif tag in TARGET_TAGS:
                unihan_readings.setdefault(char, {})[tag] = value

    return component_meanings, unihan_readings

