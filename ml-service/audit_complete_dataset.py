"""
MEENA — Comprehensive Evidence-Based Dataset Audit Script
Computes exact statistics, language distributions, token counts with MEENA's tokenizer,
conversation lengths, uniqueness, and cross-split leakage across all datasets.
"""

import os
import sys
import gzip
import json
import re
from collections import Counter, defaultdict

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from data_pipeline.tokenizer import MeenaTokenizer
from data_pipeline.config import DataPipelineConfig

def load_tokenizer():
    tok_dir = os.path.join(BASE_DIR, "data", "tokenizer")
    cfg = DataPipelineConfig(base_dir=BASE_DIR)
    return MeenaTokenizer.load(tok_dir, cfg)

def detect_language(text):
    """Detects primary language or linguistic markers in text."""
    t_lower = text.lower()
    
    # French markers
    french_words = {"bonjour", "comment", "allez-vous", "merci", "avec", "plaisir", "français", "journée", "très", "bien", "aujourd'hui", "nous", "vous", "est", "une", "des", "dans", "pour"}
    french_matches = sum(1 for w in re.findall(r'\b\w+\b', t_lower) if w in french_words)
    
    # Spanish markers
    spanish_words = {"hola", "cómo", "estás", "gracias", "buenos", "días", "español", "amigo", "muy", "bien", "qué", "para", "por", "favor", "con", "una", "los", "las", "está", "práctica"}
    spanish_matches = sum(1 for w in re.findall(r'\b\w+\b', t_lower) if w in spanish_words)
    
    # German markers
    german_words = {"guten", "tag", "wie", "geht", "danke", "deutsch", "sehr", "gut", "ich", "bin", "und", "bitte", "nicht", "das", "ist", "ein", "eine"}
    german_matches = sum(1 for w in re.findall(r'\b\w+\b', t_lower) if w in german_words)
    
    # Hindi markers (Latin or Devanagari)
    hindi_words = {"namaste", "aap", "kaise", "hain", "dhanyavaad", "theek", "shukriya", "haan", "nahin", "kya", "mera", "naam"}
    has_devanagari = bool(re.search(r'[\u0900-\u097F]', text))
    hindi_matches = sum(1 for w in re.findall(r'\b\w+\b', t_lower) if w in hindi_words) or (5 if has_devanagari else 0)
    
    words = len(re.findall(r'\b\w+\b', t_lower))
    if words == 0:
        return "Unknown"
        
    scores = {
        "French": french_matches / max(words, 1),
        "Spanish": spanish_matches / max(words, 1),
        "German": german_matches / max(words, 1),
        "Hindi": hindi_matches / max(words, 1)
    }
    
    best_lang, best_score = max(scores.items(), key=lambda x: x[1])
    if best_score >= 0.15:
        return best_lang
    return "English"

def audit_jsonl_file(fpath, tokenizer):
    records = []
    with open(fpath, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, start=1):
            line_str = line.strip()
            if not line_str:
                continue
            try:
                item = json.loads(line_str)
                records.append((idx, item))
            except Exception as e:
                print(f"Error parsing line {idx} in {fpath}: {e}")
                
    total_records = len(records)
    conversations = defaultdict(list)
    contexts = []
    responses = []
    
    total_tokens_context = 0
    total_tokens_response = 0
    total_words_response = 0
    total_words_context = 0
    
    lang_counter = Counter()
    lang_samples = defaultdict(list)
    
    empty_records = 0
    invalid_records = 0
    
    for idx, r in records:
        ctx = r.get("context", "")
        resp = r.get("response", "")
        cid = r.get("conversation_id", f"unknown_{idx}")
        
        if not ctx and not resp:
            empty_records += 1
            continue
        if not ctx or not resp:
            invalid_records += 1
            
        contexts.append(ctx)
        responses.append(resp)
        conversations[cid].append((ctx, resp))
        
        # Token counts
        ctx_ids = tokenizer.encode(ctx, add_special_tokens=False)
        resp_ids = tokenizer.encode(resp, add_special_tokens=False)
        total_tokens_context += len(ctx_ids)
        total_tokens_response += len(resp_ids)
        
        ctx_words = len(ctx.split())
        resp_words = len(resp.split())
        total_words_context += ctx_words
        total_words_response += resp_words
        
        # Language
        l_ctx = detect_language(ctx)
        l_resp = detect_language(resp)
        lang = l_resp if l_resp != "English" else l_ctx
        lang_counter[lang] += 1
        if len(lang_samples[lang]) < 3:
            lang_samples[lang].append((ctx[:80], resp[:80]))

    conv_lengths = [len(turns) for turns in conversations.values()]
    avg_conv_len = sum(conv_lengths) / max(len(conv_lengths), 1)
    min_conv_len = min(conv_lengths) if conv_lengths else 0
    max_conv_len = max(conv_lengths) if conv_lengths else 0
    
    unique_ctx = len(set(contexts))
    unique_resp = len(set(responses))
    duplicate_records = total_records - len(set(zip(contexts, responses)))

    return {
        "file_path": fpath,
        "file_size_bytes": os.path.getsize(fpath),
        "total_records": total_records,
        "total_conversations": len(conversations),
        "unique_contexts": unique_ctx,
        "unique_responses": unique_resp,
        "duplicate_records": duplicate_records,
        "empty_records": empty_records,
        "invalid_records": invalid_records,
        "avg_conv_length_turns": round(avg_conv_len, 2),
        "min_conv_length_turns": min_conv_len,
        "max_conv_length_turns": max_conv_len,
        "avg_context_words": round(total_words_context / max(total_records, 1), 2),
        "avg_response_words": round(total_words_response / max(total_records, 1), 2),
        "total_context_tokens": total_tokens_context,
        "total_response_tokens": total_tokens_response,
        "total_tokens": total_tokens_context + total_tokens_response,
        "language_distribution": {k: {"count": v, "pct": round(v / max(total_records, 1) * 100, 2)} for k, v in lang_counter.items()},
        "language_samples": dict(lang_samples),
        "contexts_set": set(contexts),
        "responses_set": set(responses),
        "conversation_ids": set(conversations.keys())
    }

def run_full_audit():
    print("=" * 80)
    print("EXECUTING COMPREHENSIVE MEENA DATASET AUDIT")
    print("=" * 80)
    
    tokenizer = load_tokenizer()
    print(f"Loaded Tokenizer: {tokenizer.get_vocab_size()} vocabulary tokens.\n")
    
    files_to_audit = [
        # Pretraining (OASST1 subset)
        ("pretraining_train", os.path.join(BASE_DIR, "data", "pretraining", "train.jsonl")),
        ("pretraining_val", os.path.join(BASE_DIR, "data", "pretraining", "val.jsonl")),
        ("pretraining_test", os.path.join(BASE_DIR, "data", "pretraining", "test.jsonl")),
        # Curated dialogues (Processed)
        ("curated_train", os.path.join(BASE_DIR, "data", "processed", "train.jsonl")),
        ("curated_val", os.path.join(BASE_DIR, "data", "processed", "val.jsonl")),
        ("curated_test", os.path.join(BASE_DIR, "data", "processed", "test.jsonl")),
    ]
    
    results = {}
    for tag, fpath in files_to_audit:
        print(f"Auditing [{tag}] -> {fpath}...")
        results[tag] = audit_jsonl_file(fpath, tokenizer)
        r = results[tag]
        print(f"  Turns: {r['total_records']:,} | Convs: {r['total_conversations']:,} | Tokens: {r['total_tokens']:,} | Words/Resp: {r['avg_response_words']}")
        print(f"  Languages: {r['language_distribution']}\n")

    # Cross-split leakage checks
    print("=" * 80)
    print("LEAKAGE ANALYSIS")
    print("=" * 80)
    
    # 1. Pretraining internal leakage
    p_train_c = results["pretraining_train"]["conversation_ids"]
    p_val_c = results["pretraining_val"]["conversation_ids"]
    p_test_c = results["pretraining_test"]["conversation_ids"]
    
    p_val_leak = len(p_val_c.intersection(p_train_c))
    p_test_leak = len(p_test_c.intersection(p_train_c))
    print(f"Pretraining Conv-ID Leakage: Val in Train = {p_val_leak}, Test in Train = {p_test_leak}")
    
    p_train_r = results["pretraining_train"]["responses_set"]
    p_val_r = results["pretraining_val"]["responses_set"]
    p_test_r = results["pretraining_test"]["responses_set"]
    p_val_r_leak = len(p_val_r.intersection(p_train_r))
    p_test_r_leak = len(p_test_r.intersection(p_train_r))
    print(f"Pretraining Target Response Leakage: Val in Train = {p_val_r_leak}, Test in Train = {p_test_r_leak}")
    
    # 2. Curated internal leakage
    c_train_c = results["curated_train"]["conversation_ids"]
    c_val_c = results["curated_val"]["conversation_ids"]
    c_test_c = results["curated_test"]["conversation_ids"]
    c_val_leak = len(c_val_c.intersection(c_train_c))
    c_test_leak = len(c_test_c.intersection(c_train_c))
    print(f"Curated Conv-ID Leakage: Val in Train = {c_val_leak}, Test in Train = {c_test_leak}")

    c_train_r = results["curated_train"]["responses_set"]
    c_val_r = results["curated_val"]["responses_set"]
    c_test_r = results["curated_test"]["responses_set"]
    c_val_r_leak = len(c_val_r.intersection(c_train_r))
    c_test_r_leak = len(c_test_r.intersection(c_train_r))
    print(f"Curated Target Response Leakage: Val in Train = {c_val_r_leak}, Test in Train = {c_test_r_leak}")

    # 3. Held-out benchmark leakage
    from held_out_benchmark_data import HELD_OUT_BENCHMARK_PROMPTS
    held_out_prompts = [item["prompt"] for item in HELD_OUT_BENCHMARK_PROMPTS]
    
    overlap_with_pretrain = sum(1 for p in held_out_prompts if p in results["pretraining_train"]["contexts_set"])
    overlap_with_curated = sum(1 for p in held_out_prompts if p in results["curated_train"]["contexts_set"])
    print(f"Held-Out Benchmark (100 prompts) overlap with Pretrain: {overlap_with_pretrain} / 100")
    print(f"Held-Out Benchmark (100 prompts) overlap with Curated:  {overlap_with_curated} / 100")

    # Clean non-serializable sets for output
    export_results = {}
    for tag, r in results.items():
        copy_r = dict(r)
        copy_r.pop("contexts_set")
        copy_r.pop("responses_set")
        copy_r.pop("conversation_ids")
        export_results[tag] = copy_r
        
    audit_summary = {
        "file_count": len(files_to_audit),
        "pretraining": {
            "train": export_results["pretraining_train"],
            "val": export_results["pretraining_val"],
            "test": export_results["pretraining_test"],
            "leakage": {
                "val_conv_id_leakage": p_val_leak,
                "test_conv_id_leakage": p_test_leak,
                "val_response_leakage": p_val_r_leak,
                "test_response_leakage": p_test_r_leak
            }
        },
        "curated": {
            "train": export_results["curated_train"],
            "val": export_results["curated_val"],
            "test": export_results["curated_test"],
            "leakage": {
                "val_conv_id_leakage": c_val_leak,
                "test_conv_id_leakage": c_test_leak,
                "val_response_leakage": c_val_r_leak,
                "test_response_leakage": c_test_r_leak
            }
        },
        "combined_stats": {
            "total_turns": sum(export_results[k]["total_records"] for k in export_results),
            "total_tokens": sum(export_results[k]["total_tokens"] for k in export_results),
            "total_conversations": sum(export_results[k]["total_conversations"] for k in export_results)
        },
        "held_out_benchmark": {
            "total_prompts": len(held_out_prompts),
            "overlap_with_pretraining_train": overlap_with_pretrain,
            "overlap_with_curated_train": overlap_with_curated
        }
    }
    
    out_json = os.path.join(BASE_DIR, "data", "complete_dataset_audit_manifest.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2, ensure_ascii=False)
        
    print(f"\nAudit complete. Manifest saved to {out_json}")

if __name__ == "__main__":
    run_full_audit()

