import os
import re
import gzip
import shutil
import zipfile
import urllib.request

# --- JMdict (English subset) ---
JMDICT_URL   = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
JMDICT_GZ    = "JMdict_e.gz"
JMDICT_RAW   = "JMdict_e_raw.xml"
JMDICT_CLEAN = "JMdict_e.xml"
MIN_JMDICT_BYTES = 5 * 1024 * 1024  # 5 MB floor — valid file is ~20–30 MB

# --- Gyoyuk Hanja (교육한자) — Ministry of Education 1800-character list ---
# 900 middle school (중학교) + 900 high school (고등학교) characters.
GYOYUK_URL  = "https://huggingface.co/datasets/rycont/hanja-grade/resolve/main/hanja.csv"
GYOYUK_PATH = "gyoyuk_hanja.csv"

# --- Kengdic (Korean/English dictionary — Joe Speigle / garfieldnate) ---
# TSV: id, surface (Hangul word), hanja, gloss (English), level, created, source
# Indexed by constituent Hanja character -> Korean vocabulary entries.
# License: MPL 2.0 / LGPL 2.0 or later. Replaces CC-CEDICT as Korean compound source.
KENGDIC_URL  = "https://raw.githubusercontent.com/garfieldnate/kengdic/master/kengdic.tsv"
KENGDIC_PATH = "kengdic.tsv"

# --- CC-CEDICT (Chinese-English dictionary for Chinese compound vocabulary) ---
# Format per line: Traditional Simplified [pinyin] /def1/def2/.../
# ~120,000 entries; both traditional and simplified forms per entry.
CEDICT_URL  = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.txt.gz"
CEDICT_GZ   = "cedict.txt.gz"
CEDICT_PATH = "cedict.txt"

# --- HSK 3.0 character list (ivankra/hsk30) ---
# hsk30-chars.csv: pre-built character-level list, 3000 entries.
# Columns (CSV with header row): Simplified, Level, WritingLevel, Traditional, Freq, Examples
# Level values: 1-6 or "7-9" (advanced). Traditional: /-separated variants.
# load_hsk_data() in lexicon_parsers.py parses this by header name.
HSK_URL  = "https://raw.githubusercontent.com/ivankra/hsk30/master/hsk30-chars.csv"
HSK_PATH = "hsk30-chars.csv"

# --- Other character resources ---
RESOURCES = {
    "kanjidic2.xml": "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz",
    "kanjivg.xml":   "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanjivg.xml",
    "dictionary.txt":"https://raw.githubusercontent.com/skishore/makemeahanzi/master/dictionary.txt"
}

UNIHAN_ZIP_URL = "https://www.unicode.org/Public/15.1.0/ucd/Unihan.zip"
UNIHAN_FILES   = ["Unihan_Readings.txt", "Unihan_IRGSources.txt", "Unihan_Variants.txt"]


def download_file(url, destination):
    print(f" -> Fetching {os.path.basename(destination)}...")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            total = int(resp.info().get('Content-Length', 0))
            done  = 0
            with open(destination, 'wb') as f:
                while True:
                    buf = resp.read(16384)
                    if not buf:
                        break
                    done += len(buf)
                    f.write(buf)
                    if total:
                        print(f"\r    {min(int(done*100/total),100)}%", end="")
        print("\n    [+] Done.")
    except Exception as e:
        print(f"\n    [!] Failed: {e}")


def handle_gzip(filepath):
    if filepath.endswith(".gz") and os.path.exists(filepath):
        target = filepath[:-3]
        print(f" -> Decompressing {filepath}...")
        with gzip.open(filepath, 'rb') as fi:
            with open(target, 'wb') as fo:
                shutil.copyfileobj(fi, fo)
        os.remove(filepath)


def sanitize_jmdict():
    """
    Two-pass sanitization for ElementTree compatibility:
      1. Strip entire DOCTYPE block — expat silently fails to yield elements
         when entity declarations are present, even without references.
      2. Strip residual entity references from content (belt-and-suspenders).
    """
    print("[*] Sanitizing JMdict for native parsing...")
    if not os.path.exists(JMDICT_RAW):
        print(f"    [!] Missing: {JMDICT_RAW}")
        return

    entity_ref = re.compile(r'&(?!amp;|lt;|gt;|quot;|apos;)[a-zA-Z0-9_\-]+;')

    with open(JMDICT_RAW, 'r', encoding='utf-8') as f:
        content = f.read()

    content, n = re.subn(r'<!DOCTYPE\s[^[]*\[.*?\]\s*>', '', content, flags=re.DOTALL)
    print(f"    -> DOCTYPE block removed ({n} occurrence(s)).")
    content = entity_ref.sub('', content)

    with open(JMDICT_CLEAN, 'w', encoding='utf-8') as f:
        f.write(content)
    if os.path.exists(JMDICT_RAW):
        os.remove(JMDICT_RAW)
    print(f"    [+] Sanitized file → {JMDICT_CLEAN}")


def fetch_unihan():
    zip_path     = "Unihan.zip"
    needed_files = [f for f in UNIHAN_FILES if not os.path.exists(f)]
    if not needed_files:
        print("[+] Unihan files verified locally.")
        return
    if not os.path.exists(zip_path):
        download_file(UNIHAN_ZIP_URL, zip_path)
    print(" -> Extracting Unihan files...")
    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            for fn in UNIHAN_FILES:
                if fn in z.namelist():
                    z.extract(fn, ".")
                    print(f"    [+] {fn}")
                else:
                    print(f"    [!] {fn} not found in archive.")
        os.remove(zip_path)
    except Exception as e:
        print(f"[!] Unihan error: {e}")


def fetch_cedict():
    if os.path.exists(CEDICT_PATH):
        print(f"[+] '{CEDICT_PATH}' verified locally.")
        return
    download_file(CEDICT_URL, CEDICT_GZ)
    if os.path.exists(CEDICT_GZ):
        handle_gzip(CEDICT_GZ)


def fetch_kengdic():
    if os.path.exists(KENGDIC_PATH):
        kb = os.path.getsize(KENGDIC_PATH) // 1024
        print(f"[+] '{KENGDIC_PATH}' verified locally ({kb} KB).")
        return
    download_file(KENGDIC_URL, KENGDIC_PATH)
    if not os.path.exists(KENGDIC_PATH) or os.path.getsize(KENGDIC_PATH) < 1024:
        print(f"    [!] Kengdic download may have failed.")
        print(f"    Manual URL: {KENGDIC_URL}")


def main():
    print("[*] Initializing asset alignment phase...")

    # Phase 1: JMdict
    jmdict_ok = (os.path.exists(JMDICT_CLEAN) and
                 os.path.getsize(JMDICT_CLEAN) >= MIN_JMDICT_BYTES)
    if jmdict_ok:
        mb = os.path.getsize(JMDICT_CLEAN) // 1024 // 1024
        print(f"[+] '{JMDICT_CLEAN}' verified ({mb} MB).")
    else:
        if os.path.exists(JMDICT_CLEAN):
            print(f"[!] '{JMDICT_CLEAN}' too small — re-downloading.")
            os.remove(JMDICT_CLEAN)
        if os.path.exists("JMdict.xml"):
            print("[!] Legacy 'JMdict.xml' detected — no longer used.")
        download_file(JMDICT_URL, JMDICT_GZ)
        print("[*] Extracting...")
        with gzip.open(JMDICT_GZ, 'rb') as fi:
            with open(JMDICT_RAW, 'wb') as fo:
                shutil.copyfileobj(fi, fo)
        os.remove(JMDICT_GZ)
        sanitize_jmdict()

    # Phase 2: Kanji resources
    for filename, url in RESOURCES.items():
        if os.path.exists(filename):
            print(f"[+] '{filename}' verified locally.")
            continue
        dest = filename + ".gz" if "gz" in url else filename
        download_file(url, dest)
        if dest.endswith(".gz"):
            handle_gzip(dest)

    # Phase 3: Unihan
    fetch_unihan()

    # Phase 4: HSK character list
    if os.path.exists(HSK_PATH):
        print(f"[+] '{HSK_PATH}' verified locally.")
    else:
        download_file(HSK_URL, HSK_PATH)
        if not os.path.exists(HSK_PATH) or os.path.getsize(HSK_PATH) < 1024:
            print(f"    [!] HSK download may have failed.")
            print(f"    Manually download hsk30-chars.csv from: https://github.com/ivankra/hsk30")

    # Phase 5: Gyoyuk Hanja list
    if os.path.exists(GYOYUK_PATH):
        print(f"[+] '{GYOYUK_PATH}' verified locally.")
    else:
        download_file(GYOYUK_URL, GYOYUK_PATH)
        if not os.path.exists(GYOYUK_PATH) or os.path.getsize(GYOYUK_PATH) < 1024:
            print(f"    [!] Gyoyuk download may have failed.")
            print(f"    Source: https://github.com/PANICBUTT0N/hanja_1800")

    # Phase 6: CC-CEDICT (Chinese compound vocabulary)
    fetch_cedict()

    # Phase 7: Kengdic (Korean/English dictionary — replaces CC-CEDICT for Korean compounds)
    fetch_kengdic()

    print("\n[+] Asset alignment complete.")


if __name__ == "__main__":
    main()

