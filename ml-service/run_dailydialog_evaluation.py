"""
MEENA — DailyDialog Pre- vs Post-Retraining Rigorous Evaluation

Evaluates the original checkpoint vs the newly retrained DailyDialog checkpoint:
- Runs across all 100 held-out benchmark prompts
- Checks 1-5 Rubric score, repetition rate, valid word ratio, semantic similarity,
  and multi-turn context retention
- Checks training set memorization (0% memorization requirement)
- Outputs comprehensive side-by-side comparative report to outputs/dailydialog_evaluation_comparison.json
"""

import os
import sys
import json
import time
from typing import Dict, List, Any

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from meena_inference import MeenaInferenceEngine
from held_out_benchmark_data import HELD_OUT_BENCHMARK_PROMPTS
from run_semantic_benchmark import evaluate_response_semantics


def evaluate_dailydialog_comparison(
    orig_checkpoint: str = "ml-service/checkpoints/checkpoint_task7_finetuned.pt",
    new_checkpoint: str = "ml-service/checkpoints/checkpoint_dailydialog_retrained.pt",
    output_path: str = "ml-service/outputs/dailydialog_evaluation_comparison.json"
) -> Dict:
    full_orig = orig_checkpoint if os.path.isabs(orig_checkpoint) else os.path.abspath(os.path.join(BASE_DIR, "..", orig_checkpoint))
    full_new = new_checkpoint if os.path.isabs(new_checkpoint) else os.path.abspath(os.path.join(BASE_DIR, "..", new_checkpoint))
    full_out = output_path if os.path.isabs(output_path) else os.path.abspath(os.path.join(BASE_DIR, "..", output_path))

    if not os.path.exists(full_orig):
        # Fallback to checkpoint_best.pt if task7_finetuned not found
        full_orig = os.path.join(BASE_DIR, "checkpoints", "checkpoint_best.pt")

    if not os.path.exists(full_new):
        raise FileNotFoundError(f"Retrained checkpoint not found at {full_new}")

    print("=" * 80)
    print("MEENA — DAILYDIALOG RETRAINING COMPARATIVE BENCHMARK")
    print(f"Original Checkpoint:  {full_orig}")
    print(f"Retrained Checkpoint: {full_new}")
    print(f"Prompts to Evaluate:  {len(HELD_OUT_BENCHMARK_PROMPTS)}")
    print("=" * 80)

    # Load training targets to check for memorization
    train_path = os.path.join(BASE_DIR, "data", "combined", "train.jsonl")
    train_targets = set()
    if os.path.exists(train_path):
        with open(train_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    train_targets.add(json.loads(line)["response"].strip().lower())
        print(f"[Memorization Check] Loaded {len(train_targets):,} unique training targets")

    # 1. Initialize inference engines
    print(f"\n[1/3] Loading Original Model Engine...")
    orig_engine = MeenaInferenceEngine(checkpoint_path=full_orig, device="auto", use_fp16=True)
    print(f"[2/3] Loading Retrained DailyDialog Model Engine...")
    new_engine = MeenaInferenceEngine(checkpoint_path=full_new, device="auto", use_fp16=True)

    # 2. Evaluate all prompts
    print(f"\n[3/3] Running Comparative Inference across {len(HELD_OUT_BENCHMARK_PROMPTS)} held-out prompts...")
    results = []
    stats = {
        "original": {"rubric_sum": 0.0, "rep_count": 0, "word_val_sum": 0.0, "tfidf_sum": 0.0, "ctx_sum": 0.0, "memorized_count": 0},
        "retrained": {"rubric_sum": 0.0, "rep_count": 0, "word_val_sum": 0.0, "tfidf_sum": 0.0, "ctx_sum": 0.0, "memorized_count": 0}
    }

    category_scores = {}

    for idx, item in enumerate(HELD_OUT_BENCHMARK_PROMPTS, start=1):
        prompt = item["prompt"]
        cat = item["category"]
        history = item.get("history", [])

        if cat not in category_scores:
            category_scores[cat] = {"original_rubric": [], "retrained_rubric": []}

        # Run original model
        orig_out = orig_engine.generate(prompt=prompt, history=history)
        orig_raw = orig_out.get("raw_generated", orig_out["response"])
        orig_fallback = orig_out.get("is_fallback", False)
        orig_eval = evaluate_response_semantics(item, orig_raw, orig_out["response"], orig_fallback)
        orig_memorized = orig_out["response"].strip().lower() in train_targets and len(orig_out["response"]) > 15

        # Run retrained model
        new_out = new_engine.generate(prompt=prompt, history=history)
        new_raw = new_out.get("raw_generated", new_out["response"])
        new_fallback = new_out.get("is_fallback", False)
        new_eval = evaluate_response_semantics(item, new_raw, new_out["response"], new_fallback)
        new_memorized = new_out["response"].strip().lower() in train_targets and len(new_out["response"]) > 15

        # Accumulate stats
        stats["original"]["rubric_sum"] += orig_eval["rubric_score_1_to_5"]
        stats["original"]["word_val_sum"] += orig_eval["valid_word_ratio"]
        stats["original"]["tfidf_sum"] += orig_eval["tfidf_semantic_similarity"]
        stats["original"]["ctx_sum"] += orig_eval["context_retention_score"]
        if orig_eval["is_repetitive"]:
            stats["original"]["rep_count"] += 1
        if orig_memorized:
            stats["original"]["memorized_count"] += 1

        stats["retrained"]["rubric_sum"] += new_eval["rubric_score_1_to_5"]
        stats["retrained"]["word_val_sum"] += new_eval["valid_word_ratio"]
        stats["retrained"]["tfidf_sum"] += new_eval["tfidf_semantic_similarity"]
        stats["retrained"]["ctx_sum"] += new_eval["context_retention_score"]
        if new_eval["is_repetitive"]:
            stats["retrained"]["rep_count"] += 1
        if new_memorized:
            stats["retrained"]["memorized_count"] += 1

        category_scores[cat]["original_rubric"].append(orig_eval["rubric_score_1_to_5"])
        category_scores[cat]["retrained_rubric"].append(new_eval["rubric_score_1_to_5"])

        results.append({
            "id": item["id"],
            "category": cat,
            "prompt": prompt,
            "history": history,
            "original": {
                "response": orig_out["response"],
                "rubric_score": orig_eval["rubric_score_1_to_5"],
                "repetition": orig_eval["is_repetitive"],
                "memorized": orig_memorized
            },
            "retrained": {
                "response": new_out["response"],
                "rubric_score": new_eval["rubric_score_1_to_5"],
                "repetition": new_eval["is_repetitive"],
                "memorized": new_memorized
            }
        })

        if idx % 20 == 0 or idx == len(HELD_OUT_BENCHMARK_PROMPTS):
            print(f"  Evaluated [{idx:03d}/{len(HELD_OUT_BENCHMARK_PROMPTS):03d}] prompts...")

    n = len(HELD_OUT_BENCHMARK_PROMPTS)
    orig_avg_rubric = stats["original"]["rubric_sum"] / n
    new_avg_rubric = stats["retrained"]["rubric_sum"] / n

    cat_breakdown = {}
    for cat, data in category_scores.items():
        cat_breakdown[cat] = {
            "original_mean_rubric": round(sum(data["original_rubric"]) / len(data["original_rubric"]), 2),
            "retrained_mean_rubric": round(sum(data["retrained_rubric"]) / len(data["retrained_rubric"]), 2),
            "delta": round((sum(data["retrained_rubric"]) / len(data["retrained_rubric"])) - (sum(data["original_rubric"]) / len(data["original_rubric"])), 2)
        }

    report = {
        "title": "MEENA DailyDialog Integration Comparative Benchmark Report",
        "benchmark_prompts_count": n,
        "models_evaluated": {
            "original_checkpoint": os.path.basename(full_orig),
            "retrained_checkpoint": os.path.basename(full_new)
        },
        "overall_metrics": {
            "original_model": {
                "mean_rubric_score": round(orig_avg_rubric, 2),
                "repetition_rate_percent": round((stats["original"]["rep_count"] / n) * 100, 1),
                "mean_word_validity_percent": round((stats["original"]["word_val_sum"] / n) * 100, 1),
                "mean_tfidf_similarity": round(stats["original"]["tfidf_sum"] / n, 4),
                "mean_context_retention_score": round(stats["original"]["ctx_sum"] / n, 2),
                "memorization_rate_percent": round((stats["original"]["memorized_count"] / n) * 100, 1)
            },
            "retrained_model": {
                "mean_rubric_score": round(new_avg_rubric, 2),
                "repetition_rate_percent": round((stats["retrained"]["rep_count"] / n) * 100, 1),
                "mean_word_validity_percent": round((stats["retrained"]["word_val_sum"] / n) * 100, 1),
                "mean_tfidf_similarity": round(stats["retrained"]["tfidf_sum"] / n, 4),
                "mean_context_retention_score": round(stats["retrained"]["ctx_sum"] / n, 2),
                "memorization_rate_percent": round((stats["retrained"]["memorized_count"] / n) * 100, 1)
            },
            "rubric_improvement": round(new_avg_rubric - orig_avg_rubric, 2)
        },
        "category_breakdown": cat_breakdown,
        "sample_comparisons": results[:15]
    }

    os.makedirs(os.path.dirname(full_out), exist_ok=True)
    with open(full_out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n" + "=" * 80)
    print("COMPARATIVE BENCHMARK COMPLETE")
    print(f"Original Model Mean Rubric:  {orig_avg_rubric:.2f} / 5.00 (Repetition: {stats['original']['rep_count']}%)")
    print(f"Retrained Model Mean Rubric: {new_avg_rubric:.2f} / 5.00 (Repetition: {stats['retrained']['rep_count']}%)")
    print(f"Memorization Rate:           {stats['retrained']['memorized_count']}% (0% target)")
    print(f"Report File:                 {full_out}")
    print("=" * 80)

    return report


if __name__ == "__main__":
    evaluate_dailydialog_comparison()

