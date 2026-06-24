#!/usr/bin/env python3
import os
import torch
from transformers import TextStreamer

import config
from lang_detect import detect_language, extract_cjk_characters, LANG_LABELS
from prompt_ja import JAPANESE_SYSTEM_PROMPT
from prompt_zh import CHINESE_SYSTEM_PROMPT
from prompt_ko import KOREAN_SYSTEM_PROMPT
from session import InkstoneSession
from search_engine import InkstoneQueryEngine
from data_engine import InkstoneDataEngine
from context_builder import compile_llm_context_matrix

_LANG_PROMPTS = {'ja': JAPANESE_SYSTEM_PROMPT, 'zh': CHINESE_SYSTEM_PROMPT, 'ko': KOREAN_SYSTEM_PROMPT}
_SEP          = '━' * 70

# ---------------------------------------------------------------------------
# Conversational follow-up system prompt
# Used when PATH A is reached via last_chars and the char/lang combo has
# already been profiled this session — answer directly, no full profile.
# ---------------------------------------------------------------------------

_CONV_SYSTEM_PROMPT = """\
You are Project Inkstone, a scholarly CJK character tutor with expertise in \
Chinese, Japanese, and Korean Hanja.

The user has already received full character profiles earlier in this session. \
They are now asking a follow-up question. Answer it directly and conversationally \
in plain prose — no markdown section headers, no bullet lists. Draw only on the \
character data provided in the context matrix below and the recent conversation \
history. Keep your answer concise: a few sentences to a short paragraph is ideal. \
If the question cannot be answered from the available data, say so clearly rather \
than speculating."""


# ---------------------------------------------------------------------------
# Validity filter
# ---------------------------------------------------------------------------

def _is_valid_for_lang(target_char: str, payload: dict, lang: str) -> bool:
    """
    Returns True if the queried character form is appropriate for the given
    language profile.

    Japanese — skip if target is the simplified Chinese form and is distinct
               from both the traditional root and the Japanese shinjitai.
    Chinese  — skip if target is a Japanese shinjitai that is NOT also the
               simplified Chinese form.
    Korean   — skip if the character has no Sino-Korean reading in Unihan.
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
        ko_branch = payload.get("korean_hanja") or {}
        return bool(ko_branch.get("hangul"))

    return True


# ---------------------------------------------------------------------------
# Main tutor class
# ---------------------------------------------------------------------------

class InkstoneHybridTutor:
    def __init__(self):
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

        self.last_chars = []       # most recently analysed characters
        self.session    = InkstoneSession()



    # -----------------------------------------------------------------------
    # Inference — full scholarly profile
    # -----------------------------------------------------------------------

    def execute_inference(self, context_payload: str, raw_query: str,
                          system_prompt: str = None):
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

    # -----------------------------------------------------------------------
    # Inference — conversational follow-up
    # -----------------------------------------------------------------------

    def execute_conversational(self, context_payload: str, raw_query: str,
                               turn_log: str = ""):
        """
        Answer a follow-up question about a previously profiled character
        without regenerating the full scholarly profile.
        Injects the stored context matrix and the recent conversation log.
        Uses a lower token budget — conversational answers are short.
        """
        user_content_parts = []
        if turn_log:
            user_content_parts.append(turn_log)
        user_content_parts.append(f"CONTEXT MATRIX:\n{context_payload}")
        user_content_parts.append(f"USER FOLLOW-UP QUERY: {raw_query}")

        messages = [
            {"role": "system", "content": _CONV_SYSTEM_PROMPT},
            {"role": "user", "content": "\n\n".join(user_content_parts)}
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

    # -----------------------------------------------------------------------
    # Query routing
    # -----------------------------------------------------------------------

    def route_query(self, user_input: str):
        langs  = detect_language(user_input)
        multi  = len(langs) > 1

        # ------------------------------------------------------------------
        # Character partitioning
        #
        # A character the user typed is "fresh" if it has not been profiled
        # in any language this session. A character already in the session
        # store is "known" — the user is referencing it, not requesting a
        # new profile.
        #
        # The fallback to last_chars only fires when the query contains no
        # CJK at all; those chars are all known by definition (they were
        # just discussed).
        # ------------------------------------------------------------------
        query_chars      = extract_cjk_characters(user_input)
        known_in_session = set(self.session.profiled_chars())

        if query_chars:
            fresh_chars = [c for c in query_chars if c not in known_in_session]
            convo_chars = [c for c in query_chars if c in known_in_session]
        elif self.last_chars:
            fresh_chars = [c for c in self.last_chars if c not in known_in_session]
            convo_chars = [c for c in self.last_chars if c in known_in_session]
        else:
            fresh_chars = []
            convo_chars = []

        all_chars = fresh_chars + convo_chars

        # --- PATH A-PROFILE: characters new to this session ---
        if fresh_chars:
            profile_str = ' + '.join(LANG_LABELS[l] for l in langs)
            print(f"[*] CJK targets: {', '.join(fresh_chars)}  |  Profiles: {profile_str}")
            print("=" * 70)

            for char in fresh_chars:
                payload = self.data_engine.retrieve_character_payload(char)
                if not payload:
                    print(f"\n[!] '{char}' not found in data engine.")
                    continue

                resolved = payload.get("historical_glyph", char)
                print(f"\n[Data Engine: {char} → {resolved}]")

                ran_any = False
                for lang in langs:
                    if not _is_valid_for_lang(char, payload, lang):
                        if multi:
                            print(f"\n{_SEP}")
                            print(f"  ◆  {LANG_LABELS[lang]} PROFILE — not applicable for this character form")
                            print(_SEP)
                        continue

                    if multi:
                        print(f"\n{_SEP}\n  ◆  {LANG_LABELS[lang]} PROFILE\n{_SEP}")

                    context = compile_llm_context_matrix(payload, lang=lang)
                    self.execute_inference(context, user_input,
                                          system_prompt=_LANG_PROMPTS[lang])
                    self.session.store_context(char, lang, context)
                    ran_any = True

                if not ran_any:
                    print(f"\n[!] No profiles could be generated for '{char}' "
                          f"in the requested language(s): {', '.join(langs)}")

            print("\n" + "=" * 70)

        # --- PATH A-CONVO: characters already profiled this session ---
        if convo_chars:
            # Gather all stored contexts for the chars/langs the user asked about,
            # then make a single conversational call with the combined context.
            # This lets the model address cross-character or cross-language questions
            # in one coherent response rather than one response per char.
            context_sections = []
            for char in convo_chars:
                for lang in langs:
                    stored = self.session.get_context(char, lang)
                    if stored:
                        label = LANG_LABELS.get(lang, lang.upper())
                        context_sections.append(
                            f"=== SESSION CONTEXT: {char} [{label}] ===\n{stored}"
                        )

            if context_sections:
                print(f"[*] Follow-up on: {', '.join(convo_chars)}"
                      f"  |  {', '.join(LANG_LABELS[l] for l in langs)}")
                print("=" * 70)
                combined_context = "\n\n".join(context_sections)
                turn_log         = self.session.format_log()
                self.execute_conversational(combined_context, user_input, turn_log)
                print("\n" + "=" * 70)

        # --- PATH B: DENSE SEMANTIC SEARCH ---
        # Only fires when there are no CJK chars in the query and last_chars
        # is empty or fully unresolved.
        if not fresh_chars and not convo_chars:
            print("[*] No literal ideographs — executing dense semantic search...")
            print("=" * 70)

            hits = self.vector_search_engine.search(user_input, top_k=3)
            if not hits:
                print("[!] Vector search returned no results.")
                return

            print(f"[+] Candidates: {[h['glyph'] for h in hits]}")
            print("-" * 70)

            chunks = [
                f"Match Score: {h['score']:.4f} | Node: {h['glyph']} "
                f"(Root: {h['traditional_root']})\n{h['rag_context_chunk']}\n{'-'*30}"
                for h in hits
            ]

            if self.session.has_history():
                self.execute_conversational(
                    "\n".join(chunks), user_input, self.session.format_log()
                )
            else:
                self.execute_inference(
                    "\n".join(chunks), user_input,
                    system_prompt=_LANG_PROMPTS[langs[0]]
                )

            self.session.add_turn("user", user_input)
            self.session.add_turn("assistant", "[semantic search response]")
            print("\n" + "=" * 70)
            return

        # Log the turn
        if all_chars:
            self.session.add_turn("user", user_input)
            self.session.add_turn(
                "assistant",
                f"Covered: {', '.join(all_chars)} "
                f"[{', '.join(LANG_LABELS[l] for l in langs)}]"
            )
            self.last_chars = list(all_chars)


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

