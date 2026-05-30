import csv
import json
import os

def load_kunyomi_map(kun_csv_path: str) -> dict:
    """
    Reads the Kun-yomi CSV file and returns a dictionary mapping
    each Kanji character to a list of its parsed Kun readings.
    """
    kun_map = {}
    if not os.path.exists(kun_csv_path):
        print(f"Warning: Kun-yomi file '{kun_csv_path}' not found. Proceeding with empty Kun readings.")
        return kun_map

    with open(kun_csv_path, mode='r', encoding='utf-8') as f:
        reader = csv.reader(f)
        
        # Skip header line if present
        try:
            next(reader)
        except StopIteration:
            return kun_map

        for row in reader:
            if not row or not row[0].strip():
                continue
            
            kanji = row[0].strip()
            readings = [col.strip() for col in row[1:] if col.strip()]
            
            kun_map[kanji] = readings
            
    return kun_map

def convert_csv_to_normalized_json(onyomi_path: str, kunyomi_path: str, json_path: str):
    """
    Ingests both On-yomi and Kun-yomi CSV data sources, isolates them structurally,
    and compiles a unified JSON dictionary optimized for RAG.
    """
    if not os.path.exists(onyomi_path):
        print(f"Error: Could not find the On-yomi file '{onyomi_path}'.")
        return

    print("Parsing Kun-yomi data mapping...")
    kun_lookup = load_kunyomi_map(kunyomi_path)

    kanji_entries = []

    print("Processing primary On-yomi dataset and merging structures...")
    with open(onyomi_path, mode='r', encoding='utf-8') as f:
        reader = csv.reader(f)
        next(reader) # Skip the header line
        
        for idx, row in enumerate(reader):
            if not row or not row[0].strip():
                continue
            
            kanji = row[0].strip()
            go_on = row[1].strip() if len(row) > 1 and row[1].strip() else None
            kan_on = row[2].strip() if len(row) > 2 and row[2].strip() else None
            to_on = row[3].strip() if len(row) > 3 and row[3].strip() else None
            
            kun_readings = kun_lookup.get(kanji, [])
            
            # Dynamic ID allocation with project-specific namespace
            profile_id = f"inkstone_{idx + 1:04d}"
            
            payload_lines = [
                f"Kanji character: {kanji}",
                "Sino-Japanese Phonology (On'yomi):",
                f"- Go-on (Wu reading): {go_on if go_on else 'None documented'}",
                f"- Kan-on (Han reading): {kan_on if kan_on else 'None documented'}",
                f"- Tō-on (Tang reading): {to_on if to_on else 'None documented'}",
                "Native Japanese Vocabulary (Kun'yomi):"
            ]
            
            if kun_readings:
                payload_lines.append(f"- Readings: {', '.join(kun_readings)}")
            else:
                payload_lines.append("- Readings: None documented")
                
            rag_payload = "\n".join(payload_lines)
            
            # Integrated foundational schema placeholders for complete structural convergence
            entry = {
                "id": profile_id,
                "kanji": kanji,
                "metadata": {
                    "grade": None,
                    "stroke_count": None,
                    "jlpt_level": None
                },
                "pan_cjk_readings": {
                    "mandarin": None,
                    "hangul": None
                },
                "readings": {
                    "on_yomi_classified": {
                        "go_on": go_on,
                        "kan_on": kan_on,
                        "to_on": to_on,
                        "kanyo_on": None  
                    },
                    "kun_yomi": kun_readings  
                },
                "components": [],
                "component_definitions": {},
                "historical_etymology": {
                    "historical_glyph": kanji,
                    "is_bridge_resolved": False,
                    "classification": "Unknown",
                    "traditional_readings": {
                        "mandarin": None,
                        "hangul": None
                    }
                },
                "exemplars": {
                    "general": [],
                    "go_on": [],              
                    "kan_on": [],
                    "to_on": [],
                    "kanyo_on": []
                },
                "rag_payload": rag_payload
            }
            
            kanji_entries.append(entry)

    with open(json_path, mode='w', encoding='utf-8') as f:
        json.dump(kanji_entries, f, ensure_ascii=False, indent=2)

    # Completely agnostic print statement relying on truth from len()
    print(f"\nSuccess! Unified {len(kanji_entries)} complete Kanji profiles.")
    print(f"Output saved to: {os.path.abspath(json_path)}")

if __name__ == "__main__":
    convert_csv_to_normalized_json(
        onyomi_path='joyokanji-onyomi.csv', 
        kunyomi_path='joyokanji-kunyomi.csv', 
        json_path='kanji_dictionary.json'
    )

