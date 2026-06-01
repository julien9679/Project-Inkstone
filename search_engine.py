# query_engine.py
import json
import os
import torch
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel

# --- Configuration ---
MODEL_ID = "intfloat/multilingual-e5-base"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
INDEX_PATH = "runtime_index.pt"
JUKUGO_MAP_PATH = "jukugo_map.json"

class InkstoneQueryEngine:
    def __init__(self):
        if not os.path.exists(INDEX_PATH):
            raise FileNotFoundError(f"[!] Binary index '{INDEX_PATH}' missing. Run build_index.py first.")
        
        print(f"[*] Loading Project Inkstone vector workspace onto device: {DEVICE}...")
        # Load the compiled tensors and metadata structures directly
        payload = torch.load(INDEX_PATH, map_location=DEVICE)
        self.vector_matrix = payload["vector_matrix"].to(DEVICE)
        self.metadata = payload["metadata"]
        
        # Load high-frequency O(1) lookups
        self.jukugo_map = {}
        if os.path.exists(JUKUGO_MAP_PATH):
            with open(JUKUGO_MAP_PATH, "r", encoding="utf-8") as f:
                self.jukugo_map = json.load(f)

        # Initialize the encoder model
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
        self.model = AutoModel.from_pretrained(MODEL_ID).to(DEVICE)
        self.model.eval()
        print("[+] Vector engine online and loaded into memory.")

    def _mean_pooling(self, model_output, attention_mask):
        token_embeddings = model_output[0]
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        return torch.sum(token_embeddings * input_mask_expanded, 1) / torch.clamp(input_mask_expanded.sum(1), min=1e-9)

    def _get_query_embedding(self, text: str):
        # Multilingual-E5 asymmetric requirement: Queries MUST use the 'query: ' prefix
        payload = f"query: {text}"
        encoded = self.tokenizer(payload, padding=True, truncation=True, return_tensors='pt').to(DEVICE)
        with torch.no_grad():
            outputs = self.model(**encoded)
        vector = self._mean_pooling(outputs, encoded['attention_mask'])
        return F.normalize(vector, p=2, dim=1)

    def search(self, query_text: str, top_k: int = 3):
        """
        Executes a dense matrix dot-product to calculate cosine similarity 
        across the entire 8,477 character array.
        """
        # Quick O(1) high-frequency lookup intercept
        direct_hit_level = self.jukugo_map.get(query_text.strip())
        if direct_hit_level:
            print(f"[*] Instant Index Intercept: '{query_text}' identified (Base Level: {direct_hit_level})")

        # Encode query into tensor space
        query_vector = self._get_query_embedding(query_text)
        
        # Since vectors are normalized, matrix multiplication computes Cosine Similarity directly:
        # Cosine Similarity = (A · B) / (||A|| ||B||)
        scores = torch.matmul(query_vector, self.vector_matrix.T).squeeze(0)
        
        # Retrieve the highest-scoring tensor index locations
        top_scores, top_indices = torch.topk(scores, k=top_k)
        
        results = []
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            record = self.metadata[idx]
            results.append({
                "score": score,
                "glyph": record.get("character"),
                "traditional_root": record.get("traditional_root"),
                "is_clone": record.get("is_historical_clone", False),
                "rag_context_chunk": record.get("rag_payload")
            })
        return results


if __name__ == "__main__":
    # Interactive verification terminal execution loop
    engine = InkstoneQueryEngine()
    print("\n--- Project Inkstone RAG Verification Terminal ---")
    print("Enter a character, radical components, or historical etymology keywords to test retrieval.")
    
    while True:
        try:
            user_query = input("\nQuery > ").strip()
            if not user_query:
                continue
            if user_query.lower() in ('exit', 'quit'):
                break
                
            hits = engine.search(user_query, top_k=2)
            
            for rank, hit in enumerate(hits, 1):
                print(f"\n[Rank {rank}] Match Score: {hit['score']:.4f} | Node: {hit['glyph']} (Root: {hit['traditional_root']})")
                print(f"Clone/Variant Flag: {hit['is_clone']}")
                print("-" * 50)
                print(hit['rag_context_chunk'])
                print("-" * 50)
        except KeyboardInterrupt:
            break

