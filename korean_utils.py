# korean_utils.py
"""
Korean reading conversion utilities for Project Inkstone.

Converts Unihan kKorean Yale romanization to:
  1. Hangul syllable blocks (화, 한, 어 …) — primary display form
  2. Revised Romanization (RR / 국어의 로마자 표기법, 2000) — phonetic aid

McCune-Reischauer is not used. RR is the official Republic of Korea
standard since 2000 and the only romanization taught in Korean schools.

Unihan kKorean uses a variant of Yale romanization (uppercase).
Rather than mapping Yale → RR directly (lossy and inconsistent),
we convert Yale → Hangul (Unicode syllable block formula) → RR,
using Hangul as the authoritative intermediate.

Public API:
    yale_to_hangul(yale_str) -> str     e.g. 'HWA' → '화'
    hangul_to_rr(hangul_str) -> str     e.g. '화'  → 'hwa'
    format_korean_reading(yale_str) -> (hangul, rr)
"""

# ---------------------------------------------------------------------------
# Hangul syllable formula indices
# ---------------------------------------------------------------------------
# The Unicode Hangul syllable block formula:
#   code = 0xAC00 + (cho_idx * 21 + jung_idx) * 28 + jong_idx

# 초성 (initial consonants) — 19 members, indices 0-18
_CHO  = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅃ',
          'ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ']

# 중성 (vowels) — 21 members, indices 0-20
_JUNG = ['ㅏ','ㅐ','ㅑ','ㅒ','ㅓ','ㅔ','ㅕ','ㅖ','ㅗ','ㅘ',
          'ㅙ','ㅚ','ㅛ','ㅜ','ㅝ','ㅞ','ㅟ','ㅠ','ㅡ','ㅢ','ㅣ']

# 종성 (final consonants) — 28 members, index 0 = no final consonant
_JONG = ['','ㄱ','ㄲ','ㄳ','ㄴ','ㄵ','ㄶ','ㄷ','ㄹ','ㄺ',
          'ㄻ','ㄼ','ㄽ','ㄾ','ㄿ','ㅀ','ㅁ','ㅂ','ㅄ','ㅅ',
          'ㅆ','ㅇ','ㅈ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ']

# ---------------------------------------------------------------------------
# Yale romanization → Hangul index tables
# ---------------------------------------------------------------------------

# Initial consonant: Yale string → 초성 index
# '' (empty) = null initial → silent ㅇ (index 11)
_YALE_CHO = {
    'kk': 1,  'pp': 8,  'tt': 4,  'ss': 10, 'cc': 13,
    'kh': 15, 'th': 16, 'ph': 17, 'ch': 14,
    'k': 0,   'n': 2,   't': 3,   'l': 5,   'm': 6,
    'p': 7,   's': 9,   'c': 12,  'h': 18,
    '':  11,
}

# Vowel: Yale string → 중성 index
_YALE_JUNG = {
    'yay': 3,  'yey': 7,  'way': 10, 'wey': 15,
    'ay':  1,  'ey':  5,  'ya':  2,  'ye':  6,
    'yo':  12, 'yu':  17, 'wu':  13, 'wa':  9,
    'we':  14, 'oy':  11, 'uy':  19, 'wi':  16,
    'a':   0,  'e':   4,  'i':   20, 'o':   8,  'u':  18,
}

# Final consonant: Yale string → 종성 index
# '' = no final consonant (index 0)
_YALE_JONG = {
    'ng': 21, 'kk': 2,   'ss': 20,
    'lk': 9,  'lm': 10,  'lp': 11, 'ls': 12, 'lth': 13, 'lph': 14, 'lh': 15,
    'ks': 3,  'nc': 5,   'nh': 6,  'ps': 18,
    'k':  1,  'n':  4,   't':  7,  'l':  8,
    'm':  16, 'p':  17,  's':  19, 'c':  22, 'h':  27,
    '':   0,
}

# Pre-sort keys by length descending for greedy matching
_CHO_KEYS  = sorted(_YALE_CHO.keys(),  key=len, reverse=True)
_JUNG_KEYS = sorted(_YALE_JUNG.keys(), key=len, reverse=True)
_JONG_KEYS = sorted(_YALE_JONG.keys(), key=len, reverse=True)


def _parse_yale_syllable(syl: str):
    """
    Parses a single lowercase Yale syllable into (cho_idx, jung_idx, jong_idx).
    Returns None if the syllable cannot be parsed.

    Algorithm:
      1. Greedy-match initial consonant (verify a valid vowel follows).
      2. Greedy-match vowel.
      3. Match remainder as final consonant (or empty = no final).
    """
    # Step 1: initial consonant
    cho_key = ''
    for key in _CHO_KEYS:
        if key and syl.startswith(key):
            rest = syl[len(key):]
            if any(rest.startswith(v) for v in _JUNG_KEYS if v):
                cho_key = key
                syl = rest
                break

    # Step 2: vowel
    jung_key = None
    for key in _JUNG_KEYS:
        if syl.startswith(key):
            jung_key = key
            syl = syl[len(key):]
            break

    if jung_key is None:
        return None   # no vowel found — invalid syllable

    # Step 3: final consonant (remainder must exactly match a jong key)
    jong_key = ''
    for key in _JONG_KEYS:
        if key and syl == key:
            jong_key = key
            syl = ''
            break

    if syl:   # unparsed remainder
        return None

    return (_YALE_CHO[cho_key], _YALE_JUNG[jung_key], _YALE_JONG[jong_key])


def yale_to_hangul(yale_str: str) -> str:
    """
    Converts Unihan kKorean Yale romanization string to Hangul syllable block(s).

    Input is uppercase Yale as stored in Unihan (e.g. 'HWA', 'HAN', 'E', 'IL').
    Space-separated tokens are treated as alternative readings and returned
    comma-separated: 'HWA KWUK' → '화, 국'.

    Falls back to lowercase Yale on parse failure (never raises).

    Examples:
        yale_to_hangul('HWA')  → '화'
        yale_to_hangul('E')    → '어'
        yale_to_hangul('IL')   → '일'
        yale_to_hangul('HAN')  → '한'
    """
    if not yale_str or not yale_str.strip():
        return ''

    result = []
    for token in yale_str.strip().split():
        parsed = _parse_yale_syllable(token.lower())
        if parsed is None:
            result.append(token.lower())   # fallback: keep lowercase Yale
            continue
        cho, jung, jong = parsed
        code = 0xAC00 + (cho * 21 + jung) * 28 + jong
        result.append(chr(code))

    return ', '.join(result)


# ---------------------------------------------------------------------------
# Revised Romanization (RR) tables
# For isolated Hanja citation readings — no liaison/assimilation context rules.
# ---------------------------------------------------------------------------

# 초성 → RR (isolated syllable, citation form)
_RR_CHO  = ['g','kk','n','d','tt','r','m','b','pp',
             's','ss','', 'j','jj','ch','k','t','p','h']

# 중성 → RR
_RR_JUNG = ['a','ae','ya','yae','eo','e','yeo','ye','o','wa',
             'wae','oe','yo','u','wo','we','wi','yu','eu','ui','i']

# 종성 → RR (syllable-final, no following syllable)
_RR_JONG = ['','k','k','k','n','n','n','t','l','k',
             'm','p','l','l','p','l','m','p','p','t',
             't','ng','t','t','k','t','p','t']


def hangul_to_rr(hangul_str: str) -> str:
    """
    Converts Hangul syllable blocks to Revised Romanization.

    Designed for isolated Hanja citation readings — morphophonological
    assimilation rules (e.g. ㄱ→ng before ㅇ) are not applied since
    each character is displayed independently.

    Non-Hangul characters (commas, spaces, fallback Yale) pass through
    unchanged, so comma-separated multi-reading strings from yale_to_hangul()
    are handled transparently.

    Examples:
        hangul_to_rr('화')      → 'hwa'
        hangul_to_rr('어')      → 'eo'   (not 'e' — that's McCune-Reischauer)
        hangul_to_rr('한, 국')  → 'han, guk'
    """
    result = []
    for char in hangul_str:
        code = ord(char)
        if 0xAC00 <= code <= 0xD7A3:
            offset = code - 0xAC00
            jong   = offset % 28
            offset //= 28
            jung   = offset % 21
            cho    = offset // 21
            result.append(_RR_CHO[cho] + _RR_JUNG[jung] + _RR_JONG[jong])
        else:
            result.append(char)   # comma, space, or fallback Yale text
    return ''.join(result)


def format_korean_reading(yale_str: str) -> tuple:
    """
    Full pipeline: Unihan kKorean Yale → (Hangul, RR).

    Returns ('', '') if yale_str is empty or None.

    Examples:
        format_korean_reading('HWA')      → ('화', 'hwa')
        format_korean_reading('E')        → ('어', 'eo')
        format_korean_reading('HAN KWUK') → ('한, 국', 'han, guk')
    """
    if not yale_str:
        return '', ''
    hangul = yale_to_hangul(yale_str)
    rr     = hangul_to_rr(hangul)
    return hangul, rr

