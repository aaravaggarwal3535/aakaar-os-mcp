#!/usr/bin/env python3
"""Shared QLoRA SFT training pipeline for Aakaar OS tool-calling models.

Used by ``scripts/finetune_qwen3_1_7b.py`` and ``scripts/finetune_qwen3_5_9b.py``
to ensure deterministic dataset splitting, native Jinja chat-template alignment,
assistant-only loss masking, and reproducible research logging without code
duplication.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import nullcontext
from dataclasses import asdict, dataclass
import gc
import heapq
import inspect
import json
import logging
from pathlib import Path
import random
import signal
import sys
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("aakaar-finetune")

DEFAULT_SYSTEM_PROMPT = (
    "You are Aakaar OS Assistant, the built-in AI helper for Aakaar OS — "
    "a Linux desktop operating system. Observe and control the desktop "
    "accurately through the provided tools, respect safety tiers and "
    "confirmation tokens, and respond concisely after tool execution."
)

# Substrings identifying non-backbone modules excluded when discovering text
# projection layers for unified/VLM checkpoints such as Qwen3.5.
_EXCLUDED_MODULE_PREFIXES = (
    "visual",
    "vision",
    "multi_modal_projector",
    "merger",
    "lm_head",
    "embed",
)

# Fallback projections covering both standard Qwen3 and hybrid Gated DeltaNet
# Qwen3.5 text layers if dynamic discovery yields nothing.
_FALLBACK_TEXT_LINEAR_MODULES = (
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "in_proj_qkv",
    "in_proj_z",
    "in_proj_b",
    "in_proj_a",
    "out_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
)


@dataclass(frozen=True)
class FinetuneRecipe:
    """Model-specific hyperparameters and architecture defaults."""

    model_id: str
    short_name: str
    max_seq_length: int
    lora_rank: int
    lora_alpha: int
    lora_dropout: float
    target_modules: tuple[str, ...] | str
    load_in_4bit: bool
    batch_size: int
    grad_accum_steps: int
    learning_rate: float
    weight_decay: float
    warmup_ratio: float
    num_epochs: int
    logging_steps: int
    save_steps: int
    val_fraction: float
    test_fraction: float
    seed: int
    output_dir: str
    merged_dir: str
    disable_thinking: bool = True
    text_only: bool = False
    min_vram_gb: float = 0.0
    quantization_caveat: str | None = None


def primary_tool_key(record: dict[str, Any]) -> str:
    """Return the first called tool name for stratified splitting, or ``__no_tool__``."""
    for msg in record.get("messages", []):
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            first = msg["tool_calls"][0]
            name = first.get("function", {}).get("name")
            if name:
                return str(name)
    return "__no_tool__"


def sanitize_messages_for_qwen(
    messages: list[dict[str, Any]],
    system_prompt: str = DEFAULT_SYSTEM_PROMPT,
) -> list[dict[str, Any]]:
    """Normalize OpenAI-style messages so Qwen3/3.5 Jinja templates render cleanly.

    Qwen Jinja chat templates expect:
    1. Every assistant ``tool_calls`` message to have a string ``content`` field
       (many JSONL logs omit ``content`` when emitting ``tool_calls``).
    2. ``function.arguments`` to be a dict/mapping rather than a JSON-encoded string.
    """
    cleaned: list[dict[str, Any]] = []
    has_system = any(m.get("role") == "system" for m in messages)
    if not has_system and system_prompt:
        cleaned.append({"role": "system", "content": system_prompt})

    for msg in messages:
        new_msg = dict(msg)
        if new_msg.get("role") == "assistant" and new_msg.get("content") is None:
            new_msg["content"] = ""

        tool_calls = new_msg.get("tool_calls")
        if tool_calls:
            normalized_calls: list[dict[str, Any]] = []
            for tc in tool_calls:
                tc_copy = dict(tc)
                fn = dict(tc_copy.get("function", {}))
                args = fn.get("arguments")
                if isinstance(args, str):
                    try:
                        fn["arguments"] = json.loads(args)
                    except json.JSONDecodeError:
                        pass
                elif args is None:
                    fn["arguments"] = {}
                tc_copy["function"] = fn
                normalized_calls.append(tc_copy)
            new_msg["tool_calls"] = normalized_calls

        cleaned.append(new_msg)
    return cleaned


def load_raw_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Read and validate raw JSONL records from an OpenAI-format dataset file."""
    dataset_path = Path(path)
    if not dataset_path.exists():
        log.error("Dataset not found: %s", dataset_path)
        sys.exit(1)

    records: list[dict[str, Any]] = []
    with dataset_path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                rec = json.loads(stripped)
                if not isinstance(rec, dict) or "messages" not in rec:
                    raise KeyError("missing 'messages' list")
                rec.setdefault("tools", [])
                records.append(rec)
            except (json.JSONDecodeError, KeyError) as exc:
                log.warning("Skipping line %d: %s", lineno, exc)
    return records


def stratified_train_val_test_split(
    records: list[dict[str, Any]],
    val_fraction: float,
    test_fraction: float,
    seed: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministically split records stratified by ``primary_tool_key``."""
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[primary_tool_key(rec)].append(rec)

    rng = random.Random(seed)
    train_recs: list[dict[str, Any]] = []
    val_recs: list[dict[str, Any]] = []
    test_recs: list[dict[str, Any]] = []

    for tool_name in sorted(buckets):
        group = list(buckets[tool_name])
        rng.shuffle(group)
        n_total = len(group)
        n_test = int(round(n_total * test_fraction)) if test_fraction > 0 else 0
        n_val = int(round(n_total * val_fraction)) if val_fraction > 0 else 0
        if test_fraction > 0 and n_total >= 20 and n_test == 0:
            n_test = 1
        if val_fraction > 0 and n_total >= 20 and n_val == 0:
            n_val = 1

        # Keep at least one sample for training if groups are tiny.
        max_holdout = max(0, n_total - 1)
        if n_test + n_val > max_holdout:
            scale = max_holdout / max(1, n_test + n_val)
            n_test = int(n_test * scale)
            n_val = max_holdout - n_test

        test_recs.extend(group[:n_test])
        val_recs.extend(group[n_test : n_test + n_val])
        train_recs.extend(group[n_test + n_val :])

    rng.shuffle(train_recs)
    rng.shuffle(val_recs)
    rng.shuffle(test_recs)
    return train_recs, val_recs, test_recs


def format_record_with_tokenizer(
    record: dict[str, Any],
    tokenizer: Any,
    disable_thinking: bool = True,
) -> str:
    """Format one record with the model's own native Jinja ``chat_template``.

    Delegating directly to ``apply_chat_template`` keeps exact parity between
    model pretraining and serving:
    - Qwen3 uses JSON payloads inside ``<tool_call>...</tool_call>``.
    - Qwen3.5 uses XML ``<function=...><parameter=...>`` inside ``<tool_call>``.
    """
    messages = sanitize_messages_for_qwen(record["messages"])
    tools = record.get("tools") or None
    kwargs: dict[str, Any] = {
        "tokenize": False,
        "add_generation_prompt": False,
    }
    if tools:
        kwargs["tools"] = tools
    if disable_thinking:
        kwargs["enable_thinking"] = False

    try:
        rendered = tokenizer.apply_chat_template(messages, **kwargs)
    except TypeError:
        # Fallback if a custom tokenizer rejects enable_thinking kwarg.
        kwargs.pop("enable_thinking", None)
        rendered = tokenizer.apply_chat_template(messages, **kwargs)

    if isinstance(rendered, list):
        rendered = rendered[0]
    return str(rendered)


def _discover_text_linear_modules(model: Any) -> list[str]:
    """Find leaf Linear projection names in the text backbone (excluding vision/lm_head)."""
    discovered: set[str] = set()
    for mod_name, module in model.named_modules():
        lowered_parts = mod_name.lower().split(".")
        if any(
            part.startswith(_EXCLUDED_MODULE_PREFIXES) or part in _EXCLUDED_MODULE_PREFIXES
            for part in lowered_parts
        ):
            continue
        if "Linear" in type(module).__name__:
            discovered.add(mod_name.rsplit(".", 1)[-1])

    if not discovered:
        log.warning(
            "Dynamic text linear discovery found 0 layers; falling back to %s",
            _FALLBACK_TEXT_LINEAR_MODULES,
        )
        return list(_FALLBACK_TEXT_LINEAR_MODULES)
    return sorted(discovered)


def _filter_kwargs_for_callable(fn: Any, candidate_kwargs: dict[str, Any]) -> dict[str, Any]:
    """Keep only kwargs supported by ``fn`` across TRL / Transformers versions."""
    params = inspect.signature(fn).parameters
    fields = getattr(fn, "__dataclass_fields__", {})
    allowed = set(params.keys()) | set(fields.keys())
    return {k: v for k, v in candidate_kwargs.items() if k in allowed and v is not None}


def _import_training_stack():
    """Import Unsloth BEFORE torch/transformers/trl/peft so its patches attach cleanly."""
    try:
        import unsloth  # noqa: F401
    except ImportError as exc:
        if "torchvision" in str(exc).lower() or "nms" in str(exc).lower():
            try:
                import torch
                torch_info = f"torch={torch.__version__}, cuda={torch.version.cuda}"
            except Exception:
                torch_info = "torch version unknown"
            raise RuntimeError(
                f"PyTorch / torchvision CUDA build mismatch ({torch_info}). "
                "Default PyPI installs CPU-only torch on Windows. Install matching "
                "CUDA wheels first, e.g.:\n"
                '  pip install --force-reinstall --no-deps "torch==2.14.1+cu130" '
                '"torchvision==0.29.1+cu130" --index-url https://download.pytorch.org/whl/cu130'
            ) from exc
        raise

    from unsloth import FastLanguageModel, is_bfloat16_supported
    from unsloth.chat_templates import train_on_responses_only
    import torch
    from datasets import Dataset
    from transformers import TrainerCallback, set_seed
    from trl import SFTConfig, SFTTrainer

    if not torch.cuda.is_available():
        raise RuntimeError(
            f"No CUDA GPU detected by PyTorch (torch={torch.__version__}, "
            f"cuda={torch.version.cuda}). Unsloth QLoRA requires a CUDA-enabled PyTorch build."
        )

    return {
        "FastLanguageModel": FastLanguageModel,
        "is_bfloat16_supported": is_bfloat16_supported,
        "train_on_responses_only": train_on_responses_only,
        "torch": torch,
        "Dataset": Dataset,
        "TrainerCallback": TrainerCallback,
        "set_seed": set_seed,
        "SFTConfig": SFTConfig,
        "SFTTrainer": SFTTrainer,
    }


def compute_packed_spans(sequences: list[list[int]]) -> tuple[list[int], list[int], list[int], list[int]]:
    """Flatten ragged token lists into 1D data plus ``(starts, ends, lengths)``."""
    flat: list[int] = []
    starts: list[int] = []
    ends: list[int] = []
    lengths: list[int] = []
    offset = 0
    for seq in sequences:
        flat.extend(seq)
        seq_len = len(seq)
        starts.append(offset)
        offset += seq_len
        ends.append(offset)
        lengths.append(seq_len)
    return flat, starts, ends, lengths


class TensorStoreDataCollator:
    """Pad pre-tokenized sequences directly from GPU (or pinned CPU) packed buffers."""

    def __init__(
        self,
        flat_input_ids: Any,
        flat_labels: Any,
        starts: list[int],
        ends: list[int],
        lengths: list[int],
        pad_token_id: int,
        max_seq_length: int,
        torch_mod: Any,
        pad_to_multiple_of: int = 8,
    ) -> None:
        self.flat_input_ids = flat_input_ids
        self.flat_labels = flat_labels
        self.starts = starts
        self.ends = ends
        self.lengths = lengths
        self.pad_token_id = int(pad_token_id)
        self.max_seq_length = int(max_seq_length)
        self._torch = torch_mod
        self.pad_to_multiple_of = int(pad_to_multiple_of)
        self.device = flat_input_ids.device

    def __call__(self, features: list[dict[str, Any]]) -> dict[str, Any]:
        torch = self._torch
        indices = [int(f["sample_idx"]) for f in features]
        max_len = max(self.lengths[i] for i in indices)
        if self.pad_to_multiple_of > 1:
            mult = self.pad_to_multiple_of
            max_len = min(self.max_seq_length, ((max_len + mult - 1) // mult) * mult)

        bsz = len(indices)
        input_ids = torch.full((bsz, max_len), self.pad_token_id, dtype=torch.long, device=self.device)
        attention_mask = torch.zeros((bsz, max_len), dtype=torch.long, device=self.device)
        labels = torch.full((bsz, max_len), -100, dtype=torch.long, device=self.device)

        for row, idx in enumerate(indices):
            start, end = self.starts[idx], self.ends[idx]
            seq_len = min(max_len, end - start)
            input_ids[row, :seq_len].copy_(self.flat_input_ids[start : start + seq_len])
            attention_mask[row, :seq_len] = 1
            labels[row, :seq_len].copy_(self.flat_labels[start : start + seq_len])

        return {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "labels": labels,
        }


def _preload_tokenized_splits(
    trainer: Any,
    text_tokenizer: Any,
    max_seq_length: int,
    prefer_gpu: bool,
    torch_mod: Any,
    dataset_cls: Any,
) -> tuple[list[int], str]:
    """Pack tokenized train/eval datasets onto GPU VRAM (or host RAM fallback).

    Eliminates per-step CPU tokenization/padding and host->GPU PCIe transfers
    when GPU VRAM headroom allows.
    """
    train_ds = trainer.train_dataset
    eval_ds = getattr(trainer, "eval_dataset", None)
    if train_ds is None or "input_ids" not in train_ds.column_names:
        return [max_seq_length], "streaming"

    train_ids = train_ds["input_ids"]
    train_labels = train_ds["labels"] if "labels" in train_ds.column_names else train_ids
    n_train = len(train_ids)

    all_ids: list[list[int]] = list(train_ids)
    all_labels: list[list[int]] = list(train_labels)

    n_eval = 0
    if eval_ds is not None and "input_ids" in eval_ds.column_names:
        eval_ids = eval_ds["input_ids"]
        eval_labels = eval_ds["labels"] if "labels" in eval_ds.column_names else eval_ids
        n_eval = len(eval_ids)
        all_ids.extend(eval_ids)
        all_labels.extend(eval_labels)

    flat_ids_list, starts, ends, all_lengths = compute_packed_spans(all_ids)
    flat_labels_list, _, _, _ = compute_packed_spans(all_labels)

    needed_bytes = len(flat_ids_list) * 4 * 2  # int32 input_ids + int32 labels
    free_vram, total_vram = torch_mod.cuda.mem_get_info(0)

    target_device = torch_mod.device("cpu")
    storage_mode = "cpu_packed"
    if prefer_gpu:
        # Leave >= 75% of free VRAM for activations and optimizer states.
        if needed_bytes <= int(free_vram * 0.25):
            target_device = torch_mod.device("cuda:0")
            storage_mode = "gpu_vram"
        else:
            log.warning(
                "Tokenized dataset needs %.1f MB (%.1f%% of %.1f MB free VRAM); "
                "keeping packed buffers in pinned host RAM to preserve batch-size headroom.",
                needed_bytes / (1024**2),
                100.0 * needed_bytes / max(1, free_vram),
                free_vram / (1024**2),
            )

    flat_ids_t = torch_mod.tensor(flat_ids_list, dtype=torch_mod.int32, device=target_device)
    flat_labels_t = torch_mod.tensor(flat_labels_list, dtype=torch_mod.int32, device=target_device)
    pad_id = text_tokenizer.pad_token_id
    if pad_id is None:
        pad_id = text_tokenizer.eos_token_id or 0

    trainer.data_collator = TensorStoreDataCollator(
        flat_input_ids=flat_ids_t,
        flat_labels=flat_labels_t,
        starts=starts,
        ends=ends,
        lengths=all_lengths,
        pad_token_id=pad_id,
        max_seq_length=max_seq_length,
        torch_mod=torch_mod,
    )

    train_lengths = all_lengths[:n_train]
    trainer.train_dataset = dataset_cls.from_dict(
        {"sample_idx": list(range(n_train)), "length": train_lengths}
    )
    if n_eval > 0:
        eval_lengths = all_lengths[n_train : n_train + n_eval]
        trainer.eval_dataset = dataset_cls.from_dict(
            {"sample_idx": list(range(n_train, n_train + n_eval)), "length": eval_lengths}
        )

    # Ensure Trainer preserves sample_idx/length and skips invalid GPU-tensor pinning.
    trainer.args.remove_unused_columns = False
    trainer._signature_columns = ["sample_idx", "length"]
    trainer.args.dataloader_pin_memory = target_device.type == "cpu"

    log.info(
        "Preloaded %d train + %d eval tokenized records (%.1f MB int32) on %s (%.1f / %.1f GB free VRAM).",
        n_train,
        n_eval,
        needed_bytes / (1024**2),
        target_device,
        torch_mod.cuda.mem_get_info(0)[0] / (1024**3),
        total_vram / (1024**3),
    )
    return train_lengths, storage_mode


def _is_oom_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return "out of memory" in msg or "cuda error: out of memory" in msg


def select_batch_and_grad_accum(
    best_batch_size: int,
    effective_batch_size: int,
) -> tuple[int, int]:
    """Compute gradient accumulation steps preserving target effective batch size."""
    bs = max(1, int(best_batch_size))
    grad_accum = max(1, int(effective_batch_size) // bs)
    return bs, grad_accum


def project_next_batch_vram(
    peak_history_bytes: list[int],
    max_allowed_bytes: int,
    margin: float = 1.15,
) -> int | None:
    """Return projected VRAM in bytes if next 2x batch would exceed budget.

    Prevents probing huge batch sizes that trigger silent Windows WDDM
    shared-system-RAM paging instead of fast CUDA OOM.
    """
    if len(peak_history_bytes) < 2:
        return None
    prev1 = peak_history_bytes[-1]
    prev2 = peak_history_bytes[-2]
    # Doubling batch size (b -> 2b) after (b/2 -> b) adds ~2x the last delta.
    projected = prev1 + 2 * max(0, prev1 - prev2)
    if projected > int(max_allowed_bytes * margin):
        return projected
    return None


def _estimate_worst_seq_length(
    texts: list[str],
    tokenizer: Any,
    max_seq_length: int,
    sample_longest: int = 16,
) -> int:
    """Tokenize only the longest raw strings to bound worst-case sequence length."""
    if not texts:
        return max_seq_length
    longest = heapq.nlargest(sample_longest, texts, key=len)
    worst = 1
    for text in longest:
        encoded = tokenizer(text, add_special_tokens=False)
        ids = encoded["input_ids"] if isinstance(encoded, dict) else encoded.input_ids
        if len(ids) > worst:
            worst = len(ids)
    return max(1, min(max_seq_length, worst))


def _probe_optimal_batch_size(
    model: Any,
    max_seq_length: int,
    worst_seq_length: int,
    effective_batch_size: int,
    max_batch_size: int,
    torch_mod: Any,
    bf16_ok: bool,
    fp16_ok: bool,
    vocab_size: int = 32000,
    extra_reserve_bytes: int = 0,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Probe ascending power-of-2 batch sizes at worst-case sequence length.

    Runs before ``SFTTrainer.__init__`` (while Unsloth gradient checkpointing is
    active) and caps candidate memory below physical VRAM minus external/WDDM
    display usage, 8-bit AdamW optimizer states, and any planned GPU dataset
    preload buffer so training runs fast without OOM or shared-RAM fallback.
    """
    worst_len = max(1, min(max_seq_length, int(worst_seq_length)))
    # Align probe length to Tensor Core multiple of 8, clamped at max_seq_length.
    probe_len = min(max_seq_length, ((worst_len + 7) // 8) * 8)

    free_bytes, total_bytes = torch_mod.cuda.mem_get_info(0)
    base_allocated = torch_mod.cuda.memory_allocated(0)
    external_used = max(0, (total_bytes - free_bytes) - base_allocated)
    trainable_bytes = sum(
        p.numel() * p.element_size() for p in model.parameters() if p.requires_grad
    )
    optimizer_reserve = int(2.5 * trainable_bytes)
    fragmentation_reserve = int(0.45 * (1024**3))
    max_allowed_allocated = max(
        base_allocated + int(0.5 * (1024**3)),
        total_bytes
        - external_used
        - optimizer_reserve
        - fragmentation_reserve
        - max(0, int(extra_reserve_bytes)),
    )

    candidates: list[int] = []
    bs = 1
    while bs <= max_batch_size:
        candidates.append(bs)
        bs *= 2

    log.info(
        "Auto-probing batch size in %s at worst-case seq_len=%d (ceiling=%.2f / %.2f GB VRAM) ...",
        candidates,
        probe_len,
        max_allowed_allocated / (1024**3),
        total_bytes / (1024**3),
    )

    amp_dtype = torch_mod.bfloat16 if bf16_ok else (torch_mod.float16 if fp16_ok else None)
    best_bs = 1
    probe_results: list[dict[str, Any]] = []
    peak_history: list[int] = []
    was_training = model.training
    model.train()

    for cand in candidates:
        projected_bytes = project_next_batch_vram(peak_history, max_allowed_allocated)
        if projected_bytes is not None:
            log.info(
                "  batch_size=%-2d -> skipped (projected %.2f GB > %.2f GB ceiling; avoids shared-RAM stall)",
                cand,
                projected_bytes / (1024**3),
                max_allowed_allocated / (1024**3),
            )
            probe_results.append(
                {
                    "batch_size": cand,
                    "peak_gb": round(projected_bytes / (1024**3), 3),
                    "status": "SKIPPED_PROJECTED_OOM",
                }
            )
            break

        torch_mod.cuda.empty_cache()
        torch_mod.cuda.reset_peak_memory_stats(0)
        input_ids = None
        attention_mask = None
        labels = None
        outputs = None
        loss = None
        try:
            input_ids = torch_mod.randint(
                0, max(100, min(vocab_size, 10000)), (cand, probe_len), dtype=torch_mod.long, device="cuda:0"
            )
            attention_mask = torch_mod.ones((cand, probe_len), dtype=torch_mod.long, device="cuda:0")
            labels = input_ids.clone()
            # Keep last 25% unmasked to match realistic response cross-entropy work.
            cutoff = max(1, int(probe_len * 0.75))
            labels[:, :cutoff] = -100

            ctx = (
                torch_mod.amp.autocast("cuda", dtype=amp_dtype)
                if amp_dtype is not None
                else nullcontext()
            )
            with ctx:
                outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
                loss = outputs.loss
            loss.backward()
            torch_mod.cuda.synchronize(0)

            peak_bytes = torch_mod.cuda.max_memory_allocated(0)
            peak_history.append(peak_bytes)
            fits = peak_bytes <= max_allowed_allocated
            status = "OK" if fits else "OVER_BUDGET"
            log.info(
                "  batch_size=%-2d -> peak %.2f GB (%.0f%% of %.2f GB) [%s]",
                cand,
                peak_bytes / (1024**3),
                100.0 * peak_bytes / total_bytes,
                total_bytes / (1024**3),
                status,
            )
            probe_results.append({"batch_size": cand, "peak_gb": round(peak_bytes / (1024**3), 3), "status": status})
            if fits:
                best_bs = cand
            else:
                break
        except Exception as exc:
            if not _is_oom_error(exc):
                raise
            log.info("  batch_size=%-2d -> CUDA OOM", cand)
            probe_results.append({"batch_size": cand, "peak_gb": None, "status": "OOM"})
            break
        finally:
            model.zero_grad(set_to_none=True)
            del input_ids, attention_mask, labels, outputs, loss
            gc.collect()
            torch_mod.cuda.empty_cache()

    if not was_training:
        model.eval()

    selected_bs, grad_accum = select_batch_and_grad_accum(best_bs, effective_batch_size)
    log.info(
        "Auto batch size selected: per_device_batch_size=%d, grad_accum=%d (effective=%d).",
        selected_bs,
        grad_accum,
        selected_bs * grad_accum,
    )
    return selected_bs, grad_accum, probe_results


def resolve_resume_checkpoint(
    output_dir: Path,
    resume_from: str | None = None,
    no_resume: bool = False,
) -> str | None:
    """Resolve a checkpoint directory for resuming training, or ``None``.

    When ``no_resume`` is False and ``resume_from`` is omitted or ``"auto"``,
    scans ``output_dir`` for valid ``checkpoint-<step>`` directories containing
    ``trainer_state.json`` and returns the latest one.
    """
    if no_resume:
        return None
    if resume_from and resume_from.lower() != "auto":
        explicit = Path(resume_from)
        if not explicit.is_dir():
            raise FileNotFoundError(f"Resume checkpoint directory not found: {explicit}")
        return str(explicit)
    if not output_dir.is_dir():
        return None

    candidates: list[tuple[int, Path]] = []
    for entry in output_dir.iterdir():
        if not entry.is_dir() or not entry.name.startswith("checkpoint-"):
            continue
        step_str = entry.name.removeprefix("checkpoint-")
        if step_str.isdigit() and (entry / "trainer_state.json").is_file():
            candidates.append((int(step_str), entry))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return str(candidates[-1][1])


def _install_graceful_interrupt_callback(trainer: Any, trainer_callback_cls: type[Any]):
    """Register a callback that saves a checkpoint on Ctrl+C / SIGTERM before stopping."""

    class _GracefulInterruptSaveCallback(trainer_callback_cls):
        def __init__(self) -> None:
            self.interrupted = False
            self._signal_count = 0

        def on_step_end(self, args: Any, state: Any, control: Any, **kwargs: Any) -> None:
            if self.interrupted:
                log.warning(
                    "Saving savepoint checkpoint at step %d before pausing training ...",
                    state.global_step,
                )
                control.should_save = True
                control.should_training_stop = True

    callback = _GracefulInterruptSaveCallback()
    tracked_signals = [signal.SIGINT]
    for sig_name in ("SIGTERM", "SIGBREAK"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            tracked_signals.append(sig)

    previous_handlers: dict[int, Any] = {}

    def _handle_signal(signum: int, frame: Any) -> None:
        callback._signal_count += 1
        if callback._signal_count == 1:
            callback.interrupted = True
            log.warning(
                "\nPause requested (signal %s) — finishing current optimizer step to save "
                "checkpoint cleanly. Press Ctrl+C again to force-quit immediately.",
                signum,
            )
            return
        restore_handlers()
        prev = previous_handlers.get(signum)
        if callable(prev):
            prev(signum, frame)
        raise KeyboardInterrupt

    def restore_handlers() -> None:
        for sig, prev in previous_handlers.items():
            try:
                signal.signal(sig, prev)
            except (ValueError, OSError):
                pass

    for sig in tracked_signals:
        try:
            previous_handlers[sig] = signal.getsignal(sig)
            signal.signal(sig, _handle_signal)
        except (ValueError, OSError):
            pass

    trainer.add_callback(callback)
    return callback, restore_handlers


def _save_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _run_dry_data_check(
    recipe: FinetuneRecipe,
    args: argparse.Namespace,
    train_recs: list[dict[str, Any]],
    val_recs: list[dict[str, Any]],
    test_recs: list[dict[str, Any]],
) -> None:
    """Validate dataset integrity and split coverage without requiring a GPU."""
    sample_sanitized = sanitize_messages_for_qwen(train_recs[0]["messages"])
    missing_content_after = sum(
        1
        for rec in train_recs
        for msg in sanitize_messages_for_qwen(rec["messages"])
        if msg.get("role") == "assistant" and msg.get("content") is None
    )
    char_lengths = [len(json.dumps(r, ensure_ascii=False)) for r in train_recs]
    over_budget = sum(1 for ch in char_lengths if ch > args.max_seq_length * 4)

    log.info("=== DRY RUN DATA REPORT (%s) ===", recipe.short_name)
    log.info("Dataset path   : %s", args.data)
    log.info(
        "Split sizes    : train=%d  val=%d  test=%d  (unique tools=%d)",
        len(train_recs),
        len(val_recs),
        len(test_recs),
        len({primary_tool_key(r) for r in train_recs}),
    )
    log.info(
        "Record chars   : min=%d  avg=%d  max=%d  est_truncated(>4*max_seq_len)=%d",
        min(char_lengths),
        sum(char_lengths) // len(char_lengths),
        max(char_lengths),
        over_budget,
    )
    log.info("Null assistant content after sanitization: %d", missing_content_after)
    log.info("Sample role sequence (sanitized): %s", [m["role"] for m in sample_sanitized])
    log.info("Dry run passed.")


def _resolve_target_modules(
    recipe_targets: tuple[str, ...] | str,
    model: Any,
) -> list[str]:
    if recipe_targets == "auto_text_linear":
        modules = _discover_text_linear_modules(model)
        log.info("Discovered %d text linear target modules: %s", len(modules), modules)
        return modules
    if isinstance(recipe_targets, str):
        return [recipe_targets]
    return list(recipe_targets)


def _verify_response_masking(trainer: Any, text_tokenizer: Any) -> tuple[int, int]:
    """Ensure train_on_responses_only preserves assistant tokens and masks prompts."""
    if len(trainer.train_dataset) == 0:
        return 0, 0
    batch = trainer.data_collator([trainer.train_dataset[0]])
    labels = batch["labels"][0].tolist()
    masked = sum(1 for tok in labels if tok == -100)
    unmasked = len(labels) - masked
    log.info(
        "Response-only loss check (sample 0): total=%d  masked(-100)=%d  trained=%d (%.1f%%)",
        len(labels),
        masked,
        unmasked,
        100.0 * unmasked / max(1, len(labels)),
    )
    if unmasked == 0:
        sample_preview = text_tokenizer.decode(trainer.train_dataset[0]["input_ids"][:120])
        raise RuntimeError(
            "All labels in sample 0 were masked (-100) by train_on_responses_only. "
            f"Verify ChatML markers against template preview:\n{sample_preview}"
        )
    return masked, unmasked


def run_finetune(recipe: FinetuneRecipe, args: argparse.Namespace) -> None:
    """Execute data preparation and QLoRA/LoRA fine-tuning for a recipe."""
    use_4bit = recipe.load_in_4bit and not getattr(args, "no_4bit", False)
    output_dir = Path(args.output_dir)

    if recipe.quantization_caveat and use_4bit:
        log.warning("Research note (%s): %s", recipe.short_name, recipe.quantization_caveat)

    log.info("Loading dataset from %s ...", args.data)
    raw_records = load_raw_jsonl(args.data)
    if not raw_records:
        log.error("No valid records loaded from %s", args.data)
        sys.exit(1)

    train_recs, val_recs, test_recs = stratified_train_val_test_split(
        raw_records,
        val_fraction=args.val_fraction,
        test_fraction=args.test_fraction,
        seed=args.seed,
    )

    if args.dry_run_data:
        _run_dry_data_check(recipe, args, train_recs, val_recs, test_recs)
        return

    resume_ckpt = resolve_resume_checkpoint(
        output_dir,
        resume_from=args.resume_from,
        no_resume=args.no_resume,
    )

    stack = _import_training_stack()
    FastLanguageModel = stack["FastLanguageModel"]
    is_bfloat16_supported = stack["is_bfloat16_supported"]
    train_on_responses_only = stack["train_on_responses_only"]
    Dataset = stack["Dataset"]
    TrainerCallback = stack["TrainerCallback"]
    set_seed = stack["set_seed"]
    SFTConfig = stack["SFTConfig"]
    SFTTrainer = stack["SFTTrainer"]

    set_seed(args.seed)

    torch = stack["torch"]
    gpu_props = torch.cuda.get_device_properties(0)
    vram_gb = gpu_props.total_memory / (1024**3)
    log.info("Using GPU: %s (%.1f GB VRAM)", gpu_props.name, vram_gb)
    if recipe.min_vram_gb > 0 and vram_gb < recipe.min_vram_gb:
        log.warning(
            "%s recommends >= %.0f GB VRAM (detected %.1f GB). "
            "If you hit CUDA OOM, reduce --max-seq-length (e.g. 2048) / --lora-rank (e.g. 16) "
            "or run on a >= 16 GB GPU.",
            recipe.short_name,
            recipe.min_vram_gb,
            vram_gb,
        )

    # Persist run configuration and held-out test split before training begins.
    output_dir.mkdir(parents=True, exist_ok=True)
    if test_recs:
        test_path = output_dir / "test_split.jsonl"
        _save_jsonl(test_path, test_recs)
        log.info("Saved %d held-out test records to %s", len(test_recs), test_path)

    run_config = {
        "recipe": asdict(recipe),
        "cli_overrides": vars(args),
        "effective_load_in_4bit": use_4bit,
        "resumed_from_checkpoint": resume_ckpt,
        "splits": {"train": len(train_recs), "val": len(val_recs), "test": len(test_recs)},
    }
    (output_dir / "run_config.json").write_text(
        json.dumps(run_config, indent=2), encoding="utf-8"
    )

    log.info(
        "Loading %s (load_in_4bit=%s, max_seq_length=%d, text_only=%s) ...",
        args.model_id,
        use_4bit,
        args.max_seq_length,
        recipe.text_only,
    )
    load_kwargs = _filter_kwargs_for_callable(
        FastLanguageModel.from_pretrained,
        {
            "model_name": args.model_id,
            "max_seq_length": args.max_seq_length,
            "load_in_4bit": use_4bit,
            "dtype": None,
            "text_only": True if recipe.text_only else None,
        },
    )
    model, tokenizer = FastLanguageModel.from_pretrained(**load_kwargs)

    # Support both plain PreTrainedTokenizer and Processor (e.g. Qwen3.5 VLM processor).
    text_tokenizer = getattr(tokenizer, "tokenizer", tokenizer)
    if text_tokenizer.pad_token is None:
        text_tokenizer.pad_token = text_tokenizer.eos_token
    text_tokenizer.padding_side = "right"
    template_owner = tokenizer if getattr(tokenizer, "chat_template", None) else text_tokenizer

    resolved_targets = _resolve_target_modules(recipe.target_modules, model)
    model = FastLanguageModel.get_peft_model(
        model,
        r=args.lora_rank,
        lora_alpha=args.lora_alpha,
        lora_dropout=recipe.lora_dropout,
        target_modules=resolved_targets,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=args.seed,
    )
    model.print_trainable_parameters()

    log.info("Formatting %d train and %d val records via native chat_template ...", len(train_recs), len(val_recs))
    train_texts = [
        format_record_with_tokenizer(r, template_owner, recipe.disable_thinking)
        for r in train_recs
    ]
    val_texts = [
        format_record_with_tokenizer(r, template_owner, recipe.disable_thinking)
        for r in val_recs
    ]
    train_ds = Dataset.from_dict({"text": train_texts})
    eval_ds = Dataset.from_dict({"text": val_texts}) if val_texts else None

    bf16_ok = bool(is_bfloat16_supported())
    forced_fp32 = bool(getattr(model, "_unsloth_forced_float32", False))
    if not bf16_ok and forced_fp32:
        log.info("GPU lacks native bfloat16; keeping float32 path (fp16=False) as requested by Unsloth.")

    selected_bs = args.batch_size
    selected_grad_accum = args.grad_accum
    batch_probe: list[dict[str, Any]] = []
    if args.auto_batch_size:
        # Probe before SFTTrainer.__init__ because SFTTrainer temporarily
        # disables model gradient checkpointing until trainer.train() starts.
        worst_len = _estimate_worst_seq_length(train_texts, text_tokenizer, args.max_seq_length)
        free_now, _ = torch.cuda.mem_get_info(0)
        total_chars = sum(len(t) for t in train_texts) + sum(len(t) for t in val_texts)
        est_data_bytes = (
            min(int(free_now * 0.25), max(128 * 1024**2, int(total_chars * 2.5)))
            if args.gpu_data
            else 0
        )
        selected_bs, selected_grad_accum, batch_probe = _probe_optimal_batch_size(
            model=model,
            max_seq_length=args.max_seq_length,
            worst_seq_length=worst_len,
            effective_batch_size=args.effective_batch_size,
            max_batch_size=args.max_batch_size,
            torch_mod=torch,
            bf16_ok=bf16_ok,
            fp16_ok=(not bf16_ok) and (not forced_fp32),
            vocab_size=getattr(text_tokenizer, "vocab_size", 32000),
            extra_reserve_bytes=est_data_bytes,
        )

    use_eval = eval_ds is not None and len(eval_ds) > 0
    is_windows = sys.platform == "win32"
    steps_per_epoch = max(1, len(train_ds) // max(1, selected_bs * selected_grad_accum))
    warmup_steps = max(1, int(round(steps_per_epoch * args.epochs * recipe.warmup_ratio)))
    sft_kwargs = {
        "output_dir": str(output_dir),
        "per_device_train_batch_size": selected_bs,
        "per_device_eval_batch_size": selected_bs,
        "gradient_accumulation_steps": selected_grad_accum,
        "learning_rate": args.lr,
        "weight_decay": recipe.weight_decay,
        "warmup_steps": warmup_steps,
        "num_train_epochs": args.epochs,
        "max_steps": args.max_steps if args.max_steps is not None else -1,
        "lr_scheduler_type": "cosine",
        "logging_steps": recipe.logging_steps,
        "save_strategy": "steps",
        "save_steps": args.save_steps,
        "save_total_limit": 3,
        "eval_strategy": "steps" if use_eval else "no",
        "evaluation_strategy": "steps" if use_eval else "no",
        "eval_steps": args.save_steps if use_eval else None,
        "fp16": (not bf16_ok) and (not forced_fp32),
        "bf16": bf16_ok,
        "optim": "adamw_8bit",
        "max_grad_norm": 0.3,
        "seed": args.seed,
        "report_to": "wandb" if args.wandb else "none",
        "run_name": (
            f"aakaar-{recipe.short_name}-{'qlora' if use_4bit else 'bf16lora'}-r{args.lora_rank}"
            if args.wandb
            else None
        ),
        "dataloader_num_workers": 0 if is_windows else 2,
        "group_by_length": True,
        "train_sampling_strategy": "group_by_length",
        "length_column_name": "length",
        "remove_unused_columns": True,
        "load_best_model_at_end": use_eval,
        "metric_for_best_model": "eval_loss" if use_eval else None,
        "greater_is_better": False if use_eval else None,
        "dataset_text_field": "text",
        "max_length": args.max_seq_length,
        "max_seq_length": args.max_seq_length,
        "packing": False,
        "dataset_num_proc": 1 if is_windows else 2,
    }
    training_args = SFTConfig(**_filter_kwargs_for_callable(SFTConfig, sft_kwargs))

    trainer_kwargs = {
        "model": model,
        "processing_class": text_tokenizer,
        "tokenizer": text_tokenizer,
        "train_dataset": train_ds,
        "eval_dataset": eval_ds,
        "dataset_text_field": "text",
        "max_seq_length": args.max_seq_length,
        "packing": False,
        "args": training_args,
    }
    trainer = SFTTrainer(**_filter_kwargs_for_callable(SFTTrainer.__init__, trainer_kwargs))

    if not args.train_full_prompt:
        trainer = train_on_responses_only(
            trainer,
            instruction_part="<|im_start|>user\n",
            response_part="<|im_start|>assistant\n",
        )
        _verify_response_masking(trainer, text_tokenizer)

    _, storage_mode = _preload_tokenized_splits(
        trainer=trainer,
        text_tokenizer=text_tokenizer,
        max_seq_length=args.max_seq_length,
        prefer_gpu=args.gpu_data,
        torch_mod=torch,
        dataset_cls=Dataset,
    )

    interrupt_cb, restore_signals = _install_graceful_interrupt_callback(trainer, TrainerCallback)

    if resume_ckpt:
        log.info("Resuming %s fine-tuning from savepoint: %s", recipe.short_name, resume_ckpt)
    else:
        log.info("Starting %s fine-tuning (press Ctrl+C to save checkpoint and pause) ...", recipe.short_name)

    try:
        stats = trainer.train(resume_from_checkpoint=resume_ckpt)
    finally:
        restore_signals()

    if interrupt_cb.interrupted:
        latest_ckpt = resolve_resume_checkpoint(output_dir, no_resume=False)
        paused_summary = {
            "status": "paused",
            "model_id": args.model_id,
            "quantization": "nf4_4bit_qlora" if use_4bit else "bf16_lora",
            "global_step": stats.global_step,
            "train_loss": stats.training_loss,
            "last_checkpoint": latest_ckpt,
        }
        (output_dir / "training_summary.json").write_text(
            json.dumps(paused_summary, indent=2), encoding="utf-8"
        )
        log.info(
            "Training paused at step %d. Latest savepoint: %s. Re-run the same command to continue.",
            stats.global_step,
            latest_ckpt,
        )
        return

    eval_metrics = trainer.evaluate() if use_eval else {}

    log.info("Saving LoRA adapter to %s", output_dir)
    model.save_pretrained(str(output_dir))
    text_tokenizer.save_pretrained(str(output_dir))

    summary = {
        "status": "completed",
        "model_id": args.model_id,
        "quantization": "nf4_4bit_qlora" if use_4bit else "bf16_lora",
        "data_storage": storage_mode,
        "selected_batch_size": trainer.args.per_device_train_batch_size,
        "selected_grad_accum": trainer.args.gradient_accumulation_steps,
        "batch_probe": batch_probe,
        "target_modules": resolved_targets,
        "global_step": stats.global_step,
        "train_loss": stats.training_loss,
        "metrics": stats.metrics,
        "eval_metrics": eval_metrics,
    }
    (output_dir / "training_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    if args.merge:
        log.info("Merging adapter into 16-bit weights -> %s", args.merged_dir)
        model.save_pretrained_merged(
            args.merged_dir,
            text_tokenizer,
            save_method="merged_16bit",
        )

    if args.gguf:
        gguf_dir = f"{args.merged_dir}-gguf"
        log.info("Exporting GGUF quantisations (q4_k_m, q8_0) -> %s", gguf_dir)
        model.save_pretrained_gguf(
            gguf_dir,
            text_tokenizer,
            quantization_method=["q4_k_m", "q8_0"],
        )

    log.info("Finished %s fine-tuning cleanly.", recipe.short_name)


def build_cli_parser(recipe: FinetuneRecipe, description: str) -> argparse.ArgumentParser:
    """Create a model-parameterized CLI parser for a training script."""
    default_effective = recipe.batch_size * recipe.grad_accum_steps
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--model-id", type=str, default=recipe.model_id, help=f"HF model ID (default: {recipe.model_id}).")
    p.add_argument("--data", type=str, default="merged_dataset.jsonl", help="Path to OpenAI-format JSONL dataset (default: merged_dataset.jsonl).")
    p.add_argument("--epochs", type=int, default=recipe.num_epochs, help=f"Training epochs (default: {recipe.num_epochs}).")
    p.add_argument("--max-steps", type=int, default=None, help="Optional fixed max optimizer steps (overrides --epochs when set).")
    p.add_argument("--lr", type=float, default=recipe.learning_rate, help=f"Peak learning rate (default: {recipe.learning_rate}).")
    p.add_argument("--batch-size", type=int, default=recipe.batch_size, help=f"Manual per-device batch size when --no-auto-batch-size is set (default: {recipe.batch_size}).")
    p.add_argument("--grad-accum", type=int, default=recipe.grad_accum_steps, help=f"Manual gradient accumulation steps when --no-auto-batch-size is set (default: {recipe.grad_accum_steps}).")
    p.add_argument("--auto-batch-size", action=argparse.BooleanOptionalAction, default=True, help="Automatically probe GPU VRAM and pick largest safe batch size (default: enabled).")
    p.add_argument("--effective-batch-size", type=int, default=default_effective, help=f"Target effective batch size preserved via grad_accum during auto probing (default: {default_effective}).")
    p.add_argument("--max-batch-size", type=int, default=16, help="Upper bound per-device batch size tested by auto probing (default: 16).")
    p.add_argument("--gpu-data", action=argparse.BooleanOptionalAction, default=True, help="Preload tokenized int32 dataset buffers onto GPU VRAM when headroom allows (default: enabled).")
    p.add_argument("--max-seq-length", type=int, default=recipe.max_seq_length, help=f"Maximum context tokens (default: {recipe.max_seq_length}).")
    p.add_argument("--lora-rank", type=int, default=recipe.lora_rank, help=f"LoRA rank r (default: {recipe.lora_rank}).")
    p.add_argument("--lora-alpha", type=int, default=recipe.lora_alpha, help=f"LoRA alpha (default: {recipe.lora_alpha}).")
    p.add_argument("--save-steps", type=int, default=recipe.save_steps, help=f"Savepoint & eval interval in steps (default: {recipe.save_steps}).")
    p.add_argument("--val-fraction", type=float, default=recipe.val_fraction, help=f"Stratified validation fraction (default: {recipe.val_fraction}).")
    p.add_argument("--test-fraction", type=float, default=recipe.test_fraction, help=f"Stratified held-out test fraction (default: {recipe.test_fraction}).")
    p.add_argument("--seed", type=int, default=recipe.seed, help=f"Random seed (default: {recipe.seed}).")
    p.add_argument("--output-dir", type=str, default=recipe.output_dir, help=f"Adapter output directory (default: {recipe.output_dir}).")
    p.add_argument("--merged-dir", type=str, default=recipe.merged_dir, help=f"Merged 16-bit output directory (default: {recipe.merged_dir}).")
    p.add_argument("--resume-from", type=str, default="auto", help="Checkpoint path to resume from, or 'auto' for latest in output-dir (default: auto).")
    p.add_argument("--no-resume", "--fresh", dest="no_resume", action="store_true", default=False, help="Ignore existing checkpoints in output-dir and start from step 0.")
    p.add_argument("--no-4bit", action="store_true", default=False, help="Disable 4-bit QLoRA and run BF16 LoRA ablation instead.")
    p.add_argument("--train-full-prompt", action="store_true", default=False, help="Compute loss on system/user/tool turns as well (disables assistant-only masking).")
    p.add_argument("--merge", action="store_true", default=False, help="Merge LoRA adapter into 16-bit weights after training.")
    p.add_argument("--gguf", action="store_true", default=False, help="Export GGUF quantisations (q4_k_m, q8_0) after training.")
    p.add_argument("--wandb", action="store_true", default=False, help="Log training metrics to Weights & Biases.")
    p.add_argument("--dry-run-data", action="store_true", default=False, help="Validate dataset, sanitization, and stratified splits without GPU or model download.")
    return p
