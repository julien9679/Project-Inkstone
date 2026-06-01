import os
import re
import gzip
import shutil
import zipfile
import urllib.request

# --- Target Destinations & Endpoints ---
JMDICT_URL = "https://www.edrdg.org/pub/Nihongo/JMdict_b.gz"
JMDICT_GZ = "JMdict_b.gz"
JMDICT_RAW = "JMdict_raw.xml"
JMDICT_CLEAN = "JMdict.xml"

RESOURCES = {
    "kanjidic2.xml": "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz",
    "kanjivg.xml": "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanjivg.xml",
    "dictionary.txt": "https://raw.githubusercontent.com/skishore/makemeahanzi/master/dictionary.txt"
}

UNIHAN_ZIP_URL = "https://www.unicode.org/Public/15.1.0/ucd/Unihan.zip"
# Added Unihan_Variants.txt to capture cross-regional simplification paths cleanly
UNIHAN_FILES = ["Unihan_Readings.txt", "Unihan_IRGSources.txt", "Unihan_Variants.txt"]


def download_file(url, destination):
    """Downloads a file with a custom User-Agent and a progress indicator."""
    print(f" -> Fetching {os.path.basename(destination)}...")
    try:
        # User-Agent header prevents 403 blocks from EDRDG servers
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
    """Sanitizes custom XML entities out of JMdict for safe native parsing."""
    print("[*] Sanitizing custom XML entities for safe native parsing...")
    if not os.path.exists(JMDICT_RAW):
        print(f"    [!] Missing target file: {JMDICT_RAW}")
        return

    # Strips unique dictionary entities while preserving valid XML structures
    entity_regex = re.compile(r'&(?!amp;|lt;|gt;|quot;|apos;)[a-zA-Z0-9_\-]+;')
    
    with open(JMDICT_RAW, 'r', encoding='utf-8') as f_in:
        with open(JMDICT_CLEAN, 'w', encoding='utf-8') as f_out:
            for line in f_in:
                f_out.write(entity_regex.sub('', line))
                
    if os.path.exists(JMDICT_RAW): 
        os.remove(JMDICT_RAW)
    print(f"    [+] Success! Clean, parseable dictionary saved to: {JMDICT_CLEAN}")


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
    
    # Phase 1: Core Vocabulary Processing (JMdict)
    if os.path.exists(JMDICT_CLEAN):
        print(f"[+] Asset '{JMDICT_CLEAN}' verified locally.")
    else:
        download_file(JMDICT_URL, JMDICT_GZ)
        print("[*] Extracting JMdict GZ archive...")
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

    # Phase 3: Character Variant Map Stream (Unihan)
    fetch_unihan()
    
    print("\n[+] All core lexical, etymological, and radical assets mapped completely to the local environment.")


if __name__ == "__main__":
    main()

