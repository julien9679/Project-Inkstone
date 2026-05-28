import json
import xml.etree.ElementTree as ET

CLEAN_XML = "JMdict.xml"
KANJI_DICT_PATH = "kanji_dictionary.json"
JUKUGO_OUT_PATH = "jukugo_map.json"

def process_dictionaries():
    # 1. Load your existing 2,136 Kanji list profile
    print(f"[*] Loading {KANJI_DICT_PATH}...")
    with open(KANJI_DICT_PATH, 'r', encoding='utf-8') as f:
        joyo_list = json.load(f)
    
    # Map characters to their list elements for O(1) in-memory lookups and mutations
    joyo_map = {entry["kanji"]: entry for entry in joyo_list}
    joyo_set = set(joyo_map.keys())
    
    jukugo_map = {}
    
    print("[*] Parsing JMdict XML stream (low-memory mode)...")
    context = ET.iterparse(CLEAN_XML, events=('start', 'end'))
    context = iter(context)
    event, root = next(context)
    
    kanji_words = []
    kana_readings = []
    glosses = []
    
    for event, elem in context:
        if event == 'end' and elem.tag == 'entry':
            if kanji_words and kana_readings and glosses:
                primary_word = kanji_words[0]
                primary_reading = kana_readings[0]
                primary_gloss = "; ".join(glosses[:3]) # Limit to top 3 definitions
                
                # Task A: Compile Compound Interceptor Map (if word is 2+ Jōyō characters)
                if len(primary_word) >= 2 and all(char in joyo_set for char in primary_word):
                    if primary_word not in jukugo_map:
                        jukugo_map[primary_word] = {
                            "reading": primary_reading,
                            "definition": primary_gloss
                        }
                
                # Task B: Harvest examples for individual character profiles
                for char in primary_word:
                    if char in joyo_set:
                        entry = joyo_map[char]
                        
                        # Ensure the exemplars block exists
                        if "exemplars" not in entry:
                            entry["exemplars"] = {}
                        
                        # Use a "general" key to collect clean automated samples safely
                        if "general" not in entry["exemplars"]:
                            entry["exemplars"]["general"] = []
                        
                        # Keep profiles clean and tightly bound (max 4 high-quality samples)
                        if len(entry["exemplars"]["general"]) < 4:
                            exemplar_str = f"{primary_word} ({primary_reading}): {primary_gloss}"
                            if exemplar_str not in entry["exemplars"]["general"]:
                                entry["exemplars"]["general"].append(exemplar_str)
            
            # Flush memory references for processed entry nodes
            kanji_words = []
            kana_readings = []
            glosses = []
            root.clear()
            
        elif event == 'end' and elem.tag == 'keb':
            kanji_words.append(elem.text)
        elif event == 'end' and elem.tag == 'reb':
            kana_readings.append(elem.text)
        elif event == 'end' and elem.tag == 'gloss':
            if elem.text:
                glosses.append(elem.text)

    # 2. Synchronize the pre-baked text block inside rag_payload to expose the new exemplars to the vector space
    print("[*] Synchronizing RAG payload blocks with new automated exemplars...")
    for entry in joyo_list:
        general_ex = entry.get("exemplars", {}).get("general", [])
        
        # Append the new exemplars right onto the bottom of the existing string layout
        if general_ex:
            ex_lines = ["\nCommon Compounds:"]
            for ex in general_ex:
                ex_lines.append(f"- {ex}")
            
            # If the string doesn't already contain the words, append them
            if "Common Compounds:" not in entry["rag_payload"]:
                entry["rag_payload"] += "\n".join(ex_lines)

    # Save the newly enriched 2,136 character dictionary list
    print(f"[+] Writing enriched data back to {KANJI_DICT_PATH}...")
    with open(KANJI_DICT_PATH, 'w', encoding='utf-8') as f:
        json.dump(joyo_list, f, ensure_ascii=False, indent=2)
        
    # Save the lightweight runtime interceptor map
    print(f"[+] Writing compiled runtime lookup map to {JUKUGO_OUT_PATH}...")
    with open(JUKUGO_OUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(jukugo_map, f, ensure_ascii=False, indent=2)
        
    print(f"[+] Pipeline complete! Interception database contains {len(jukugo_map)} valid Jōyō compounds.")

if __name__ == "__main__":
    process_dictionaries()

