import json
import xml.etree.ElementTree as ET

KANJI_DICT_PATH = "kanji_dictionary.json"
JMDICT_XML_PATH = "JMdict.xml"
OUTPUT_DICT_PATH = "kanji_dictionary.json"
JUKUGO_MAP_PATH = "jukugo_map.json"

def load_target_kanji():
    with open(KANJI_DICT_PATH, "r", encoding="utf-8") as f:
        dictionary = json.load(f)
    return dictionary, set(entry["kanji"] for entry in dictionary)

def parse_priority_vocabulary(target_kanji_set):
    print("[*] Parsing JMdict XML stream with strict frequency & length filters...")
    
    # Priority tags used by JMdict to identify high-utility everyday words
    PRIORITY_TAGS = {'ichi1', 'news1', 'spec1', 'spec2', 'gai1'}
    
    # Temporary storage map for each kanji: { '理': [ (word, reading, gloss, rank_score), ... ] }
    kanji_matches = {k: [] for k in target_kanji_set}
    total_compounds_collected = 0

    context = ET.iterparse(JMDICT_XML_PATH, events=('end',))
    
    for event, elem in context:
        if elem.tag == 'entry':
            # 1. Check for frequency/priority markers
            is_common = False
            for pri in elem.findall('.//ke_pri') + elem.findall('.//re_pri'):
                if pri.text in PRIORITY_TAGS or (pri.text and pri.text.startswith('nf')):
                    is_common = True
                    break
            
            if not is_common:
                elem.clear()
                continue

            # 2. Extract written form (Kanji) and reading (Kana)
            keb_node = elem.find('.//keb')
            reb_node = elem.find('.//reb')
            if keb_node is None or reb_node is None:
                elem.clear()
                continue
                
            word = keb_node.text
            reading = reb_node.text
            word_len = len(word)

            # Skip massive phrases or words that are too long to keep exemplars tight
            if word_len > 4:
                elem.clear()
                continue

            # 3. Extract clean English definitions (Glosses)
            glosses = [g.text for g in elem.findall('.//gloss') if g.text]
            if not glosses:
                elem.clear()
                continue
            clean_gloss = "; ".join(glosses[:2]) # Keep top two definitions

            # 4. Map the valid common word to any contained Jōyō Kanji
            for char in word:
                if char in target_kanji_set:
                    # Scoring system: Favor standard 2-character combinations (core binary jukugo)
                    # Length 2 = Rank 1 (best), Length 3 = Rank 2, Length 4 = Rank 3
                    rank_score = word_len
                    
                    kanji_matches[char].append({
                        "word": word,
                        "reading": reading,
                        "gloss": clean_gloss,
                        "rank": rank_score
                    })
                    total_compounds_collected += 1

            elem.clear() # Free memory allocation

    print(f" -> Staged {total_compounds_collected} high-frequency compound vectors.")
    return list(kanji_matches.items())

def compile_assets():
    dictionary, kanji_set = load_target_kanji()
    kanji_vocabulary_list = parse_priority_vocabulary(kanji_set)
    
    print("\n[*] Synchronizing RAG payload blocks with premium high-utility exemplars...")
    runtime_lookup_map = {}

    # Convert the processed list back into a dictionary map
    vocab_map = dict(kanji_vocabulary_list)

    for entry in dictionary:
        kanji = entry["kanji"]
        matches = vocab_map.get(kanji, [])
        
        # Sort matches: Shortest word length first (foundational entries surface naturally)
        matches.sort(key=lambda x: x["rank"])
        
        # Take the top 5 highest-utility everyday words
        premium_selection = matches[:5]
        
        formatted_exemplars = []
        for item in premium_selection:
            display_str = f"{item['word']} ({item['reading']}): {item['gloss']}"
            formatted_exemplars.append(display_str)
            
            # Map for offline fast cross-referencing
            runtime_lookup_map[item['word']] = item['reading']

        # Inject into data schema
        entry["exemplars"]["general"] = formatted_exemplars

    print("[+] Writing high-frequency data back to kanji_dictionary.json...")
    with open(OUTPUT_DICT_PATH, "w", encoding="utf-8") as f:
        json.dump(dictionary, f, ensure_ascii=False, indent=2)

    print("[+] Writing compiled runtime lookup map to jukugo_map.json...")
    with open(JUKUGO_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(runtime_lookup_map, f, ensure_ascii=False, indent=2)

    print("[+] Pipeline asset compilation complete.")

if __name__ == "__main__":
    compile_assets()

