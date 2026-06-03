#!/usr/bin/env python3
import json
import os
import re
import torch
from transformers import TextStreamer

import config
import prompts
from search_engine import InkstoneQueryEngine
from data_engine import InkstoneDataEngine
from context_builder import compile_llm_context_matrix


# ---------------------------------------------------------------------------
# Language detection triggers
# Korean triggers will be added here in Phase 2.
# ---------------------------------------------------------------------------

_ZH_TRIGGERS = {
    # English
    'chinese', 'mandarin', 'cantonese', 'sinitic',
    # French
    'chinois', 'mandarine', 'cantonais',
    # Chinese script
    '中文', '普通话', '普通話', '汉语', '漢語', '廣東話', '粤语', '粵語',
    # Explicit flags
    '/zh', 'zh:',
}


class InkstoneHybridTutor:
    def __init__(self):
        self.db_path = config.FINAL_RUNTIME_DICTIONARY
        if not os.path.exists(self.db_path) and os.path.exists("enriched_master_dictionary.json"):
            self.db_path = "enriched_master_dictionary.json"

        self.data_engine          = InkstoneDataEngine(dict_path=self.db_path)
        self.vector_search_engine = InkstoneQueryEngine()

        self.tokenizer, self.model, self.device = config.initialize_environment()
        self.streamer = TextStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)

        eos_token_ids = {self.tokenizer.eos_token_id}
        if hasattr(self.tokenizer, "all_special_ids") and self.tokenizer.all_special_ids:
            eos_token_ids.update(self.tokenizer.all_special_ids)
        self.final_eos_ids = list(filter(lambda x: x is not None, eos_token_ids))

    # -----------------------------------------------------------------------

    def detect_language(self, text: str) -> str:
        """
        Keyword-based language detection for routing to the correct prompt
        and context builder path.

        Default is Japanese ('ja'). Chinese ('zh') is triggered by any of the
        _ZH_TRIGGERS appearing anywhere in the query (case-insensitive for ASCII).

        Examples:
            "tell me about 話 in Chinese"  → 'zh'
            "parle-moi de 話 en chinois"   → 'zh'
            "tell me about 話"             → 'ja'
            "話 /zh"                       → 'zh'

        Korean routing ('ko') will be wired in Phase 2.
        """
        text_lower = text.lower()
        if any(trigger in text_lower for trigger in _ZH_TRIGGERS):
            return 'zh'
        return 'ja'

    def extract_cjk_characters(self, text: str) -> list:
        cjk_pattern = re.compile(r'[\u4e00-\u9fff]')
        return cjk_pattern.findall(text)

    def execute_inference(self, context_payload: str, raw_query: str, system_prompt: str = None):
        """
        Runs a single inference pass.
        system_prompt defaults to the Japanese SYSTEM_PROMPT when not supplied,
        preserving backward compatibility for Path B (semantic search).
        """
        if system_prompt is None:
            system_prompt = prompts.SYSTEM_PROMPT

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"CONTEXT MATRIX:\n{context_payload}\n\nUSER ORIGINAL QUERY: {raw_query}"
            }
        ]

        formatted_prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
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
                pad_token_id=(
                    self.tokenizer.pad_token_id
                    if self.tokenizer.pad_token_id is not None
                    else self.tokenizer.eos_token_id
                )
            )

    def route_query(self, user_input: str):
        target_chars = self.extract_cjk_characters(user_input)
        lang = self.detect_language(user_input)
        system_prompt = prompts.CHINESE_SYSTEM_PROMPT if lang == 'zh' else prompts.SYSTEM_PROMPT

        # --- PATH A: LITERAL CJK CHARACTER ROUTING ---
        if target_chars:
            print(f"[*] Literal CJK string pattern matched. Targets: {', '.join(target_chars)}"
                  f"  |  Language: {'Chinese' if lang == 'zh' else 'Japanese'}")
            print("=" * 70)

            for char in target_chars:
                payload = self.data_engine.retrieve_character_payload(char)
                if not payload:
                    print(f"\n[!] Character '{char}' does not exist in localized data engine mapping indices.")
                    continue

                resolved_root = payload.get("historical_glyph", char)
                print(f"\n[Data Engine Lookups Pass: {char} -> Resolved Root: {resolved_root}]")
                print("-" * 70)

                context_payload = compile_llm_context_matrix(payload, lang=lang)
                self.execute_inference(context_payload, user_input, system_prompt=system_prompt)
                print("\n" + "=" * 70)

        # --- PATH B: DENSE SEMANTIC VECTOR RETRIEVAL ---
        # Language detection is applied to the system prompt only.
        # The vector index is language-agnostic (multilingual-e5-base).
        else:
            print(f"[*] No literal ideographs found. Executing dense semantic search...")
            print("=" * 70)

            search_hits = self.vector_search_engine.search(user_input, top_k=3)
            if not search_hits:
                print("[!] Dense vector workspace returned zero similarity anchors.")
                return

            print(f"[+] Injection candidates: {[hit['glyph'] for hit in search_hits]}")
            print(f"[Running Conceptual Streaming Pass for query: \"{user_input}\"]")
            print("-" * 70)

            compiled_chunks = []
            for hit in search_hits:
                compiled_chunks.append(
                    f"Match Score: {hit['score']:.4f} | Character Node: {hit['glyph']} "
                    f"(Root: {hit['traditional_root']})\n"
                    f"Payload Segment:\n{hit['rag_context_chunk']}\n"
                    f"{'-'*30}"
                )

            context_payload = "\n".join(compiled_chunks)
            self.execute_inference(context_payload, user_input, system_prompt=system_prompt)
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

