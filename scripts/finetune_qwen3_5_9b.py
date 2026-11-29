#!/usr/bin/env python3
"""
Aakaar OS — QLoRA Fine-Tuning Script for Qwen3.5-9B
=====================================================

Fine-tunes ``Qwen/Qwen3.5-9B`` on Aakaar OS tool-calling trajectories
(``dataset.json``: 23,000 JSONL records across 45 OS tools + refusals) using
4-bit NF4 QLoRA via Unsloth + Hugging Face TRL ``SFTTrainer``.

Architecture & Research Considerations (vs ``Qwen3-1.7B``):
    * **3:1 Hybrid Attention Coverage**: Qwen3.5 interleaves Gated DeltaNet
      linear-attention layers (~75%: ``in_proj_qkv``, ``in_proj_z``,
      ``in_proj_b``, ``in_proj_a``, ``out_proj``) with full Gated Attention
      layers (~25%: ``q_proj``, ``k_proj``, ``v_proj``, ``o_proj``).
      ``target_modules="auto_text_linear"`` dynamically discovers and adapts
      every linear projection in the text backbone while excluding the unused
      vision encoder and ``lm_head``.
    * **Native Chat Template Parity**: Delegates formatting to Qwen3.5's own
      Jinja ``apply_chat_template`` (XML ``<function=...><parameter=...>``
      tool syntax with ``enable_thinking=False``) rather than hardcoding format.
    * **Quantization Sensitivity Ablation**: Defaults to 4-bit NF4 QLoRA as
      requested (fits in ~12-16 GB VRAM). Note that Unsloth documents higher
      quantization sensitivity on Qwen3.5 hybrid layers under raw 4-bit NF4;
      pass ``--no-4bit`` (requires >= 24 GB VRAM) to run a BF16 LoRA ablation
      for the paper's experimental comparison table.
    * **Matched Experimental Setup**: Effective batch size is held constant at
      16 (batch=1, grad_accum=16) with the exact same stratified seed=42 splits
      as the 1.7B baseline, with ``max_seq_length=8192`` covering 100% of records
      and ``text_only=True`` skipping unused vision-tower weights in Unsloth.
    * **Pause & Resume Savepoints**: Saves checkpoints every 100 steps (rolling
      last 3) plus immediately at step end on Ctrl+C / SIGTERM, and auto-resumes
      from the latest checkpoint when re-run (use ``--no-resume`` to restart).
    * **GPU-Resident Data & Auto Batch Sizing**: Preloads tokenized ``int32``
      train/eval buffers onto GPU VRAM when headroom allows, enables length
      grouping, and probes candidate batch sizes at worst-case sequence length
      to maximize GPU utilization while preserving effective batch size ``16``.

Hardware requirements (approximate):
    * 4-bit QLoRA (default): Single GPU with >= 12-16 GB VRAM (8 GB laptop GPUs
      will require smaller ``--max-seq-length 2048 --lora-rank 16`` or cloud GPU)
    * BF16 LoRA (``--no-4bit``): Single GPU with >= 24 GB VRAM (RTX 3090/4090/A100)
    * Requires ``transformers >= 5.2.0``, CUDA-enabled PyTorch, and latest Unsloth.

Usage:
    pip install -r scripts/requirements-finetune.txt
    python scripts/finetune_qwen3_5_9b.py --dry-run-data
    python scripts/finetune_qwen3_5_9b.py
    python scripts/finetune_qwen3_5_9b.py --no-4bit --epochs 2 --merge
"""

from __future__ import annotations

from pathlib import Path
import sys

# Ensure sibling qlora_common imports cleanly whether invoked from repo root or scripts/.
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from qlora_common import FinetuneRecipe, build_cli_parser, run_finetune  # noqa: E402

QWEN3_5_9B_RECIPE = FinetuneRecipe(
    model_id="Qwen/Qwen3.5-9B",
    short_name="qwen3.5-9b",
    max_seq_length=8192,  # Covers 100% of dataset.json records (max ~7.4k tokens)
    lora_rank=64,
    lora_alpha=128,
    lora_dropout=0.0,
    # Dynamically adapts Full Attention + Gated DeltaNet + MLP text projections,
    # excluding vision tower and lm_head.
    target_modules="auto_text_linear",
    load_in_4bit=True,
    batch_size=1,
    grad_accum_steps=16,  # Effective batch size = 16 (matched with 1.7B; halves peak activation VRAM)
    learning_rate=1e-4,
    weight_decay=0.01,
    warmup_ratio=0.05,
    num_epochs=1,
    logging_steps=25,
    save_steps=100,
    val_fraction=0.02,
    test_fraction=0.03,
    seed=42,
    output_dir="outputs/qwen3.5-9b-aakaar-qlora",
    merged_dir="outputs/qwen3.5-9b-aakaar-merged",
    disable_thinking=True,
    text_only=True,
    min_vram_gb=11.0,
    quantization_caveat=(
        "Unsloth notes higher quantization sensitivity on Qwen3.5 hybrid "
        "Gated DeltaNet layers under 4-bit NF4. If validation loss diverges "
        "relative to expectations, re-run with --no-4bit (BF16 LoRA ablation, >=24 GB VRAM)."
    ),
)


def main() -> None:
    parser = build_cli_parser(
        QWEN3_5_9B_RECIPE,
        description="4-bit QLoRA fine-tuning of Qwen3.5-9B on Aakaar OS tool-calling data.",
    )
    args = parser.parse_args()
    run_finetune(QWEN3_5_9B_RECIPE, args)


if __name__ == "__main__":
    main()
