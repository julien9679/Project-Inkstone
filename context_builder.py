# context_builder.py — dispatch layer
# Delegates to language-specific builders in context_ja / context_zh / context_ko.
# Pinyin utilities live in pinyin_utils.py.

from context_ja import _compile_japanese_context_matrix
from context_zh import _compile_chinese_context_matrix
from context_ko import _compile_korean_context_matrix


def compile_llm_context_matrix(payload, lang: str = 'ja') -> str:
    """
    lang='zh' -> Chinese profile  (HSK, Mandarin pinyin, trad/simp)
    lang='ja' -> Japanese profile (JLPT, grade, on/kun'yomi, shinjitai logic)
    lang='ko' -> Korean Hanja profile (Hangul reading, RR, Gyoyuk)
    """
    if not payload:
        return "RETRIEVED DICTIONARY DATA: No verified factual record found in current lexicon."
    if lang == 'zh':
        return _compile_chinese_context_matrix(payload)
    if lang == 'ko':
        return _compile_korean_context_matrix(payload)
    return _compile_japanese_context_matrix(payload)

