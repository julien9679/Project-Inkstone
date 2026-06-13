#!/usr/bin/env python3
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
    'chinese', 'mandarin', 'sinitic',
    'chinois', 'mandarine',
    '\u4e2d\u6587', '\u666e\u901a\u8bdd', '\u666e\u901a\u8a71', '\u6c49\u8bed', '\u6f22\u8a9e',
    '/zh', 'zh:',
}

_JA_TRIGGERS = {
    'japanese', 'kanji', 'kana', 'hiragana', 'katakana',
    'jlpt', 'joyo', 'j\u014dy\u014d', 'onyomi', 'kunyomi',
    "on'yomi", "kun'yomi", 'shinjitai', 'kyujitai',
    'japonais', 'japonaise',
    '\u65e5\u672c\u8a9e', '\u6f22\u5b57', '\u4eee\u540d', '\u5e73\u4eee\u540d', '\u7247\u4eee\u540d',
    '/ja', 'ja:',
}

_KO_TRIGGERS = {
    'korean', 'hanja', 'hangul', 'hangeul', 'sino-korean',
    'cor\u00e9en', 'hancha',
    '\ud55c\uad6d\uc5b4', '\ud55c\uc790', '\ud55c\uae00', '\uc870\uc120\uc5b4', '\u6f22\u5b57\u97f3',
    '/ko', 'ko:',
}

_LANG_LABELS  = {'ja': 'JAPANESE', 'zh': 'CHINESE', 'ko': 'KOREAN HANJA'}
_LANG_PROMPTS = {'ja': None, 'zh': None, 'ko': None}   # populated after prompts import
_SEP          = '━' * 70


def _is_valid_for_lang(target_char: str, payload: dict, lang: str) -> bool:
    """
    Returns True if the queried character form is appropriate for the given
    language profile.

    Japanese profile \u2014 skip if target is the simplified Chinese form and is
    distinct from both the traditional root and the Japanese shinjitai:
        \u5e7f (simp-ZH of \u5ee3, not the shinjitai \u5e83) \u2192 skip Japanese profile

    Chinese profile \u2014 skip if target is a Japanese shinjitai that is NOT also
    the simplified Chinese form:
        \u5e83 (shinjitai of \u5ee3, not the simp-ZH \u5e7f) \u2192 skip Chinese profile

    Traditional root (\u5ee3) \u2192 valid for both profiles.
    """
    trad_root = payload.get("historical_glyph", target_char)
    is_shin   = payload.get("is_shinjitai", False)
    simp_zh   = (payload.get("simplified_chinese") or {}).get("glyph")

    if lang == 'ja':
        if (simp_zh
                and target_char == simp_zh
                and target_char != trad_root
                and not is_shin):
            return False
        return True

    if lang == 'zh':
        if (is_shin
                and target_char != trad_root
                and (not simp_zh or target_char != simp_zh)):
            return False
        return True

    if lang == 'ko':
        # Korean profile only makes sense when we have a Sino-Korean reading
        ko_branch = payload.get("korean_hanja") or {}
        return bool(ko_branch.get("hangul"))

    return True


class InkstoneHybridTutor:
    def __init__(self):
        # Resolve dictionary path
        self.db_path = config.FINAL_RUNTIME_DICTIONARY
        if not os.path.exists(self.db_path) and os.path.exists("enriched_master_dictionary.json"):
            self.db_path = "enriched_master_dictionary.json"

        self.data_engine          = InkstoneDataEngine(dict_path=self.db_path)
        self.vector_search_engine = InkstoneQueryEngine()
        self.tokenizer, self.model, self.device = config.initialize_environment()
        self.streamer = TextStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)

        eos_ids = {self.tokenizer.eos_token_id}
        if hasattr(self.tokenizer, "all_special_ids"):
            eos_ids.update(self.tokenizer.all_special_ids)
        self.final_eos_ids = list(filter(None, eos_ids))

        # Wire prompt lookup after import
        _LANG_PROMPTS['ja'] = prompts.SYSTEM_PROMPT
        _LANG_PROMPTS['zh'] = prompts.CHINESE_SYSTEM_PROMPT
        _LANG_PROMPTS['ko'] = prompts.KOREAN_SYSTEM_PROMPT

        self.last_chars = []   # most recently analysed characters

    # -----------------------------------------------------------------------

    def detect_language(self, text: str) -> list:
        """
        Returns the list of language profiles to generate, always in
        CHINESE \u2192 JAPANESE \u2192 KOREAN order.

        No triggers \u2192 all three profiles (maximum information, consistent order).
        Explicit trigger(s) \u2192 only the triggered language(s), same order.
        """
        t = text.lower()
        has_zh = any(trigger in t for trigger in _ZH_TRIGGERS)
        has_ja = any(trigger in t for trigger in _JA_TRIGGERS)
        has_ko = any(trigger in t for trigger in _KO_TRIGGERS)

        langs = []
        if has_zh: langs.append('zh')
        if has_ja: langs.append('ja')
        if has_ko: langs.append('ko')

        return langs if langs else ['zh', 'ja', 'ko']

    def extract_cjk_characters(self, text: str) -> list:
        return re.compile(r'[\u4e00-\u9fff]').findall(text)

    def execute_inference(self, context_payload: str, raw_query: str, system_prompt: str = None):
        if system_prompt is None:
            system_prompt = prompts.SYSTEM_PROMPT

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",
             "content": f"CONTEXT MATRIX:\n{context_payload}\n\nUSER ORIGINAL QUERY: {raw_query}"}
        ]
        formatted = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer([formatted], return_tensors="pt").to(self.device)

        with torch.no_grad():
            self.model.generate(
                **inputs,
                streamer=self.streamer,
                max_new_tokens=config.MAX_NEW_TOKENS,
                do_sample=True,
                temperature=config.TEMPERATURE,
                top_p=config.TOP_P,
                eos_token_id=self.final_eos_ids,
                pad_token_id=(self.tokenizer.pad_token_id
                              if self.tokenizer.pad_token_id is not None
                              else self.tokenizer.eos_token_id)
            )

    def route_query(self, user_input: str):
        target_chars = self.extract_cjk_characters(user_input)
        langs        = self.detect_language(user_input)
        multi        = len(langs) > 1

        # Follow-up with no CJK → carry forward the last discussed characters.
        # PATH B only fires when there is genuinely no context to draw on.
        if not target_chars and self.last_chars:
            target_chars = self.last_chars

        # --- PATH A: LITERAL CJK (or carried from previous turn) ---
        if target_chars:
            profile_str = ' + '.join(_LANG_LABELS[l] for l in langs)
            print(f"[*] CJK targets: {', '.join(target_chars)}  |  Profiles: {profile_str}")
            print("=" * 70)

            for char in target_chars:
                payload = self.data_engine.retrieve_character_payload(char)
                if not payload:
                    print(f"\n[!] '{char}' not found in data engine.")
                    continue

                resolved = payload.get("historical_glyph", char)
                print(f"\n[Data Engine: {char} \u2192 {resolved}]")

                ran_any = False
                for lang in langs:
                    if not _is_valid_for_lang(char, payload, lang):
                        if multi:
                            label = _LANG_LABELS[lang]
                            print(f"\n{_SEP}")
                            print(f"  \u25c6  {label} PROFILE \u2014 not applicable for this character form")
                            print(_SEP)
                        continue

                    if multi:
                        print(f"\n{_SEP}\n  ◆  {_LANG_LABELS[lang]} PROFILE\n{_SEP}")

                    context = compile_llm_context_matrix(payload, lang=lang)
                    self.execute_inference(context, user_input, system_prompt=_LANG_PROMPTS[lang])
                    ran_any = True

                if not ran_any:
                    print(f"\n[!] No profiles could be generated for '{char}' "
                          f"in the requested language(s): {', '.join(langs)}")

            self.last_chars = list(target_chars)
            print("\n" + "=" * 70)

        # --- PATH B: DENSE SEMANTIC SEARCH ---
        else:
            print("[*] No literal ideographs \u2014 executing dense semantic search...")
            print("=" * 70)

            hits = self.vector_search_engine.search(user_input, top_k=3)
            if not hits:
                print("[!] Vector search returned no results.")
                return

            print(f"[+] Candidates: {[h['glyph'] for h in hits]}")
            print("-" * 70)

            chunks = [
                f"Match Score: {h['score']:.4f} | Node: {h['glyph']} (Root: {h['traditional_root']})\n"
                f"{h['rag_context_chunk']}\n{'-'*30}"
                for h in hits
            ]
            self.execute_inference(
                "\n".join(chunks), user_input,
                system_prompt=_LANG_PROMPTS[langs[0]]
            )
            print("\n" + "=" * 70)


if __name__ == "__main__":
    tutor = InkstoneHybridTutor()
    while True:
        try:
            q = input("\nAsk Project Inkstone a question (or type 'exit'): ").strip()
            if q.lower() == 'exit':
                break
            if q:
                tutor.route_query(q)
        except KeyboardInterrupt:
            break

