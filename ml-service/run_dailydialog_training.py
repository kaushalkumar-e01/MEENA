"""
MEENA — DailyDialog Integration & Retraining Entrypoint

Retrains the 1-Encoder + 13-Decoder Evolved Transformer on the combined
DailyDialog + MEENA Curated dialogue corpus:
- Loads weights from previous best checkpoint (checkpoint_task7_finetuned.pt / checkpoint_best.pt)
- Preserves the exact architecture (1 encoder, 13 decoders, 128 d_model, 4 heads, 512 d_ff)
- Uses gradient accumulation (effective batch size 16) and AdamW with decoupled weight decay
- Monitors train loss, validation loss, validation perplexity, and token accuracy
- Selects and saves the best model to checkpoints/checkpoint_dailydialog_retrained.pt
- Does NOT overwrite original task checkpoints (preserving rollback capability)
- Exports comprehensive training summary JSON
"""

import os
import sys
import time
import json
import math
import argparse
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# Ensure unbuffered stdout
sys.stdout.reconfigure(line_buffering=True)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from meena_model.config import EvolvedTransformerConfig
from meena_model.model import MeenaEvolvedTransformer
from data_pipeline.config import DataPipelineConfig
from data_pipeline.tokenizer import MeenaTokenizer
from data_pipeline.dataset import create_dataloader
from training.config import TrainingConfig
from training.trainer import MeenaTrainer


def train_dailydialog_network(
    data_dir: str = "data/combined",
    base_checkpoint: str = "checkpoints/checkpoint_best.pt",
    output_checkpoint_name: str = "checkpoint_dailydialog_retrained.pt",
    num_epochs: int = 3,
    batch_size: int = 4,
    grad_accum: int = 4,
    learning_rate: float = 2.5e-4,
    max_train_steps_per_epoch: int = 150,
    max_val_steps: int = 30,
    device: str = "auto",
    seed: int = 42
) -> Dict:
    print("=" * 80)
    print("MEENA — NEURAL RETRAINING WITH DAILYDIALOG INTEGRATION")
    print(f"Dataset Directory: {data_dir}")
    print(f"Base Checkpoint:   {base_checkpoint}")
    print(f"Target Checkpoint: {output_checkpoint_name}")
    print("=" * 80)

    # 1. Load Tokenizer
    tok_dir = os.path.join(BASE_DIR, "data", "tokenizer")
    tokenizer = MeenaTokenizer.load(tok_dir, DataPipelineConfig(base_dir=BASE_DIR))
    vocab_size = tokenizer.get_vocab_size()
    print(f"[1/6] Tokenizer Loaded. Vocab Size: {vocab_size} (PAD={tokenizer.pad_token_id}, BOS={tokenizer.bos_token_id}, EOS={tokenizer.eos_token_id}, UNK={tokenizer.unk_token_id})")

    # 2. Setup DataLoaders
    data_cfg = DataPipelineConfig(
        base_dir=BASE_DIR,
        processed_data_dir=os.path.relpath(data_dir, BASE_DIR) if os.path.isabs(data_dir) else data_dir,
        batch_size=batch_size,
        max_seq_len=128
    )

    print("[2/6] Building DataLoaders from combined dataset...")
    train_loader = create_dataloader("train", tokenizer, data_cfg, batch_size=batch_size, shuffle=True)
    val_loader = create_dataloader("val", tokenizer, data_cfg, batch_size=batch_size, shuffle=False)
    print(f" -> Available: {len(train_loader)} train batches | {len(val_loader)} val batches")
    print(f" -> Steps/epoch capped at: {max_train_steps_per_epoch} train | {max_val_steps} val")

    # 3. Model Architecture (Strict 1 Enc + 13 Dec)
    print("[3/6] Initializing 1-Encoder + 13-Decoder Evolved Transformer...")
    model_config = EvolvedTransformerConfig(
        num_encoder_layers=1,
        num_decoder_layers=13,
        d_model=128,
        n_heads=4,
        d_ff=512,
        max_seq_len=128,
        vocab_size=vocab_size,
        pad_token_id=tokenizer.pad_token_id,
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        unk_token_id=tokenizer.unk_token_id,
        use_gradient_checkpointing=True,
        mixed_precision="fp16"
    )

    model = MeenaEvolvedTransformer(model_config)
    total_params = sum(p.numel() for p in model.parameters())
    print(f" -> Architecture: {model_config.num_encoder_layers} Encoder + {model_config.num_decoder_layers} Decoders")
    print(f" -> Total Parameters: {total_params:,}")

    # Restore base weights
    full_base_ckpt = base_checkpoint if os.path.isabs(base_checkpoint) else os.path.join(BASE_DIR, base_checkpoint)
    if os.path.exists(full_base_ckpt):
        print(f"[4/6] Restoring base weights from {full_base_ckpt}...")
        ckpt = torch.load(full_base_ckpt, map_location="cpu", weights_only=False)
        model.load_state_dict(ckpt["model_state_dict"])
        base_val_loss = ckpt.get("val_loss", 7.9305)
        print(f" -> Base weights restored successfully! (Baseline Val Loss: {base_val_loss:.4f})")
    else:
        print(f"[4/6] Base checkpoint {full_base_ckpt} not found. Starting from scratch.")
        base_val_loss = float("inf")

    # 4. Hardware & Training Setup
    dev = torch.device("cuda:0" if torch.cuda.is_available() and device != "cpu" else "cpu")
    print(f"[5/6] Compute Device: {dev} ({'GPU Acceleration' if dev.type == 'cuda' else 'CPU Mode'})")
    model.to(dev)

    # 5. Training Loop with Gradient Accumulation & Cosine Schedule
    print("[6/6] Commencing Neural Retraining...")
    checkpoint_dir = os.path.join(BASE_DIR, "checkpoints")
    outputs_dir = os.path.join(BASE_DIR, "outputs")
    os.makedirs(checkpoint_dir, exist_ok=True)
    os.makedirs(outputs_dir, exist_ok=True)

    target_ckpt_path = os.path.join(checkpoint_dir, output_checkpoint_name)
    latest_ckpt_path = os.path.join(checkpoint_dir, "checkpoint_dailydialog_latest.pt")

    # Setup AdamW optimizer
    no_decay = ["bias", "LayerNorm.weight", "layer_norm.weight"]
    optimizer_grouped_parameters = [
        {
            "params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay) and p.requires_grad],
            "weight_decay": 0.01,
        },
        {
            "params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay) and p.requires_grad],
            "weight_decay": 0.0,
        },
    ]
    optimizer = torch.optim.AdamW(optimizer_grouped_parameters, lr=learning_rate, betas=(0.9, 0.98), eps=1e-8)

    # Learning rate schedule with warmup + cosine decay
    total_steps = num_epochs * max_train_steps_per_epoch
    warmup_steps = int(total_steps * 0.1)

    def lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return float(step + 1) / float(max(1, warmup_steps))
        progress = float(step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        return max(0.1, 0.5 * (1.0 + math.cos(math.pi * progress)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)

    best_val_loss = float("inf")
    history = []
    start_time = time.time()
    global_step = 0

    for epoch in range(1, num_epochs + 1):
        epoch_start = time.time()
        model.train()
        train_loss_accum = 0.0
        train_batches_run = 0

        optimizer.zero_grad()
        print(f"\n--- Epoch {epoch}/{num_epochs} ---")

        for step_idx, batch in enumerate(train_loader):
            if step_idx >= max_train_steps_per_epoch:
                break

            src = batch["src_tokens"].to(dev)
            tgt = batch["tgt_tokens"].to(dev)
            labels = batch["labels"].to(dev)
            src_mask = batch["src_key_padding_mask"].to(dev)
            tgt_mask = batch["tgt_key_padding_mask"].to(dev)

            outputs = model(
                src_tokens=src,
                tgt_tokens=tgt,
                src_key_padding_mask=src_mask,
                tgt_key_padding_mask=tgt_mask,
                labels=labels
            )

            loss = outputs["loss"]
            if torch.isnan(loss) or torch.isinf(loss):
                print(f"Warning: NaN/Inf loss encountered at step {step_idx}. Skipping batch.")
                continue

            loss_scaled = loss / grad_accum
            loss_scaled.backward()

            train_loss_accum += loss.item()
            train_batches_run += 1

            if (step_idx + 1) % grad_accum == 0 or (step_idx + 1) == max_train_steps_per_epoch:
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
                global_step += 1

            if (step_idx + 1) % 25 == 0 or (step_idx + 1) == max_train_steps_per_epoch:
                current_avg_loss = train_loss_accum / max(1, train_batches_run)
                curr_lr = optimizer.param_groups[0]["lr"]
                print(f"  Step [{step_idx + 1:04d}/{max_train_steps_per_epoch:04d}] | Train Loss: {current_avg_loss:.4f} | LR: {curr_lr:.2e}")

        avg_train_loss = train_loss_accum / max(1, train_batches_run)

        # Validation Loop
        model.eval()
        val_loss_accum = 0.0
        val_batches_run = 0
        correct_tokens = 0
        total_eval_tokens = 0

        with torch.no_grad():
            for val_idx, val_batch in enumerate(val_loader):
                if val_idx >= max_val_steps:
                    break

                v_src = val_batch["src_tokens"].to(dev)
                v_tgt = val_batch["tgt_tokens"].to(dev)
                v_labels = val_batch["labels"].to(dev)
                v_src_mask = val_batch["src_key_padding_mask"].to(dev)
                v_tgt_mask = val_batch["tgt_key_padding_mask"].to(dev)

                v_outputs = model(
                    src_tokens=v_src,
                    tgt_tokens=v_tgt,
                    src_key_padding_mask=v_src_mask,
                    tgt_key_padding_mask=v_tgt_mask,
                    labels=v_labels
                )

                v_loss = v_outputs["loss"]
                if not (torch.isnan(v_loss) or torch.isinf(v_loss)):
                    val_loss_accum += v_loss.item()
                    val_batches_run += 1

                # Compute token accuracy
                logits = v_outputs["logits"]
                preds = torch.argmax(logits, dim=-1)
                valid_mask = (v_labels != tokenizer.pad_token_id)
                correct_tokens += ((preds == v_labels) & valid_mask).sum().item()
                total_eval_tokens += valid_mask.sum().item()

        avg_val_loss = val_loss_accum / max(1, val_batches_run)
        val_ppl = math.exp(min(avg_val_loss, 20.0))
        token_acc = (correct_tokens / max(1, total_eval_tokens)) * 100.0
        epoch_duration = time.time() - epoch_start

        print(f"==> Epoch {epoch} Complete | Train Loss: {avg_train_loss:.4f} | Val Loss: {avg_val_loss:.4f} | Val PPL: {val_ppl:.2f} | Acc: {token_acc:.2f}% | Time: {epoch_duration:.1f}s")

        epoch_record = {
            "epoch": epoch,
            "train_loss": round(avg_train_loss, 4),
            "val_loss": round(avg_val_loss, 4),
            "val_perplexity": round(val_ppl, 2),
            "val_token_accuracy": round(token_acc, 2),
            "duration_seconds": round(epoch_duration, 1),
            "lr": optimizer.param_groups[0]["lr"]
        }
        history.append(epoch_record)

        # Save latest checkpoint
        latest_payload = {
            "epoch": epoch,
            "global_step": global_step,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "train_loss": avg_train_loss,
            "val_loss": avg_val_loss,
            "val_perplexity": val_ppl,
            "model_config": model_config.to_dict(),
            "architecture": "1_encoder_13_decoder_evolved_transformer",
            "dataset": "MEENA_DailyDialog_Curated_Combined"
        }
        torch.save(latest_payload, latest_ckpt_path)

        # Check for best checkpoint
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            torch.save(latest_payload, target_ckpt_path)
            print(f" *** New Best Model Saved to: {target_ckpt_path} (Val Loss: {best_val_loss:.4f}) ***")

    total_training_time = time.time() - start_time

    # Generate training summary
    summary = {
        "dataset": "DailyDialog + MEENA Curated Combined",
        "model_architecture": "1 Encoder + 13 Decoder Evolved Transformer",
        "parameters": total_params,
        "epochs_completed": num_epochs,
        "total_training_duration_seconds": round(total_training_time, 2),
        "initial_baseline_val_loss": round(base_val_loss, 4),
        "final_best_val_loss": round(best_val_loss, 4),
        "final_val_perplexity": round(history[-1]["val_perplexity"], 2),
        "final_val_token_accuracy": round(history[-1]["val_token_accuracy"], 2),
        "best_checkpoint_path": target_ckpt_path,
        "history": history
    }

    summary_file = os.path.join(outputs_dir, "dailydialog_training_summary.json")
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n" + "=" * 80)
    print("TRAINING PROCESS COMPLETED SUCCESSFULLY")
    print(f"Total Time:             {total_training_time / 60:.1f} minutes")
    print(f"Best Checkpoint:        {target_ckpt_path}")
    print(f"Best Validation Loss:   {best_val_loss:.4f} (Baseline: {base_val_loss:.4f})")
    print(f"Training Summary File:  {summary_file}")
    print("=" * 80)

    return summary


if __name__ == "__main__":
    train_dailydialog_network()
