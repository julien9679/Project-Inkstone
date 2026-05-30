# tutor_system_hf.py
from transformers import TextStreamer
import torch

from config import initialize_environment
from data_engine import InkstoneDataEngine
from prompts import SYSTEM_PROMPT
from context_builder import compile_llm_context_matrix


def run_pipeline():
    # Initialize decoupled infrastructure
    tokenizer, model, device = initialize_environment()
    engine = InkstoneDataEngine()
    streamer = TextStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)
    
    # --- RESILIENT MULTI-TOKEN EOS HARVESTER ---
    # Aggressively harvest all vocabulary control/special tokens to stop trailing ghost loops
    eos_token_ids = {tokenizer.eos_token_id}
    if hasattr(tokenizer, "all_special_ids") and tokenizer.all_special_ids:
        eos_token_ids.update(tokenizer.all_special_ids)
    
    # Filter out None values and convert to clean list
    final_eos_ids = list(filter(lambda x: x is not None, eos_token_ids))
    # --------------------------------------------

    print(f"\n[Project Inkstone] Decoupled Multi-Lingual Sandbox Active.")
    
    while True:
        query = input("\nAsk Project Inkstone a question: ").strip()
        if query.lower() == 'exit':
            break
        if not query:
            continue
            
        # Parse for characters mapped in our database
        detected_chars = [char for char in query if char in engine.valid_characters]
        if not detected_chars:
            print("[*] No matching CJK baseline characters detected in current lexicon layer.")
            continue
            
        # Process the first valid atomic character found
        target_char = detected_chars[0]
        
        # 1. Fetch decoupled structural raw database payload
        payload = engine.retrieve_character_payload(target_char)
        
        # 2. Extract terminal telemetry directly from the structured payload
        variant_status = ""
        if payload and payload["is_bridge_resolved"]:
            if payload["is_shinjitai"]:
                variant_status = f" [Kyūjitai Variant Matched -> Root: {payload['historical_glyph']}]"
            else:
                variant_status = f" [Shinjitai Core -> Etymology Bridged]"
        
        print(f"\n--- INKSTONE CORE RESPONSES FOR [{target_char}]{variant_status} ---")
        
        # 3. Construct the clean text-driven matrix representation via dedicated builder
        context_matrix = compile_llm_context_matrix(payload)
        
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user", 
                "content": (
                    f"CONTEXT MATRIX:\n{context_matrix}\n\n"
                    f"USER ORIGINAL QUERY: {query}\n\n"
                    f"[STRICT LINGUISTIC CONSTRAINT]: You are acting as a Japanese Kanji expert. "
                    f"Describe character classifications using clean English academic terms (e.g., 'Phono-Semantic Compound'). "
                    f"Completely omit Chinese-specific bracketed labels such as '(形声)' or '（形声）' from your entire analysis."
                )
            }
        ]
        
        formatted_prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer([formatted_prompt], return_tensors="pt").to(device)
        
        with torch.no_grad():
            _ = model.generate(
                **inputs,
                streamer=streamer,
                max_new_tokens=768,
                do_sample=True,
                temperature=0.1,
                top_p=0.9,
                eos_token_id=final_eos_ids,  # <-- Comprehensive token array prevents freeze
                pad_token_id=tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
            )
        print("\n" + "-"*50)


if __name__ == "__main__":
    try:
        run_pipeline()
    except Exception as e:
        print(f"\n[Fatal System Error] Execution halted: {e}")

