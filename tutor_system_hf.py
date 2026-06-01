#!/usr/bin/env python3
import json
import os
import re
import torch
from transformers import TextStreamer

import config
import prompts
from search_engine import InkstoneQueryEngine
from data_engine import InkstoneDataEngine               # Re-imported data engine
from context_builder import compile_llm_context_matrix  # Context schema processor

class InkstoneHybridTutor:
    def __init__(self):
        self.db_path = config.FINAL_RUNTIME_DICTIONARY
        if not os.path.exists(self.db_path) and os.path.exists("enriched_master_dictionary.json"):
            self.db_path = "enriched_master_dictionary.json"
            
        # Instantiate the Data Engine explicitly
        self.data_engine = InkstoneDataEngine(dict_path=self.db_path)
        self.vector_search_engine = InkstoneQueryEngine()
        
        self.tokenizer, self.model, self.device = config.initialize_environment()
        self.streamer = TextStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        
        eos_token_ids = {self.tokenizer.eos_token_id}
        if hasattr(self.tokenizer, "all_special_ids") and self.tokenizer.all_special_ids:
            eos_token_ids.update(self.tokenizer.all_special_ids)
        self.final_eos_ids = list(filter(lambda x: x is not None, eos_token_ids))

    def extract_cjk_characters(self, text: str) -> list:
        cjk_pattern = re.compile(r'[\u4e00-\u9fff]')
        return cjk_pattern.findall(text)

    def execute_inference(self, context_payload: str, raw_query: str):
        messages = [
            {"role": "system", "content": prompts.SYSTEM_PROMPT},
            {
                "role": "user", 
                "content": f"CONTEXT MATRIX:\n{context_payload}\n\nUSER ORIGINAL QUERY: {raw_query}"
            }
        ]
        
        formatted_prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer([formatted_prompt], return_tensors="pt").to(self.device)
        
        with torch.no_grad():
            self.model.generate(
                **inputs,
                streamer=self.streamer,
                max_new_tokens=1024,
                do_sample=True,
                temperature=0.1,
                top_p=0.9,
                eos_token_id=self.final_eos_ids,
                pad_token_id=self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else self.tokenizer.eos_token_id
            )

    def route_query(self, user_input: str):
        target_chars = self.extract_cjk_characters(user_input)
        
        # --- PATH A: DATA ENGINE INTEGRATED CHARACTER ROUTING ---
        if target_chars:
            print(f"[*] Literal CJK string pattern matched. Targets: {', '.join(target_chars)}")
            print("=" * 70)
            
            for char in target_chars:
                # Retrieve the cleanly separated payload block structure from data_engine
                payload = self.data_engine.retrieve_character_payload(char)
                if not payload:
                    print(f"\n[!] Character '{char}' does not exist in localized data engine mapping indices.")
                    continue
                
                resolved_root = payload.get("historical_glyph", char)
                print(f"\n[Data Engine Lookups Pass: {char} -> Resolved Root: {resolved_root}]")
                print("-" * 70)
                
                # Formulate structural context using the structured schema matrix builder
                context_payload = compile_llm_context_matrix(payload)
                self.execute_inference(context_payload, user_input)
                print("\n" + "=" * 70)
                
        # --- PATH B: DENSE SEMANTIC VECTOR RETRIEVAL (TRUE RAG) ---
        else:
            print(f"[*] No literal ideographs found. Executing dense matrix cosine similarity search...")
            print("=" * 70)
            
            search_hits = self.vector_search_engine.search(user_input, top_k=3)
            if not search_hits:
                print("[!] Dense vector workspace returned zero similarity anchors.")
                return
                
            print(f"[+] Dense matrix match resolved. Injection candidates pooled: {[hit['glyph'] for hit in search_hits]}")
            print(f"[Running Conceptual Streaming Pass for query: \"{user_input}\"]")
            print("-" * 70)
            
            compiled_chunks = []
            for hit in search_hits:
                compiled_chunks.append(
                    f"Match Score: {hit['score']:.4f} | Character Node: {hit['glyph']} (Root: {hit['traditional_root']})\n"
                    f"Payload Segment:\n{hit['rag_context_chunk']}\n"
                    f"{'-'*30}"
                )
            
            context_payload = "\n".join(compiled_chunks)
            self.execute_inference(context_payload, user_input)
            print("\n" + "=" * 70)


if __name__ == "__main__":
    tutor_system = InkstoneHybridTutor()
    
    while True:
        try:
            user_query = input("\nAsk Project Inkstone a question (or type 'exit'): ").strip()
            if user_query.lower() == 'exit':
                break
            if not user_query:
                continue
            tutor_system.route_query(user_query)
        except KeyboardInterrupt:
            break

