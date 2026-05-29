# tutor_system_hf.py
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextStreamer, BitsAndBytesConfig
from search_engine import hybrid_search
from prompts import SYSTEM_PROMPT

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
KANJI_DICT_PATH = "kanji_dictionary.json"

print(f"[*] Loading Hybrid Enriched Kanji database from '{KANJI_DICT_PATH}'...")
with open(KANJI_DICT_PATH, "r", encoding="utf-8") as f:
    joyo_list = json.load(f)

JOYO_MAP = {entry["kanji"]: entry for entry in joyo_list}
JOYO_SET = set(JOYO_MAP.keys())

print(f"[*] Loading tokenizer and 4-bit quantized model '{MODEL_ID}' onto {DEVICE}...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
    bnb_4bit_use_double_quant=True
)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    quantization_config=bnb_config,
    device_map="auto"
)
model.eval()

streamer = TextStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)


def format_context_block(match: dict, idx: int) -> str:
    r = match['readings']['on_yomi_classified']
    go, kan, to = r.get('go_on'), r.get('kan_on'), r.get('to_on')
    
    comparison_lines = []
    if go and kan:
        status = "IDENTICAL (Phonetic Stability)" if go == kan else "DIFFERENT"
        comparison_lines.append(f"- Go-on ('{go}') vs Kan-on ('{kan}'): {status}")
        
    analysis_payload = "\n".join(comparison_lines) if comparison_lines else "- No comparative historical waves documented."
    
    jlpt_val = match.get("jlpt")
    jlpt_map = {1: "JLPT N1", 2: "JLPT N2", 3: "JLPT N3", 4: "JLPT N4/N5"}
    jlpt_str = jlpt_map.get(jlpt_val, "JLPT Level Outside Standard Range")
    
    grade_val = match.get("grade")
    if grade_val in [1, 2, 3, 4, 5, 6]:
        grade_str = f"Elementary School Grade {grade_val}"
    elif grade_val in [7, 8]:
        grade_str = "Secondary School (Regular Jōyō Education)"
    else:
        grade_str = "General/Advanced Literacy Character"
        
    etym = match.get("historical_etymology", {})
    classification = etym.get("classification", "Phono-Semantic Compound (形声)")
    semantic_anchor = etym.get("semantic_anchor", "Unknown")
    phonetic_anchor = etym.get("phonetic_anchor", "Unknown")
    historical_glyph = etym.get("historical_glyph", match['kanji'])
    is_bridged = etym.get("is_bridge_resolved", False)


# ------------------------------------------------------------------
    # PROGRESSIVE HISTORICAL ORTHOGRAPHY ROUTING & SANITIZATION
    # ------------------------------------------------------------------
    target_char = match['kanji']
    routing_directive = ""
    if is_bridged and historical_glyph != target_char:
        routing_directive = (
            f"HISTORICAL ORTHOGRAPHY ROUTING:\n"
            f"- The target character '{target_char}' is a modern Japanese Shinjitai variant.\n"
            f"- The validated ancestral Kyūjitai baseline is '{historical_glyph}'.\n"
            f"- Instruction: Center your etymological breakdown around the ancestral lineage of the Kyūjitai form '{historical_glyph}'.\n\n"
        )
    # ------------------------------------------------------------------

    trad_radical = match.get("traditional_radical", "Unknown")
    rad_meaning = match.get("radical_etymology", "Unclassified")
    residual_strokes = match.get("residual_strokes", 0)

    components_list = match.get("components", [])
    components_str = ", ".join(components_list) if components_list else "None Documented"
    
    comp_defs = match.get("component_definitions", {})
    component_facts = []
    
    for comp in components_list:
        if semantic_anchor != "Unknown" and comp == semantic_anchor:
            meaning = comp_defs.get(comp, "Semantic core indicator.")
        elif trad_radical != "Unknown" and comp == trad_radical:
            meaning = comp_defs.get(comp, f"Traditional radical root ({rad_meaning}).")
        elif comp in [target_char, "气", "門"]: 
            meaning = comp_defs.get(comp, "Primary structural semantic frame.")
        elif historical_glyph != target_char and comp not in [trad_radical, target_char]:
            # Deterministic interception of modern simplified layout fragments
            meaning = f"Modern post-war graphic shorthand substitution. This shape is a semantically inert structural placeholder that replaces the complex historical interior architecture of the ancestral character '{historical_glyph}'. It holds zero etymological meaning."
        else:
            meaning = comp_defs.get(comp, "Visual component outline.")
            
        component_facts.append(f"  - Element '{comp}': {meaning}")
        
    component_facts_str = "\n".join(component_facts) if component_facts else "  - No component metadata queried."

    block = routing_directive
    block += f"TARGET CHARACTER TO ANALYZE: {target_char}\n\n"
    block += f"RETRIEVED DICTIONARY DATA:\n{match['rag_payload']}\n\n"
    block += f"DETERMINISTIC VISUAL & METADATA GROUNDS:\n"
    block += f"- Visible Layout Components: {components_str}\n"
    block += f"- Official Traditional Radical Group: {trad_radical} ({rad_meaning})\n"
    block += f"RETRIEVED COMPONENT MEANINGS:\n{component_facts_str}\n"
    block += f"- Residual Strokes (Unihan): {residual_strokes}\n"
    block += f"- Official Academic Grade: {grade_str}\n"
    block += f"- Target JLPT Level: {jlpt_str}\n\n"
    
    block += f"CRITICAL ETYMOLOGICAL GROUND TRUTH:\n"
    block += f"- Classification Type: {classification}\n"
    block += f"- True Semantic Component (Provides Meaning Domain): {semantic_anchor}\n"
    block += f"- True Phonetic Component (Provides Historical Sound Anchor): {phonetic_anchor}\n"
    block += f"- Historical Ancestral Glyph: {historical_glyph}\n"
    block += f"- Shinjitai-Kyujitai Bridge Active: {'True' if is_bridged else 'False'}\n\n"
    
    block += f"DETERMINISTIC PHONETIC ANALYSIS (GROUND TRUTH):\n{analysis_payload}"
    return block

def generate_single_card(char: str, match: dict, original_query: str):
    context_matrix = format_context_block(match, 1)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"CONTEXT MATRIX:\n{context_matrix}\n\nUSER ORIGINAL QUERY: {original_query}"}
    ]
    
    formatted_prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer([formatted_prompt], return_tensors="pt").to(DEVICE)
    
    with torch.no_grad():
        _ = model.generate(
            **inputs,
            streamer=streamer,
            max_new_tokens=768,
            do_sample=True,
            temperature=0.1,  
            top_p=0.9,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
        )

def generate_response_hf(user_query: str):
    found_kanji = []
    for char in user_query:
        if char in JOYO_SET and char not in found_kanji:
            found_kanji.append(char)
            
    found_kanji = found_kanji[:3]
    
    print("\n--- JŌYŌ SENSEI RESPONSES ---")
    
    if found_kanji:
        print(f"[*] Atomic Kanji Detected: {found_kanji}. Processing matching profiles sequentially...\n")
        for char in found_kanji:
            generate_single_card(char, JOYO_MAP[char], user_query)
            print("\n" + "-"*50 + "\n")
    else:
        print("[*] No literal Kanji matched. Running semantic vector search fallback...\n")
        search_results = hybrid_search(user_query, top_k=2)
        if not search_results:
            print("No matching profiles found in either space.\n")
            return
        for match, score, layer in search_results:
            generate_single_card(match['kanji'], match, user_query)
            print("\n" + "-"*50 + "\n")
            
    print("----------------------------")

if __name__ == "__main__":
    print(f"\nSequential Isolated Multi-Card RAG Pipeline (Project Inkstone Sandbox Active).")
    while True:
        query = input("\nAsk Sensei a question: ")
        if query.lower() == 'exit':
            break
        if not query.strip():
            continue
        try:
            generate_response_hf(query)
        except Exception as e:
            print(f"\n[Error] Runtime execution failure: {e}")

