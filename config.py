# config.py
import os
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

# --- Hardware & Model ---
MODEL_ID = "google/gemma-4-e2b-it"
DEVICE   = "cuda" if torch.cuda.is_available() else "cpu"

# --- Inference Tuning ---
# Bump TEMPERATURE from 0.1 if you want more expressive prose;
# 0.35 is a reasonable starting point for the current model.
TEMPERATURE    = 0.35
TOP_P          = 0.9
MAX_NEW_TOKENS = 1200   # per inference pass; dual-profile runs consume 2×

# --- Centralized Asset Map ---
DATA_DIR                 = os.path.dirname(os.path.abspath(__file__))
FINAL_RUNTIME_DICTIONARY = os.path.join(DATA_DIR, "final_runtime_dictionary.json")
COMPOUND_MAP             = os.path.join(DATA_DIR, "compound_map.json")
RUNTIME_INDEX_VECTOR     = os.path.join(DATA_DIR, "runtime_index.pt")


def initialize_environment():
    """
    Loads the tokenizer and quantized causal LLM onto the local CUDA pool.
    4-bit NF4 quantization keeps the model comfortably within 12 GB VRAM.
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
        device_map={"": 0}   # single-GPU: place everything directly on device 0,
                             # bypassing the auto-mapper's conservative multi-device logic
    )
    model.eval()

    return tokenizer, model, DEVICE

