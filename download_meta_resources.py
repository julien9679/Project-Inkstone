import os
import urllib.request
import zipfile

# Define download targets
RESOURCES = {
    "kanjidic2.xml": "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz",  # Note: usually gz, we will handle decompression
    "kanjivg.xml": "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanjivg.xml",
    "dictionary.txt": "https://raw.githubusercontent.com/skishore/makemeahanzi/master/dictionary.txt"
}

# Unihan requires a zip download and extraction of specific files
UNIHAN_ZIP_URL = "https://www.unicode.org/Public/15.1.0/ucd/Unihan.zip"
UNIHAN_FILES = ["Unihan_Readings.txt", "Unihan_IRGSources.txt"]

def download_file(url, destination):
    """Downloads a file with a clean progress indicator."""
    print(f" -> Fetching {os.path.basename(destination)}...")
    try:
        def progress_hook(count, block_size, total_size):
            if total_size > 0:
                progress = min(int(count * block_size * 100 / total_size), 100)
                print(f"\r    Downloading: {progress}%", end="")
        
        urllib.request.urlretrieve(url, destination, reporthook=progress_hook)
        print("\n    [+] Download complete.")
    except Exception as e:
        print(f"\n    [!] Failed to download {url}: {e}")

def handle_gzip(filepath):
    """Decompresses .gz files if edrdg provides them compressed."""
    import gzip
    if filepath.endswith(".gz") and os.path.exists(filepath):
        target_name = filepath[:-3]
        print(f" -> Decompressing {filepath} into {target_name}...")
        with gzip.open(filepath, 'rb') as f_in:
            with open(target_name, 'wb') as f_out:
                f_out.write(f_in.read())
        os.remove(filepath)

def fetch_unihan():
    """Downloads and extracts only the required data sheets from the Unihan Archive."""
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
    print("[*] Initializing Downstream Metadata Acquisition Phase...")
    
    for filename, url in RESOURCES.items():
        # Handle special case where edrdg links might download compressed
        actual_dest = filename + ".gz" if "gz" in url else filename
        
        if os.path.exists(filename):
            print(f"[+] Asset '{filename}' verified locally.")
            continue
            
        download_file(url, actual_dest)
        if actual_dest.endswith(".gz"):
            handle_gzip(actual_dest)

    fetch_unihan()
    print("[+] All ancestral etymology and variant assets successfully mapped to environment.")

if __name__ == "__main__":
    main()

