# config.py
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

# Upgraded straight to the agile Gemma 4 E2B target
MODEL_ID = "google/gemma-4-e2b-it"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

def initialize_environment():
    print(f"[*] Initializing tokenizers and hardware layout on {DEVICE}...")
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

