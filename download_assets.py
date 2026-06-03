import os
import re
import gzip
import shutil
import zipfile
import urllib.request

# --- Target Destinations & Endpoints ---
JMDICT_URL   = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
JMDICT_GZ    = "JMdict_e.gz"
JMDICT_RAW   = "JMdict_e_raw.xml"
JMDICT_CLEAN = "JMdict_e.xml"

# Valid JMdict_e is ~20-30MB uncompressed. Anything under this threshold
# is treated as a corrupt/incomplete file and triggers a re-download.
MIN_JMDICT_BYTES = 5 * 1024 * 1024  # 5MB

RESOURCES = {
    "kanjidic2.xml": "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz",
    "kanjivg.xml":   "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanjivg.xml",
    "dictionary.txt":"https://raw.githubusercontent.com/skishore/makemeahanzi/master/dictionary.txt"
}

UNIHAN_ZIP_URL = "https://www.unicode.org/Public/15.1.0/ucd/Unihan.zip"
UNIHAN_FILES   = ["Unihan_Readings.txt", "Unihan_IRGSources.txt", "Unihan_Variants.txt"]


def download_file(url, destination):
    """Downloads a file with a custom User-Agent and a progress indicator."""
    print(f" -> Fetching {os.path.basename(destination)}...")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            total_size = int(response.info().get('Content-Length', 0))
            bytes_downloaded = 0
            block_size = 16384
            with open(destination, 'wb') as out_file:
                while True:
                    buffer = response.read(block_size)
                    if not buffer:
                        break
                    bytes_downloaded += len(buffer)
                    out_file.write(buffer)
                    if total_size > 0:
                        progress = min(int(bytes_downloaded * 100 / total_size), 100)
                        print(f"\r    Downloading: {progress}%", end="")
        print("\n    [+] Download complete.")
    except Exception as e:
        print(f"\n    [!] Failed to download {url}: {e}")


def handle_gzip(filepath):
    """Decompresses standard .gz assets cleanly."""
    if filepath.endswith(".gz") and os.path.exists(filepath):
        target_name = filepath[:-3]
        print(f" -> Decompressing {filepath} into {target_name}...")
        with gzip.open(filepath, 'rb') as f_in:
            with open(target_name, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        os.remove(filepath)


def sanitize_jmdict():
    """
    Produces a fully ElementTree-safe XML file from the raw JMdict download.

    Two-pass sanitization:
      Pass 1: Strip the entire DOCTYPE block (<!DOCTYPE ... ]>).
              JMdict's DOCTYPE declares hundreds of custom entities. Python's
              expat parser (used by xml.etree.ElementTree) silently fails to
              yield any elements when entity declarations are present, even
              when no entity references appear in the content. Removing the
              DOCTYPE block entirely eliminates this issue.
      Pass 2: Strip any residual custom entity references from element content
              as a belt-and-suspenders measure.

    The fields consumed by load_jmdict() — <keb>, <reb>, <ke_pri>, <gloss> —
    contain plain text and are unaffected by either stripping pass.
    """
    print("[*] Sanitizing JMdict for safe native parsing...")
    if not os.path.exists(JMDICT_RAW):
        print(f"    [!] Missing target file: {JMDICT_RAW}")
        return

    entity_ref_regex = re.compile(r'&(?!amp;|lt;|gt;|quot;|apos;)[a-zA-Z0-9_\-]+;')

    with open(JMDICT_RAW, 'r', encoding='utf-8') as f_in:
        content = f_in.read()

    # Pass 1: strip DOCTYPE block
    content, n = re.subn(r'<!DOCTYPE\s[^[]*\[.*?\]\s*>', '', content, flags=re.DOTALL)
    if n:
        print(f"    -> DOCTYPE block removed ({n} occurrence(s)).")
    else:
        print(f"    [!] No DOCTYPE block detected — format may differ from expected.")

    # Pass 2: strip remaining entity references
    content = entity_ref_regex.sub('', content)

    with open(JMDICT_CLEAN, 'w', encoding='utf-8') as f_out:
        f_out.write(content)

    if os.path.exists(JMDICT_RAW):
        os.remove(JMDICT_RAW)
    print(f"    [+] Clean, parseable dictionary written to: {JMDICT_CLEAN}")


def fetch_unihan():
    """Downloads and extracts only the required relational files from Unihan."""
    zip_path = "Unihan.zip"
    needed_files = [f for f in UNIHAN_FILES if not os.path.exists(f)]

    if not needed_files:
        print("[+] Unihan components already present locally.")
        return

    if not os.path.exists(zip_path):
        print(" -> Unihan database missing.")
        download_file(UNIHAN_ZIP_URL, zip_path)

    print(" -> Extracting required Unihan relational data streams...")
    try:
        with zipfile.ZipFile(zip_path, 'r') as archive:
            for file_name in UNIHAN_FILES:
                if file_name in archive.namelist():
                    archive.extract(file_name, ".")
                    print(f"    [+] Extracted: {file_name}")
                else:
                    print(f"    [!] Error: {file_name} not found in archive.")
        os.remove(zip_path)
    except Exception as e:
        print(f"[!] Structural error processing Unihan archive: {e}")


def main():
    print("[*] Initializing Consolidated Ingestion & Asset Alignment Phase...")

    # Phase 1: JMdict (English subset)
    jmdict_valid = (
        os.path.exists(JMDICT_CLEAN) and
        os.path.getsize(JMDICT_CLEAN) >= MIN_JMDICT_BYTES
    )
    if jmdict_valid:
        size_mb = os.path.getsize(JMDICT_CLEAN) // 1024 // 1024
        print(f"[+] Asset '{JMDICT_CLEAN}' verified locally ({size_mb}MB).")
    else:
        if os.path.exists(JMDICT_CLEAN):
            print(f"[!] '{JMDICT_CLEAN}' exists but is suspiciously small — re-downloading.")
            os.remove(JMDICT_CLEAN)
        if os.path.exists("JMdict.xml"):
            print("[!] Legacy 'JMdict.xml' (bilingual) detected but no longer used.")
        download_file(JMDICT_URL, JMDICT_GZ)
        print("[*] Extracting JMdict_e GZ archive...")
        with gzip.open(JMDICT_GZ, 'rb') as f_in:
            with open(JMDICT_RAW, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        os.remove(JMDICT_GZ)
        sanitize_jmdict()

    # Phase 2: Kanji Character Meta-Resource Processing
    for filename, url in RESOURCES.items():
        if os.path.exists(filename):
            print(f"[+] Asset '{filename}' verified locally.")
            continue
        actual_dest = filename + ".gz" if "gz" in url else filename
        download_file(url, actual_dest)
        if actual_dest.endswith(".gz"):
            handle_gzip(actual_dest)

    # Phase 3: Unihan
    fetch_unihan()

    print("\n[+] All core lexical, etymological, and radical assets mapped completely to the local environment.")


if __name__ == "__main__":
    main()

