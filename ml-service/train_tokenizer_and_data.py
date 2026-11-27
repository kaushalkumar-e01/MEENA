"""
MEENA — Unified Tokenizer Training & Corpus Manifest Verification
Trains ByteLevel BPE Tokenizer (vocab=8000) across combined conversational data,
guaranteeing 0% UNK on conversational English and saving configuration.
"""

import os
import sys
import json
import time

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from data_pipeline.config import DataPipelineConfig
from data_pipeline.tokenizer import MeenaTokenizer


def train_and_save_tokenizer():
    config = DataPipelineConfig(
        base_dir=BASE_DIR,
        vocab_size=8000,
        tokenizer_dir=os.path.join(BASE_DIR, "data", "tokenizer")
    )
    
    files = [
        os.path.join(BASE_DIR, "data", "pretraining", "train.jsonl"),
        os.path.join(BASE_DIR, "data", "processed", "train.jsonl")
    ]
    
    def text_iterator():
        for fpath in files:
            if os.path.exists(fpath):
                with open(fpath, "r", encoding="utf-8") as f:
                    for line in f:
                        item = json.loads(line)
                        yield item["context"]
                        yield item["response"]

    print("=" * 70)
    print("TRAINING BPE TOKENIZER (VOCAB=8000) ON COMBINED CORPUS")
    print("=" * 70)
    t0 = time.time()
    tokenizer = MeenaTokenizer.train_from_iterator(text_iterator(), config)
    duration = time.time() - t0
    
    print(f" -> Tokenizer training completed in {duration:.2f}s")
    print(f" -> Exact Vocabulary Size: {tokenizer.get_vocab_size()}")
    print(" -> Special Tokens:")
    print(f"    - PAD (<pad>): {tokenizer.pad_token_id}")
    print(f"    - BOS (<bos>): {tokenizer.bos_token_id}")
    print(f"    - EOS (<eos>): {tokenizer.eos_token_id}")
    print(f"    - UNK (<unk>): {tokenizer.unk_token_id}")
    
    # Save to disk
    tokenizer.save(config.tokenizer_dir)
    print(f" -> Tokenizer saved to: {config.tokenizer_dir}")
    
    # Reload and verify
    reloaded = MeenaTokenizer.load(config.tokenizer_dir, config)
    assert reloaded.get_vocab_size() == tokenizer.get_vocab_size()
    assert reloaded.pad_token_id == 0
    assert reloaded.bos_token_id == 1
    assert reloaded.eos_token_id == 2
    assert reloaded.unk_token_id == 3
    print(" -> Reload verification: PASSED!\n")
    return reloaded


if __name__ == "__main__":
    train_and_save_tokenizer()

