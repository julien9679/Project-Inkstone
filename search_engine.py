import json
import os
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel

# 1. Configuration & Model Setup
MODEL_ID = "intfloat/multilingual-e5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# REQUIRED: We must load the encoder to transform live user queries into vectors
print(f"Loading embedding model '{MODEL_ID}' onto {DEVICE}...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModel.from_pretrained(MODEL_ID).to(DEVICE)
model.eval()

# Blazing fast binary flash load - takes milliseconds
print("Loading compiled vector index...")
index_data = torch.load("kanji_index.pt", map_location=DEVICE)

# Extract components from the binary package
vector_matrix = index_data["vector_matrix"].to(DEVICE)
kanji_metadata = index_data["metadata"]  # This replaces the raw json array entirely

# 2. Helper Pooling Function
def mean_pooling(model_output, attention_mask):
    token_embeddings = model_output[0]
    input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
    return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)

# 3. Hybrid Search Function
def hybrid_search(query: str, top_k: int = 3):
    """
    Checks for an exact Kanji match first against metadata. 
    If none is found, performs a local semantic vector search.
    """
    query = query.strip()
    
    # --- Layer 1: Exact Character Match ---
    if len(query) == 1:
        for entry in kanji_metadata:
            if entry["kanji"] == query:
                return [(entry, 1.0, "Exact Match Layer")]

    # --- Layer 2: Vector Semantic Search ---
    # Convert live string query into an E5 query vector
    prefixed_query = f"query: {query}"
    encoded = tokenizer([prefixed_query], padding=True, truncation=True, return_tensors="pt").to(DEVICE)
    with torch.no_grad():
        output = model(**encoded)
    query_vector = mean_pooling(output, encoded["attention_mask"])
    query_vector = F.normalize(query_vector, p=2, dim=1)
    
    # Run the matrix dot product against the compiled index matrix
    similarities = torch.matmul(vector_matrix, query_vector.T).squeeze(1)
    
    # Sort out the top matches
    top_scores, top_indices = torch.topk(similarities, k=top_k)
    
    results = []
    for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
        results.append((kanji_metadata[idx], score, "Vector Layer"))
        
    return results

# 4. Interactive Test Loop
if __name__ == "__main__":
    print("\nSearch Engine Ready! Type 'exit' to quit.")
    while True:
        user_query = input("\nAsk anything (e.g., '明', 'Go-on: え', 'readings for bone'): ")
        if user_query.lower() == 'exit':
            break
            
        search_results = hybrid_search(user_query)
        
        print("\n--- RETRIEVED CONTEXT ---")
        for match, score, layer in search_results:
            print(f"[{layer} | Confidence: {score:.4f}]")
            print(match["rag_payload"])
            print("-" * 30)

