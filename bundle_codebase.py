#!/usr/bin/env python3
# bundle_codebase.py
import os

# Precise tracking list of your decoupled files
files_to_bundle = [
    "instructions.txt",
    "config.py",
    "prompts.py",
    "data_engine.py",
    "context_builder.py",
    "search_engine.py",
    "lexicon_parsers.py",
    "enrich_dictionary.py",
    "init_master.py",
    "build_assets.py",
    "build_index.py",
    "tutor_system_hf.py",
    "korean_utils.py",
    "overrides.py",
    "session.py"
]

output_file = "project_inkstone_context.txt"

def main():
    print(f"[*] Compiling Project Inkstone architecture into a unified context block...")
    
    with open(output_file, "w", encoding="utf-8") as out:
        out.write(
            "THE FOLLOWING IS THE COMPLETE CODEBASE FOR PROJECT INKSTONE (ragkanji).\n"
            "THE ARCHITECTURE IS STRICTLY DECOUPLED INTO SINGLE-PURPOSE UTILITIES AND PARSERS.\n"
            "DO NOT MERGE, CONDENSE, OR COALESCE THESE FILES INTO PARENT SCRIPTS.\n"
            "MAINTAIN ALL IMPORTS AND SEPARATIONS EXACTLY AS SHOWN BELOW.\n\n"
        )
        
        # Safely construct markdown code fences dynamically to avoid rendering issues
        md_fence = "`" * 3
        
        for fname in files_to_bundle:
            if os.path.exists(fname):
                out.write(f"=========================================\n")
                out.write(f"FILE: {fname}\n")
                out.write(f"=========================================\n")
                
                lang_tag = "python" if fname.endswith(".py") else ""
                out.write(f"{md_fence}{lang_tag}\n")
                
                with open(fname, "r", encoding="utf-8") as f:
                    out.write(f.read())
                    
                out.write(f"\n{md_fence}\n\n")
            else:
                out.write(f"[!] SYSTEM WARNING: File '{fname}' was expected but not found in the root workspace.\n\n")
                
    print(f"[+] Success! Context text file generated: '{output_file}'")
    print("[*] You can upload this file or copy-paste its text to initialize any new chat session.")

if __name__ == "__main__":
    main()

