# pinyin_utils.py
"""
Pinyin tone conversion utilities for Project Inkstone.
Converts numbered-tone syllables to diacritic form.
Used by context_zh.py at display time.
"""

_TONE_MAP = {
    'a': ('ā','á','ǎ','à','a'),
    'e': ('ē','é','ě','è','e'),
    'i': ('ī','í','ǐ','ì','i'),
    'o': ('ō','ó','ǒ','ò','o'),
    'u': ('ū','ú','ǔ','ù','u'),
    'ü': ('ǖ','ǘ','ǚ','ǜ','ü'),
    'v': ('ǖ','ǘ','ǚ','ǜ','ü'),
}


def _tone_syllable(syllable: str) -> str:
    if not syllable or not syllable[-1].isdigit():
        return syllable.lower()
    tone = int(syllable[-1])
    base = syllable[:-1].lower()
    if tone in (0, 5):
        return base
    if not 1 <= tone <= 4:
        return base
    for primary in ('a', 'e'):
        if primary in base:
            idx = base.index(primary)
            return base[:idx] + _TONE_MAP[primary][tone-1] + base[idx+1:]
    if 'ou' in base:
        idx = base.index('o')
        return base[:idx] + _TONE_MAP['o'][tone-1] + base[idx+1:]
    for i in range(len(base)-1, -1, -1):
        v = base[i]
        if v in _TONE_MAP:
            return base[:i] + _TONE_MAP[v][tone-1] + base[i+1:]
    return base


def format_mandarin(readings: list) -> str:
    if not readings:
        return "None"
    return ", ".join(_tone_syllable(r) for r in readings if r)


def format_compound_pinyin(pinyin_str: str) -> str:
    """
    Converts space-separated numbered-tone pinyin for a compound word.
    'dian4 hua4' → 'diànhuà'
    """
    return "".join(_tone_syllable(s) for s in pinyin_str.split() if s)

