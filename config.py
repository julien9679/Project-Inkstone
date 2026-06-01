# config.py
import os
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

# --- Hardware & Model Parameters ---
MODEL_ID = "google/gemma-4-e2b-it"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# --- Centralized Project Inkstone Asset Map ---
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
FINAL_RUNTIME_DICTIONARY = os.path.join(DATA_DIR, "final_runtime_dictionary.json")
CROSS_REFERENCE_MAP = os.path.join(DATA_DIR, "jukugo_map.json")
RUNTIME_INDEX_VECTOR = os.path.join(DATA_DIR, "runtime_index.pt")


def initialize_environment():
    """
    Spins up the tokenizers and allocates the causal LLM onto the local CUDA VRAM pool.
    Utilizes 4-bit NormalFloat (NF4) quantization to fit comfortably within 12GB restrictions.
    """
    print(f"[*] Initializing local hardware environment on device: {DEVICE}...")
    print(f"[*] Ingesting base model architecture: {MODEL_ID}")
    
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
        bnb_4bit_use_double_quant=True
    )
    
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_ID,
        quantization_config=bnb_config,
        device_map="auto"
    )
    model.eval()
    
    return tokenizer, model, DEVICE

