#!/usr/bin/env python3
"""
Aakaar OS — QLoRA Fine-Tuning Script for Qwen3-1.7B
=====================================================

Fine-tunes ``Qwen/Qwen3-1.7B`` on Aakaar OS tool-calling trajectories
(``dataset.json``: 23,000 JSONL records across 45 OS tools + refusals) using
4-bit NF4 QLoRA via Unsloth + Hugging Face TRL ``SFTTrainer``.

Why Unsloth + TRL (instead of custom CUDA kernels):
    * Uses peer-reviewed 4-bit NF4 double quantization (Dettmers et al., QLoRA)
      with Unsloth's Triton kernels for ~2x training speed and ~60-70% lower
      VRAM without introducing unverified numerical differences into paper metrics.
    * Uses ``Qwen/Qwen3-1.7B``'s native Jinja ``apply_chat_template`` (JSON
      payloads inside ``<tool_call>`` blocks with ``enable_thinking=False``) so
      training matches serving syntax identically.
    * Masks system/user/tool turns with ``train_on_responses_only`` so gradient
      updates focus strictly on assistant tool calls and final responses.
    * **Pause & Resume Savepoints**: Saves checkpoints every 100 steps (rolling
      last 3) plus immediately at step end on Ctrl+C / SIGTERM, and auto-resumes
      from the latest checkpoint when re-run (use ``--no-resume`` to restart).
    * **GPU-Resident Data & Auto Batch Sizing**: Preloads tokenized ``int32``
      train/eval buffers directly onto GPU VRAM (``--no-gpu-data`` to disable),
      enables length grouping, and probes candidate batch sizes at worst-case
      sequence length to maximize GPU utilization while preserving effective
      batch size ``16``.

Hardware requirements (approximate):
    * Single GPU with >= 8 GB VRAM (e.g., RTX 3060/4060, T4)
    * ~12 GB system RAM

Usage:
    pip install -r scripts/requirements-finetune.txt
    python scripts/finetune_qwen3_1_7b.py --dry-run-data
    python scripts/finetune_qwen3_1_7b.py
    python scripts/finetune_qwen3_1_7b.py --epochs 2 --merge --gguf
"""

from __future__ import annotations

from pathlib import Path
import sys

# Ensure sibling qlora_common imports cleanly whether invoked from repo root or scripts/.
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from qlora_common import FinetuneRecipe, build_cli_parser, run_finetune  # noqa: E402

QWEN3_1_7B_RECIPE = FinetuneRecipe(
    model_id="Qwen/Qwen3-1.7B",
    short_name="qwen3-1.7b",
    max_seq_length=4096,  # Covers ~99.5% of dataset.json records (p99 ~3k tokens)
    lora_rank=32,
    lora_alpha=64,
    lora_dropout=0.0,
    target_modules=(
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj",
        "gate_proj",
        "up_proj",
        "down_proj",
    ),
    load_in_4bit=True,
    batch_size=2,
    grad_accum_steps=8,  # Effective batch size = 16 (matched with 9B; safe for 8 GB VRAM)
    learning_rate=2e-4,
    weight_decay=0.01,
    warmup_ratio=0.03,
    num_epochs=1,
    logging_steps=25,
    save_steps=100,
    val_fraction=0.02,
    test_fraction=0.03,
    seed=42,
    output_dir="outputs/qwen3-1.7b-aakaar-qlora",
    merged_dir="outputs/qwen3-1.7b-aakaar-merged",
    disable_thinking=True,
)


def main() -> None:
    parser = build_cli_parser(
        QWEN3_1_7B_RECIPE,
        description="4-bit QLoRA fine-tuning of Qwen3-1.7B on Aakaar OS tool-calling data.",
    )
    args = parser.parse_args()
    run_finetune(QWEN3_1_7B_RECIPE, args)


if __name__ == "__main__":
    main()
