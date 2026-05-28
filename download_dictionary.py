import urllib.request
import gzip
import shutil
import re
import os

URL = "https://www.edrdg.org/pub/Nihongo/JMdict_b.gz"
GZ_FILE = "JMdict_b.gz"
RAW_XML = "JMdict_raw.xml"
CLEAN_XML = "JMdict.xml"

def download_file():
    print(f"[*] Downloading {URL}...")
    req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as response, open(GZ_FILE, "wb") as out_file:
        out_file.write(response.read())

def extract_gz():
    print("[*] Extracting GZ archive...")
    with gzip.open(GZ_FILE, 'rb') as f_in:
        with open(RAW_XML, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)

def sanitize_entities():
    print("[*] Sanitizing custom XML entities for safe native parsing...")
    # Matches custom dictionary tags like &n; or &adj-no; but preserves standard XML syntax
    entity_regex = re.compile(r'&(?!amp;|lt;|gt;|quot;|apos;)[a-zA-Z0-9_\-]+;')
    
    with open(RAW_XML, 'r', encoding='utf-8') as f_in:
        with open(CLEAN_XML, 'w', encoding='utf-8') as f_out:
            for line in f_in:
                f_out.write(entity_regex.sub('', line))
                
    # Clean up intermediate heavy files
    if os.path.exists(GZ_FILE): os.remove(GZ_FILE)
    if os.path.exists(RAW_XML): os.remove(RAW_XML)
    print(f"[+] Success! Clean, parseable dictionary saved to: {CLEAN_XML}")

if __name__ == "__main__":
    download_file()
    extract_gz()
    sanitize_entities()

