import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextStreamer, BitsAndBytesConfig
from search_engine import hybrid_search

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
KANJI_DICT_PATH = "kanji_dictionary.json"

# 1. Load core dictionary mapping table
print(f"[*] Loading Kanji database from '{KANJI_DICT_PATH}'...")
with open(KANJI_DICT_PATH, "r", encoding="utf-8") as f:
    joyo_list = json.load(f)

JOYO_MAP = {entry["kanji"]: entry for entry in joyo_list}
JOYO_SET = set(JOYO_MAP.keys())

# 2. Initialize 4-bit inference backend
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

# Streamer handles clean real-time console printing per character
streamer = TextStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)

# 3. Clean, highly targeted single-character system prompt
SYSTEM_PROMPT = """You are "Jōyō Sensei", an expert academic linguistic tutor specializing in historical Japanese phonology.
Your task is to analyze the single target Kanji character provided using ONLY the verified historical facts in its retrieved data block.

CRITICAL LINGUISTIC RULES:
1. Native Japanese vocabulary (Kun'yomi) and Chinese-derived readings (On'yomi) have entirely distinct historical origins. Treat them as independent, parallel systems.
2. Never claim or imply a phonetic relationship or etymological evolution between Kun'yomi and On'yomi readings.
3. Use the provided 'DETERMINISTIC PHONETIC ANALYSIS' to clearly state whether readings remained stable or shifted across waves (Go-on vs Kan-on).
4. WARNING AGAINST LABEL CONFLATION: Do not confuse an On'yomi reading string (like 'くん' or 'かん') with system labels like 'Kun'yomi' or 'Kan-on'. Look at literal text strings.

You MUST strictly follow this exact Markdown structure for your output. Do not include any introductory prose:

# Kanji: [Insert Character]

## Sino-Japanese Phonology (On'yomi)
- **Go-on:** [Reading or None Documented]
- **Kan-on:** [Reading or None Documented]
- **Tō-on:** [Reading or None Documented]

## Native Japanese Vocabulary (Kun'yomi)
- **Readings:** [Readings]

## Historical Analysis
[Provide precise academic analysis for this specific character based strictly on its data block]
"""

def generate_single_card(char: str, match: dict, original_query: str):
    """Executes a single, isolated LLM generation pass for an individual character profile."""
    r = match['readings']['on_yomi_classified']
    go, kan, to = r.get('go_on'), r.get('kan_on'), r.get('to_on')
    
    comparison_lines = []
    if go and kan:
        status = "IDENTICAL (Phonetic Stability)" if go == kan else "DIFFERENT (Phonetic Shift/Different Waves)"
        comparison_lines.append(f"- Go-on ('{go}') vs Kan-on ('{kan}'): {status}")
    if go and to:
        status = "IDENTICAL" if go == to else "DIFFERENT"
        comparison_lines.append(f"- Go-on ('{go}') vs Tō-on ('{to}'): {status}")
    if kan and to:
        status = "IDENTICAL" if kan == to else "DIFFERENT"
        comparison_lines.append(f"- Kan-on ('{kan}') vs Tō-on ('{to}'): {status}")
        
    analysis_payload = "\n".join(comparison_lines) if comparison_lines else "- No comparative historical waves documented."
    
    context_matrix = f"TARGET CHARACTER TO ANALYZE: {char}\n\n"
    context_matrix += f"RETRIEVED DICTIONARY DATA:\n{match['rag_payload']}\n\n"
    context_matrix += f"DETERMINISTIC PHONETIC ANALYSIS (GROUND TRUTH):\n{analysis_payload}"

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
            max_new_tokens=512,
            do_sample=True,
            temperature=0.2,
            top_p=0.9,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
        )

def generate_response_hf(user_query: str):
    # Step A: Scan input string and extract up to 3 unique literal Jōyō characters
    found_kanji = []
    for char in user_query:
        if char in JOYO_SET and char not in found_kanji:
            found_kanji.append(char)
            
    found_kanji = found_kanji[:3] # Safety ceiling
    
    print("\n--- JŌYŌ SENSEI RESPONSES ---")
    
    # Step B: Execution Routing Loops
    if found_kanji:
        print(f"[*] Atomic Kanji Detected: {found_kanji}. Processing matching profiles sequentially...\n")
        for char in found_kanji:
            generate_single_card(char, JOYO_MAP[char], user_query)
            print("\n" + "-"*50 + "\n") # Explicit terminal visual partition
    else:
        print("[*] No literal Kanji matched. Running semantic vector search fallback...\n")
        search_results = hybrid_search(user_query, top_k=2) # Cap to top 2 for clean conceptual hits
        if not search_results:
            print("No matching profiles found in either space.\n")
            return
        for match, score, layer in search_results:
            generate_single_card(match['kanji'], match, user_query)
            print("\n" + "-"*50 + "\n")
            
    print("----------------------------")

if __name__ == "__main__":
    print(f"\nSequential Isolated Multi-Card Local RAG Pipeline Active.")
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

