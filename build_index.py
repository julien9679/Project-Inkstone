# build_index.py
import json
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel

MODEL_ID = "intfloat/multilingual-e5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def mean_pooling(model_output, attention_mask):
    token_embeddings = model_output[0]
    input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)

def get_embedding(text: str, tokenizer, model):
    # E5 models are trained to expect the 'passage: ' instruction prefix for indexed blocks
    payload = f"passage: {text}"
    encoded = tokenizer(payload, padding=True, truncation=True, return_tensors='pt').to(DEVICE)
    with torch.no_grad():
        outputs = model(**encoded)
    vector = mean_pooling(outputs, encoded['attention_mask'])
    return F.normalize(vector, p=2, dim=1)

def main():
    print("Loading raw data from kanji_dictionary.json...")
    with open("kanji_dictionary.json", "r", encoding="utf-8") as f:
        kanji_data = json.load(f)

    print(f"Loading encoder '{MODEL_ID}' onto {DEVICE}...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModel.from_pretrained(MODEL_ID).to(DEVICE)
    model.eval()

    print(f"Encoding {len(kanji_data)} Kanji records using pre-built RAG payloads...")
    vectors = []
    
    for i, entry in enumerate(kanji_data):
        if not isinstance(entry, dict) or "kanji" not in entry:
            continue
            
        text_to_encode = entry.get("rag_payload")
        
        # --- ENRICHED FALLBACK SAFETY NET: Align with the nested schema layout ---
        if not text_to_encode:
            kanji = entry.get("kanji", "Unknown")
            
            # Capture core meanings
            meanings_raw = entry.get("meanings", [])
            meanings_str = ", ".join(meanings_raw) if isinstance(meanings_raw, list) else str(meanings_raw)
            
            # Unpack readings safely
            readings = entry.get("readings", {}) or {}
            on_classified = readings.get("on_yomi_classified", {}) or {}
            kun_readings = readings.get("kun_yomi", []) or []
            
            go_on = on_classified.get("go_on") or "None documented"
            kan_on = on_classified.get("kan_on") or "None documented"
            to_on = on_classified.get("to_on") or "None documented"
            kun_str = ", ".join(kun_readings) if isinstance(kun_readings, list) else str(kun_readings)
            
            # Gather structural parts
            components = entry.get("components", []) or []
            comp_defs = entry.get("component_definitions", {}) or {}
            comp_str = ", ".join([f"{c} ({comp_defs.get(c, 'component')})" for c in components]) if components else "None"
            
            # Incorporate deep historical primitives
            etym = entry.get("historical_etymology", {}) or {}
            classification = etym.get("classification", "Unknown")
            hist_glyph = etym.get("historical_glyph", kanji)
            trad_rad = etym.get("traditional_radical", "Unknown")
            
            # Generate highly descriptive, dense text representation for vector indexing
            text_to_encode = (
                f"Kanji character: {kanji}\n"
                f"Core Meanings: {meanings_str}\n"
                f"Sino-Japanese Phonology (On'yomi):\n"
                f"- Go-on (Wu reading): {go_on}\n"
                f"- Kan-on (Han reading): {kan_on}\n"
                f"- Tō-on (Tang reading): {to_on}\n"
                f"Native Japanese Vocabulary (Kun'yomi):\n"
                f"- Readings: {kun_str}\n"
                f"Modern Component Layout: {comp_str}\n"
                f"Etymological Profile: {classification} Class | Traditional Root Branch: {hist_glyph} (Radical: {trad_rad})"
            )
            entry["rag_payload"] = text_to_encode

        # Pass the unified text layout directly into the vector space encoder
        vec = get_embedding(text_to_encode, tokenizer, model)
        vectors.append(vec)
        
        if (i + 1) % 500 == 0 or (i + 1) == len(kanji_data):
            print(f" -> Processed {i + 1}/{len(kanji_data)} records")

    # Combine individual vectors into a single matrix
    vector_matrix = torch.cat(vectors, dim=0)

    # Package the matrix and metadata cleanly together
    index_payload = {
        "vector_matrix": vector_matrix.cpu(), 
        "metadata": kanji_data
    }

    print("Saving binary index to 'kanji_index.pt'...")
    torch.save(index_payload, "kanji_index.pt")
    print("Success! Offline compilation complete. Vector space reflects both On'yomi and Kun'yomi partitions.")

if __name__ == "__main__":
    main()

