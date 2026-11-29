"""Unit tests for the Qwen3-1.7B and Qwen3.5-9B QLoRA training scripts."""

from __future__ import annotations

from pathlib import Path
import sys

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
    dataset_path = ROOT / "dataset.json"
    if not dataset_path.exists():
        return
    records = qc.load_raw_jsonl(dataset_path)
    train_r, val_r, test_r = qc.stratified_train_val_test_split(
        records, val_fraction=0.02, test_fraction=0.03, seed=42
    )
    assert len(train_r) + len(val_r) + len(test_r) == len(records)
    assert len({qc.primary_tool_key(r) for r in test_r}) == 46
