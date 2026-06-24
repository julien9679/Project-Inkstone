# parsers_korean.py
import os
import re
import csv


def load_gyoyuk_data(path="gyoyuk_hanja.csv"):
    """
    Loads the Korean Ministry of Education Gyoyuk Hanja (교육한자) classification.

    Source: rycont/hanja-grade on HuggingFace (originally PANICBUTT0N/hanja_1800).
    Contains 1800 characters: 900 middle school (중학교) + 900 high school (고등학교).

    The parser is format-tolerant: it locates the Hanja character column and
    grade/level column by scanning headers and cell content rather than assuming
    fixed positions. Grade is normalised to 'middle', 'high', or a KLH grade string.

    Returns: {hanja_char: 'middle' | 'high' | klh_grade_string}
    """
    gyoyuk = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return gyoyuk

    print(f" -> Loading Gyoyuk Hanja classification from '{path}'...")

    def _normalise_grade(val: str) -> str:
        v  = val.strip()
        vl = v.lower()
        if any(m in vl for m in ('중학교', '중', 'middle', 'junior')):
            return 'middle'
        if any(h in vl for h in ('고등학교', '고등', '고', 'high', 'senior')):
            return 'high'
        if '급' in v or '특' in v:
            return v
        if v == '1':
            return 'middle'
        if v == '2':
            return 'high'
        return ''

    with open(path, encoding='utf-8') as f:
        lines = f.readlines()

    if not lines:
        return gyoyuk

    header = [c.strip().strip('"') for c in lines[0].split(',')]

    hanja_col = 0
    for i, h in enumerate(header):
        if any(k in h.lower() for k in ('hanja', 'char', '한자', '자')):
            hanja_col = i
            break

    level_col = None
    for i, h in enumerate(header):
        if any(k in h.lower() for k in ('level', 'grade', 'school', '급', '학교', '등급')):
            level_col = i
            break

    cjk   = re.compile(r'[\u4e00-\u9fff]')
    count = 0

    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        parts = [p.strip().strip('"') for p in line.split(',')]

        hanja_cell = parts[hanja_col] if hanja_col < len(parts) else ''
        chars = cjk.findall(hanja_cell)
        if not chars:
            for p in parts:
                chars = cjk.findall(p)
                if chars:
                    break
        if not chars:
            continue
        char = chars[0]

        grade = ''
        if level_col is not None and level_col < len(parts):
            grade = _normalise_grade(parts[level_col])
        if not grade:
            for p in parts:
                grade = _normalise_grade(p)
                if grade:
                    break

        if char and grade:
            gyoyuk[char] = grade
            count += 1

    middle = sum(1 for v in gyoyuk.values() if v == 'middle')
    high   = sum(1 for v in gyoyuk.values() if v == 'high')
    print(f" -> Gyoyuk index: {count} characters classified ({middle} middle, {high} high).")
    return gyoyuk


def load_kengdic(path="kengdic.tsv"):
    """
    Load Kengdic Korean/English dictionary (garfieldnate/kengdic, MPL 2.0/LGPL).

    The TSV has columns: id, surface (Hangul word), hanja, gloss (English),
    level, created, source.

    Returns a dict keyed by each constituent Hanja character in the compound:
        { '作': [{"hangul": "작품", "hanja": "作品", "gloss": "A work of art"}, ...] }

    Entries mixing Hanja and Hangul in the hanja column (e.g. '改作하다') are
    skipped — those are grammatical forms, not pure compound vocabulary.
    """
    kengdic_map = {}

    if not os.path.exists(path):
        print(f"[!] Warning: '{path}' missing. Run: python download_assets.py")
        return kengdic_map

    print(f" -> Loading Kengdic from '{path}'...")

    cjk_re    = re.compile(r'[\u4e00-\u9fff]')
    hangul_re = re.compile(r'[\uAC00-\uD7A3]')
    count     = 0

    with open(path, encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            hanja_str  = (row.get('hanja')   or '').strip()
            hangul_str = (row.get('surface') or '').strip()
            gloss_str  = (row.get('gloss')   or '').strip()

            if not hanja_str or not hangul_str:
                continue
            if hangul_re.search(hanja_str):
                continue

            hanja_chars = cjk_re.findall(hanja_str)
            if not hanja_chars:
                continue

            entry = {"hangul": hangul_str, "hanja": hanja_str, "gloss": gloss_str}

            for char in set(hanja_chars):
                kengdic_map.setdefault(char, []).append(entry)
                count += 1

    total_chars      = len(kengdic_map)
    total_with_gloss = sum(
        1 for entries in kengdic_map.values()
        for e in entries if e["gloss"]
    )
    print(f" -> Kengdic: {total_chars} characters indexed, "
          f"{count} compound entries ({total_with_gloss} with English gloss).")
    return kengdic_map

