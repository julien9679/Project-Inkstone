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
# Language detection trigger sets
# ---------------------------------------------------------------------------

_ZH_TRIGGERS = {
    'chinese', 'mandarin', 'cantonese', 'sinitic',
    'chinois', 'mandarine', 'cantonais',
    '中文', '普通话', '普通話', '汉语', '漢語', '廣東話', '粤语', '粵語',
    '/zh', 'zh:',
}

_JA_TRIGGERS = {
    'japanese', 'kanji', 'kana', 'hiragana', 'katakana',
    'jlpt', 'joyo', 'jōyō', 'onyomi', 'kunyomi',
    "on'yomi", "kun'yomi", 'shinjitai', 'kyujitai',
    'japonais', 'japonaise',
    '日本語', '漢字', '仮名', '平仮名', '片仮名',
    '/ja', 'ja:',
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

    def detect_language(self, text: str) -> list:
        """
        Returns the list of language profiles to generate for this query.

        Explicit Chinese trigger(s) only  → ['zh']
        Explicit Japanese trigger(s) only → ['ja']
        Both explicit                     → ['ja', 'zh']
        Neither (natural open question)   → ['ja', 'zh']  ← maximum information

        Korean ('ko') will be added here in Phase 2.

        Examples:
            "tell me about 話"              → ['ja', 'zh']
            "tell me about 話 in Chinese"   → ['zh']
            "tell me about 話 in Japanese"  → ['ja']
            "what kanji is this"            → ['ja']
            "compare Japanese and Chinese"  → ['ja', 'zh']
        """
        text_lower = text.lower()
        has_zh = any(t in text_lower for t in _ZH_TRIGGERS)
        has_ja = any(t in text_lower for t in _JA_TRIGGERS)

        if has_zh and not has_ja:
            return ['zh']
        if has_ja and not has_zh:
            return ['ja']
        # Both triggered (comparison query) or neither (open question) → full profile
        return ['ja', 'zh']

    def extract_cjk_characters(self, text: str) -> list:
        return re.compile(r'[\u4e00-\u9fff]').findall(text)

    def execute_inference(self, context_payload: str, raw_query: str, system_prompt: str = None):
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
                max_new_tokens=1200,
                do_sample=True,
                temperature=0.35,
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
        langs        = self.detect_language(user_input)
        multi        = len(langs) > 1

        _LANG_LABELS = {'ja': 'JAPANESE', 'zh': 'CHINESE'}
        _LANG_PROMPTS = {
            'ja': prompts.SYSTEM_PROMPT,
            'zh': prompts.CHINESE_SYSTEM_PROMPT,
        }

        # --- PATH A: LITERAL CJK CHARACTER ROUTING ---
        if target_chars:
            profile_str = ' + '.join(_LANG_LABELS[l] for l in langs)
            print(f"[*] CJK targets: {', '.join(target_chars)}  |  Profiles: {profile_str}")
            print("=" * 70)

            for char in target_chars:
                payload = self.data_engine.retrieve_character_payload(char)
                if not payload:
                    print(f"\n[!] '{char}' not found in data engine.")
                    continue

                resolved_root = payload.get("historical_glyph", char)
                print(f"\n[Data Engine: {char} → {resolved_root}]")

                for lang in langs:
                    if multi:
                        label = _LANG_LABELS[lang]
                        print(f"\n{'━' * 70}")
                        print(f"  ◆  {label} PROFILE")
                        print(f"{'━' * 70}")

                    context = compile_llm_context_matrix(payload, lang=lang)
                    self.execute_inference(context, user_input, system_prompt=_LANG_PROMPTS[lang])

            print("\n" + "=" * 70)

        # --- PATH B: DENSE SEMANTIC VECTOR RETRIEVAL ---
        else:
            print(f"[*] No literal ideographs found. Executing dense semantic search...")
            print("=" * 70)

            search_hits = self.vector_search_engine.search(user_input, top_k=3)
            if not search_hits:
                print("[!] Dense vector workspace returned zero similarity anchors.")
                return

            print(f"[+] Injection candidates: {[hit['glyph'] for hit in search_hits]}")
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
            # Path B uses language detection for the system prompt but runs a single pass
            # (semantic results are already language-agnostic from the index)
            primary_lang = langs[0]
            self.execute_inference(
                context_payload, user_input,
                system_prompt=_LANG_PROMPTS[primary_lang]
            )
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

