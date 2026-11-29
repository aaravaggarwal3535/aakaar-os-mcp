"""Unit tests for the Qwen3-1.7B and Qwen3.5-9B QLoRA training scripts."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from finetune_qwen3_1_7b import QWEN3_1_7B_RECIPE
from finetune_qwen3_5_9b import QWEN3_5_9B_RECIPE
import qlora_common as qc


class _DummyLinear:
    """Stub mimicking nn.Linear class name without importing torch."""


class _DummyLinear4bit:
    """Stub mimicking bitsandbytes Linear4bit class name."""


_DummyLinear.__name__ = "Linear"
_DummyLinear4bit.__name__ = "Linear4bit"


class _DummyHybridModel:
    """Minimal module tree mimicking Qwen3.5 hybrid text + vision layers."""

    def named_modules(self):
        lin = _DummyLinear()
        lin4 = _DummyLinear4bit()
        return [
            ("model.embed_tokens", lin),
            ("model.visual.blocks.0.attn.qkv", lin),
            ("model.visual.merger.mlp.0", lin),
            ("model.language_model.layers.0.linear_attn.in_proj_qkv", lin4),
            ("model.language_model.layers.0.linear_attn.in_proj_z", lin4),
            ("model.language_model.layers.0.linear_attn.in_proj_b", lin4),
            ("model.language_model.layers.0.linear_attn.in_proj_a", lin4),
            ("model.language_model.layers.0.linear_attn.out_proj", lin4),
            ("model.language_model.layers.3.self_attn.q_proj", lin4),
            ("model.language_model.layers.3.self_attn.k_proj", lin4),
            ("model.language_model.layers.3.self_attn.v_proj", lin4),
            ("model.language_model.layers.3.self_attn.o_proj", lin4),
            ("model.language_model.layers.3.mlp.gate_proj", lin4),
            ("model.language_model.layers.3.mlp.up_proj", lin4),
            ("model.language_model.layers.3.mlp.down_proj", lin4),
            ("lm_head", lin),
        ]


def test_recipes_have_matched_research_baseline() -> None:
    assert QWEN3_1_7B_RECIPE.load_in_4bit is True
    assert QWEN3_5_9B_RECIPE.load_in_4bit is True
    assert QWEN3_1_7B_RECIPE.seed == QWEN3_5_9B_RECIPE.seed == 42
    assert (
        QWEN3_1_7B_RECIPE.batch_size * QWEN3_1_7B_RECIPE.grad_accum_steps
        == QWEN3_5_9B_RECIPE.batch_size * QWEN3_5_9B_RECIPE.grad_accum_steps
        == 16
    )
    assert QWEN3_5_9B_RECIPE.target_modules == "auto_text_linear"
    assert QWEN3_5_9B_RECIPE.text_only is True
    assert QWEN3_1_7B_RECIPE.text_only is False
    assert QWEN3_5_9B_RECIPE.min_vram_gb == 11.0
    assert QWEN3_5_9B_RECIPE.quantization_caveat is not None


def test_sanitize_messages_for_qwen_preserves_input_and_fixes_fields() -> None:
    raw_messages = [
        {"role": "user", "content": "Check brightness"},
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "display.get_configuration", "arguments": "{}"},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "name": "display.get_configuration", "content": "{}"},
    ]
    cleaned = qc.sanitize_messages_for_qwen(raw_messages)

    assert cleaned[0]["role"] == "system"
    assert cleaned[2]["content"] == ""
    assert cleaned[2]["tool_calls"][0]["function"]["arguments"] == {}
    # Ensure original list/dicts were not mutated
    assert "content" not in raw_messages[1]
    assert raw_messages[1]["tool_calls"][0]["function"]["arguments"] == "{}"


def test_discover_text_linear_modules_covers_hybrid_and_excludes_vision() -> None:
    modules = qc._discover_text_linear_modules(_DummyHybridModel())
    expected = {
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
    }
    assert set(modules) == expected
    assert "qkv" not in modules
    assert "lm_head" not in modules
    assert "embed_tokens" not in modules


def test_format_record_with_tokenizer_falls_back_if_thinking_unsupported() -> None:
    class _LegacyTokenizer:
        def apply_chat_template(self, messages, tools=None, tokenize=False, add_generation_prompt=False):
            return f"msgs={len(messages)} tools={len(tools or [])} gen={add_generation_prompt} tok={tokenize}"

    rec = {
        "messages": [{"role": "user", "content": "Hi"}],
        "tools": [{"type": "function", "function": {"name": "system.get_overview"}}],
    }
    rendered = qc.format_record_with_tokenizer(rec, _LegacyTokenizer(), disable_thinking=True)
    assert "msgs=2 tools=1 gen=False tok=False" == rendered


def test_filter_kwargs_for_callable() -> None:
    def _fn(a: int, b: str = "x"):
        return a, b

    filtered = qc._filter_kwargs_for_callable(_fn, {"a": 1, "b": "y", "unused": 99, "none_val": None})
    assert filtered == {"a": 1, "b": "y"}


def test_stratified_split_covers_all_records_without_overlap() -> None:
    dataset_path = ROOT / "merged_dataset.jsonl"
    if not dataset_path.exists():
        return
    records = qc.load_raw_jsonl(dataset_path)
    train_r, val_r, test_r = qc.stratified_train_val_test_split(
        records, val_fraction=0.02, test_fraction=0.03, seed=42
    )
    assert len(train_r) + len(val_r) + len(test_r) == len(records)
    assert len({qc.primary_tool_key(r) for r in test_r}) == 75


def test_resolve_resume_checkpoint(tmp_path: Path) -> None:
    assert qc.resolve_resume_checkpoint(tmp_path) is None

    (tmp_path / "checkpoint-50").mkdir()
    (tmp_path / "checkpoint-50" / "trainer_state.json").write_text("{}", encoding="utf-8")
    (tmp_path / "checkpoint-200").mkdir()
    (tmp_path / "checkpoint-200" / "trainer_state.json").write_text("{}", encoding="utf-8")
    # Incomplete checkpoint without trainer_state.json should be ignored
    (tmp_path / "checkpoint-999").mkdir()

    assert qc.resolve_resume_checkpoint(tmp_path) == str(tmp_path / "checkpoint-200")
    assert qc.resolve_resume_checkpoint(tmp_path, no_resume=True) is None
    assert qc.resolve_resume_checkpoint(tmp_path, resume_from=str(tmp_path / "checkpoint-50")) == str(
        tmp_path / "checkpoint-50"
    )
    with pytest.raises(FileNotFoundError):
        qc.resolve_resume_checkpoint(tmp_path, resume_from=str(tmp_path / "missing"))


def test_graceful_interrupt_callback_triggers_save_and_stop() -> None:
    class _DummyCallbackBase:
        pass

    class _FakeTrainer:
        def __init__(self) -> None:
            self.callbacks = []

        def add_callback(self, cb) -> None:
            self.callbacks.append(cb)

    class _Control:
        should_save = False
        should_training_stop = False

    class _State:
        global_step = 137

    trainer = _FakeTrainer()
    cb, restore = qc._install_graceful_interrupt_callback(trainer, _DummyCallbackBase)
    try:
        ctrl = _Control()
        cb.on_step_end(None, _State(), ctrl)
        assert ctrl.should_save is False
        assert ctrl.should_training_stop is False

        cb.interrupted = True
        cb.on_step_end(None, _State(), ctrl)
        assert ctrl.should_save is True
        assert ctrl.should_training_stop is True
    finally:
        restore()


def test_cli_savepoint_defaults() -> None:
    assert QWEN3_1_7B_RECIPE.save_steps == QWEN3_5_9B_RECIPE.save_steps == 100
    parser = qc.build_cli_parser(QWEN3_1_7B_RECIPE, "test")
    parsed = parser.parse_args(["--save-steps", "50", "--no-resume", "--max-steps", "10"])
    assert parsed.data == "merged_dataset.jsonl"
    assert qc.build_cli_parser(QWEN3_5_9B_RECIPE, "test9b").parse_args([]).data == "merged_dataset.jsonl"
    assert parsed.save_steps == 50
    assert parsed.no_resume is True
    assert parsed.resume_from == "auto"
    assert parsed.max_steps == 10
    assert parsed.auto_batch_size is True
    assert parsed.gpu_data is True
    assert parsed.effective_batch_size == 16
    assert parsed.max_batch_size == 16

    disabled = parser.parse_args(["--no-auto-batch-size", "--no-gpu-data", "--max-batch-size", "32"])
    assert disabled.auto_batch_size is False
    assert disabled.gpu_data is False
    assert disabled.max_batch_size == 32


def test_compute_packed_spans_and_collator_with_real_torch() -> None:
    torch = pytest.importorskip("torch")
    seqs = [[10, 20, 30], [40, 50, 60, 70, 80]]
    lbls = [[-100, 20, 30], [-100, -100, 60, 70, 80]]
    flat_ids, starts, ends, lengths = qc.compute_packed_spans(seqs)
    flat_lbls, _, _, _ = qc.compute_packed_spans(lbls)

    assert lengths == [3, 5]
    collator = qc.TensorStoreDataCollator(
        flat_input_ids=torch.tensor(flat_ids, dtype=torch.int32),
        flat_labels=torch.tensor(flat_lbls, dtype=torch.int32),
        starts=starts,
        ends=ends,
        lengths=lengths,
        pad_token_id=999,
        max_seq_length=32,
        torch_mod=torch,
        pad_to_multiple_of=8,
    )
    batch = collator([{"sample_idx": 0}, {"sample_idx": 1}])
    assert batch["input_ids"].shape == (2, 8)
    assert batch["input_ids"][0].tolist() == [10, 20, 30, 999, 999, 999, 999, 999]
    assert batch["attention_mask"][0].tolist() == [1, 1, 1, 0, 0, 0, 0, 0]
    assert batch["labels"][0].tolist() == [-100, 20, 30, -100, -100, -100, -100, -100]
    assert batch["labels"][1][:5].tolist() == [-100, -100, 60, 70, 80]


def test_select_batch_and_grad_accum_preserves_effective_batch() -> None:
    assert qc.select_batch_and_grad_accum(1, 16) == (1, 16)
    assert qc.select_batch_and_grad_accum(4, 16) == (4, 4)
    assert qc.select_batch_and_grad_accum(8, 16) == (8, 2)
    assert qc.select_batch_and_grad_accum(16, 16) == (16, 1)
    assert qc.select_batch_and_grad_accum(32, 16) == (32, 1)


def test_estimate_worst_seq_length_bounds_and_samples() -> None:
    seen: list[str] = []

    def _mock_tok(text: str, add_special_tokens: bool = True):
        assert add_special_tokens is False
        seen.append(text)
        return {"input_ids": list(range(len(text)))}

    texts = ["a" * 10, "b" * 50, "c" * 300, "d" * 200]
    assert qc._estimate_worst_seq_length(texts, _mock_tok, max_seq_length=256, sample_longest=2) == 256
    assert seen == ["c" * 300, "d" * 200]
    assert qc._estimate_worst_seq_length(texts, _mock_tok, max_seq_length=512, sample_longest=2) == 300
    assert qc._estimate_worst_seq_length([], _mock_tok, max_seq_length=128) == 128


def test_project_next_batch_vram_guards_windows_shared_ram_spill() -> None:
    gb = 1024**3
    # Fewer than 2 observations never skips.
    assert qc.project_next_batch_vram([int(2.1 * gb)], max_allowed_bytes=int(5.9 * gb)) is None
    # bs=2 (2.68 GB) -> bs=4 (3.58 GB) projects bs=8 at ~5.38 GB (< 5.89 * 1.15).
    assert qc.project_next_batch_vram([int(2.68 * gb), int(3.58 * gb)], int(5.89 * gb)) is None
    # bs=4 (3.58 GB) -> bs=8 (5.49 GB) projects bs=16 at ~9.31 GB (> 5.89 * 1.15).
    projected = qc.project_next_batch_vram([int(3.58 * gb), int(5.49 * gb)], int(5.89 * gb))
    assert projected is not None and projected > int(9.0 * gb)
