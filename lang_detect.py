# lang_detect.py
"""
Language detection and CJK character extraction for Project Inkstone.

Provides module-level trigger sets and two standalone functions that
were previously methods on InkstoneHybridTutor.
"""
import re

# ---------------------------------------------------------------------------
# Language trigger sets
# ---------------------------------------------------------------------------

ZH_TRIGGERS = {
    'chinese', 'mandarin', 'sinitic',
    'chinois', 'mandarine',
    '中文', '普通話', '普通话', '汉语', '漢語',
    '/zh', 'zh:',
}

JA_TRIGGERS = {
    'japanese', 'kanji', 'kana', 'hiragana', 'katakana',
    'jlpt', 'joyo', 'jōyō', 'onyomi', 'kunyomi',
    "on'yomi", "kun'yomi", 'shinjitai', 'kyujitai',
    'japonais', 'japonaise',
    '日本語', '漢字', '仮名', '平仮名', '片仮名',
    '/ja', 'ja:',
}

KO_TRIGGERS = {
    'korean', 'hanja', 'hangul', 'hangeul', 'sino-korean',
    'coréen', 'hancha',
    '한국어', '한자', '한글', '조선어', '漢字音',
    '/ko', 'ko:',
}

# Human-readable labels, used in routing output
LANG_LABELS = {'ja': 'JAPANESE', 'zh': 'CHINESE', 'ko': 'KOREAN HANJA'}

# ---------------------------------------------------------------------------
# Public functions
# ---------------------------------------------------------------------------

_CJK_RE = re.compile(r'[\u4e00-\u9fff]')


def detect_language(text: str) -> list:
    """
    Returns the list of language profiles to generate, always in
    CHINESE → JAPANESE → KOREAN order.
    No triggers found → all three profiles.
    """
    t = text.lower()
    has_zh = any(trigger in t for trigger in ZH_TRIGGERS)
    has_ja = any(trigger in t for trigger in JA_TRIGGERS)
    has_ko = any(trigger in t for trigger in KO_TRIGGERS)

    langs = []
    if has_zh: langs.append('zh')
    if has_ja: langs.append('ja')
    if has_ko: langs.append('ko')

    return langs if langs else ['zh', 'ja', 'ko']


def extract_cjk_characters(text: str) -> list:
    """Returns all CJK Unified Ideograph characters found in text."""
    return _CJK_RE.findall(text)

