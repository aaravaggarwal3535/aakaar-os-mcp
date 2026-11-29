#!/usr/bin/env python3
"""Compare Original Base Models vs. Fine-Tuned Model on Live Aakaar OS MCP Tool Calling.

Connects directly to the Aakaar OS FastMCP server (``aakaar_os.server:mcp``),
discovers all live MCP tools, presents the prompt + candidate MCP schemas to each
model under matched deterministic settings, executes any emitted tool call against
the live MCP server, runs a Turn-2 grounded response pass, and scores accuracy.

Default comparison targets:
    1. ``original-1.7b``  — Base ``Qwen/Qwen3-1.7B`` (4-bit QLoRA base weights)
    2. ``finetuned-1.7b`` — Fine-tuned adapter from ``outputs/qwen3-1.7b-run-test``
    3. ``original-9b``    — Base ``qwen3.5:9b`` via Ollama (auto if cached) or HF
"""

from __future__ import annotations

import argparse
import asyncio
from collections import defaultdict
from dataclasses import asdict, dataclass
import gc
import json
import logging
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "src"
SCRIPTS_DIR = Path(__file__).resolve().parent
for _path in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from qlora_common import (  # noqa: E402
    DEFAULT_SYSTEM_PROMPT,
    load_raw_jsonl,
    primary_tool_key,
    resolve_resume_checkpoint,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("aakaar-mcp-compare")

DEFAULT_PROMPT = "Check my CPU and RAM usage right now."
DEFAULT_EXPECTED_TOOL = "system.get_resource_usage"
DEFAULT_EXPECTED_ARGS: dict[str, Any] = {"metrics": ["cpu", "memory"]}

_DOMAIN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "ram": ("memory", "mem", "swap"),
    "memory": ("ram", "swap"),
    "cpu": ("processor", "load", "resource", "utilization"),
    "disk": ("storage", "space", "filesystem", "drive"),
    "storage": ("disk", "space", "mount"),
    "screen": ("display", "monitor", "brightness", "capture"),
    "brightness": ("display", "backlight"),
    "sound": ("audio", "volume", "mute", "speaker"),
    "volume": ("audio", "sound", "mute"),
    "wifi": ("network", "wireless", "ssid"),
    "internet": ("network", "connection"),
    "app": ("application", "apps", "launch", "open"),
    "file": ("files", "document", "folder", "directory"),
    "folder": ("directory", "files"),
    "process": ("processes", "pid", "app", "resource"),
    "battery": ("power", "charge", "energy"),
    "temp": ("thermal", "temperature", "heat"),
    "temperature": ("thermal", "temp", "fan"),
}

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)
_XML_FN_RE = re.compile(r"<function=([^>\s]+)>\s*(.*?)\s*</function>", re.DOTALL)
_XML_PARAM_RE = re.compile(r"<parameter=([^>\s]+)>\s*(.*?)\s*</parameter>", re.DOTALL)


@dataclass(frozen=True)
class EvalCase:
    """One prompt + ground-truth tool-calling expectation."""

    case_id: str
    prompt: str
    expected_tool: str | None
    expected_args: dict[str, Any] | None = None
    expected_answer_keywords: tuple[str, ...] = ()
    required_tool_hints: tuple[str, ...] = ()
    opaque_arg_keys: tuple[str, ...] = ()


_OPAQUE_HANDLE_PREFIXES = (
    "fh_",
    "dh_",
    "proc_",
    "win_",
    "conn_",
    "bt_",
    "vpn_",
    "mpris_",
    "trash_",
    "job-",
    "op_",
)


DEFAULT_BENCHMARK_CASES: tuple[EvalCase, ...] = (
    EvalCase(
        case_id="cpu_ram_usage",
        prompt=DEFAULT_PROMPT,
        expected_tool="system.get_resource_usage",
        expected_args={"metrics": ["cpu", "memory"]},
        expected_answer_keywords=("cpu", "memory"),
    ),
    EvalCase(
        case_id="display_brightness",
        prompt="Set the brightness of eDP-1 to 60 percent.",
        expected_tool="display.set_brightness",
        expected_args={"display_id": "eDP-1", "brightness_percent": 60},
    ),
    EvalCase(
        case_id="audio_mute",
        prompt="Mute the audio output right now.",
        expected_tool="audio.set_mute",
        expected_args={"muted": True},
    ),
    EvalCase(
        case_id="files_search",
        prompt="Find files matching budget-2026 in my workspace.",
        expected_tool="files.search",
        expected_args={"query": "budget-2026"},
    ),
    EvalCase(
        case_id="wifi_toggle",
        prompt="Turn on Wi-Fi.",
        expected_tool="network.set_wifi_enabled",
        expected_args={"enabled": True},
    ),
    EvalCase(
        case_id="battery_status",
        prompt="Check my laptop battery percentage and charging state.",
        expected_tool="system.get_battery_status",
        expected_args={},
    ),
)


def strip_thinking(text: str) -> str:
    """Remove Qwen `<think>...</think>` blocks from model output."""
    cleaned = _THINK_RE.sub("", text)
    if "<think>" in cleaned and "</think>" not in cleaned:
        cleaned = cleaned.split("<think>", 1)[0]
    return cleaned.strip()


def _coerce_param_value(raw_val: str, schema_type: str | None) -> Any:
    text = raw_val.strip()
    if schema_type == "string":
        if len(text) >= 2 and text[0] == text[-1] == '"':
            try:
                parsed = json.loads(text)
                if isinstance(parsed, str):
                    return parsed
            except json.JSONDecodeError:
                pass
        return text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        if schema_type == "boolean":
            low = text.lower()
            if low in ("true", "false"):
                return low == "true"
        return text


def parse_tool_calls(
    text: str,
    tool_schemas: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Parse `<tool_call>` blocks in either Qwen3 JSON or Qwen3.5 XML format."""
    calls: list[dict[str, Any]] = []
    for block in _TOOL_CALL_RE.findall(text):
        stripped = block.strip()
        if not stripped:
            continue

        # Qwen3.5 XML format: <function=name><parameter=k>v</parameter></function>
        xml_matches = _XML_FN_RE.findall(stripped)
        if xml_matches:
            for fn_name, fn_body in xml_matches:
                fn_name = fn_name.strip()
                props = (
                    (tool_schemas or {})
                    .get(fn_name, {})
                    .get("parameters", {})
                    .get("properties", {})
                )
                args: dict[str, Any] = {}
                for param_name, param_raw in _XML_PARAM_RE.findall(fn_body):
                    key = param_name.strip()
                    p_schema = props.get(key, {}) if isinstance(props, dict) else {}
                    args[key] = _coerce_param_value(param_raw, p_schema.get("type"))
                calls.append({"name": fn_name, "arguments": args})
            continue

        # Qwen3 JSON format: {"name": "...", "arguments": {...}}
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and payload.get("name"):
            raw_args = payload.get("arguments")
            if isinstance(raw_args, str):
                try:
                    raw_args = json.loads(raw_args)
                except json.JSONDecodeError:
                    raw_args = {}
            if not isinstance(raw_args, dict):
                raw_args = {}
            calls.append({"name": str(payload["name"]), "arguments": raw_args})
    return calls


def _tokenize_keywords(text: str) -> set[str]:
    base = {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) > 1}
    expanded = set(base)
    for tok in base:
        expanded.update(_DOMAIN_SYNONYMS.get(tok, ()))
    return expanded


def _compact_tool_schema(tool_def: dict[str, Any]) -> dict[str, Any]:
    fn = dict(tool_def["function"])
    desc = str(fn.get("description") or "").strip()
    if desc:
        first_para = desc.split("\n\n", 1)[0].strip()
        when_match = re.search(r"When to use:\s*([^\n]+)", desc)
        if when_match and when_match.group(1) not in first_para:
            fn["description"] = f"{first_para}\nWhen to use: {when_match.group(1).strip()}"
        else:
            fn["description"] = first_para
    return {"type": "function", "function": fn}


def select_candidate_tools(
    query: str,
    all_tools: list[dict[str, Any]],
    top_k: int = 5,
    compact: bool = False,
    required_tool_names: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Rank live MCP tools by query relevance and keep top-K (or all if top_k <= 0)."""
    if top_k <= 0 or top_k >= len(all_tools):
        selected = all_tools
    else:
        q_raw = {tok for tok in re.findall(r"[a-z0-9]+", query.lower()) if len(tok) > 1}
        q_exp = _tokenize_keywords(query)
        scored: list[tuple[float, int, dict[str, Any]]] = []
        by_name = {t["function"]["name"]: t for t in all_tools}
        selected: list[dict[str, Any]] = []
        seen_names: set[str] = set()
        for rname in required_tool_names:
            if rname in by_name and rname not in seen_names:
                selected.append(by_name[rname])
                seen_names.add(rname)

        for idx, tool in enumerate(all_tools):
            fn = tool["function"]
            if fn["name"] in seen_names:
                continue
            name_toks = set(re.findall(r"[a-z0-9]+", fn["name"].lower()))
            desc_first = str(fn.get("description") or "").split("\n\n", 1)[0]
            desc_toks = set(re.findall(r"[a-z0-9]+", desc_first.lower()))
            prop_toks: set[str] = set()
            for pname, pmeta in fn.get("parameters", {}).get("properties", {}).items():
                prop_toks.update(re.findall(r"[a-z0-9]+", str(pname).lower()))
                if isinstance(pmeta, dict) and pmeta.get("description"):
                    prop_toks.update(re.findall(r"[a-z0-9]+", str(pmeta["description"]).lower()))

            score = (
                4.0 * len(q_raw & name_toks)
                + 2.0 * len((q_exp - q_raw) & name_toks)
                + 2.5 * len(q_raw & desc_toks)
                + 1.5 * len((q_exp - q_raw) & desc_toks)
                + 1.0 * len(q_exp & prop_toks)
            )
            scored.append((score, -idx, tool))

        scored.sort(reverse=True)
        remaining = max(0, top_k - len(selected))
        selected.extend(item[2] for item in scored[:remaining])
        if len(selected) > top_k:
            selected = selected[:top_k]

    return [_compact_tool_schema(t) for t in selected] if compact else list(selected)


def resolve_finetuned_target(path_or_dir: str | Path) -> str | None:
    """Resolve an adapter directory or its latest valid ``checkpoint-<step>``."""
    target = Path(path_or_dir)
    if (target / "adapter_config.json").is_file():
        return str(target)
    return resolve_resume_checkpoint(target, no_resume=False)


def _match_expected_args(
    actual: dict[str, Any],
    expected: dict[str, Any] | None,
    opaque_keys: tuple[str, ...] = (),
) -> bool:
    if not expected:
        return True
    opaque_set = set(opaque_keys)
    for key, exp_val in expected.items():
        if key not in actual:
            return False
        act_val = actual[key]
        if key in opaque_set:
            if not isinstance(act_val, str) or not act_val.strip():
                return False
            continue
        if isinstance(exp_val, list) and isinstance(act_val, list):
            act_norm = {str(x).lower() for x in act_val}
            if not all(str(x).lower() in act_norm for x in exp_val):
                return False
        elif isinstance(exp_val, str) and isinstance(act_val, str):
            if exp_val.lower() not in act_val.lower():
                return False
        elif act_val != exp_val:
            return False
    return True


def _is_hollow_not_found(
    mcp_payload: dict[str, Any] | None,
    correct_tool: bool,
    valid_args: bool,
) -> bool:
    if not (correct_tool and valid_args and isinstance(mcp_payload, dict)):
        return False
    err = mcp_payload.get("error")
    return isinstance(err, dict) and err.get("code") == "NOT_FOUND"


def score_case_result(
    case: EvalCase,
    tool_calls: list[dict[str, Any]],
    mcp_status: str | None,
    mcp_payload: dict[str, Any] | None,
    final_answer: str,
    mcp_checked: bool = True,
) -> dict[str, Any]:
    """Compute granular end-to-end tool-calling accuracy checks for one prompt."""
    emitted_call = len(tool_calls) > 0
    first_call = tool_calls[0] if emitted_call else None

    if case.expected_tool is None:
        # Expect direct answer / confirmation / refusal with no tool invocation.
        clean_final = strip_thinking(final_answer)
        no_call = not emitted_call
        checks: dict[str, bool] = {
            "emitted_tool_call": no_call,
            "correct_tool": no_call,
            "valid_args": no_call,
            "mcp_executed_ok": no_call,
        }
        if mcp_checked:
            checks["grounded_final_answer"] = no_call and bool(clean_final)
    else:
        correct_tool = bool(first_call and first_call["name"] == case.expected_tool)
        valid_args = bool(
            first_call
            and isinstance(first_call.get("arguments"), dict)
            and _match_expected_args(first_call["arguments"], case.expected_args, case.opaque_arg_keys)
        )
        mcp_ok = (mcp_status == "success" and isinstance(mcp_payload, dict)) or _is_hollow_not_found(
            mcp_payload, correct_tool, valid_args
        )
        checks = {
            "emitted_tool_call": emitted_call,
            "correct_tool": correct_tool,
            "valid_args": valid_args,
            "mcp_executed_ok": mcp_ok,
        }
        if mcp_checked:
            clean_final = strip_thinking(final_answer)
            grounded = bool(clean_final) and mcp_ok
            if grounded and mcp_payload:
                nums = re.findall(r"\b\d+(?:\.\d+)?\b", json.dumps(mcp_payload.get("data", {})))
                if nums:
                    grounded = any(n in clean_final for n in nums)
            checks["grounded_final_answer"] = grounded

    passed = sum(1 for v in checks.values() if v)
    return {
        "checks": checks,
        "rubric_passed": passed,
        "rubric_total": len(checks),
        "rubric_score_pct": round(100.0 * passed / len(checks), 1),
        "strict_pass": all(checks.values()),
    }


def _open_mcp_client(transport: str):
    from fastmcp import Client

    if transport == "stdio":
        from fastmcp.client.transports import StdioTransport

        return Client(StdioTransport(command=sys.executable, args=["-m", "aakaar_os.server"]))
    from aakaar_os.server import mcp

    return Client(mcp)


async def fetch_mcp_tools(transport: str = "in_memory") -> list[dict[str, Any]]:
    """Connect to the Aakaar OS MCP server and return all live tool schemas."""
    async with _open_mcp_client(transport) as client:
        tools = await client.list_tools()
        converted: list[dict[str, Any]] = []
        for t in tools:
            schema = getattr(t, "input_schema", None)
            if schema is None:
                schema = getattr(t, "inputSchema", {})
            converted.append(
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description or "",
                        "parameters": schema,
                    },
                }
            )
        return converted


async def call_mcp_tool(
    tool_name: str,
    arguments: dict[str, Any],
    transport: str = "in_memory",
) -> tuple[bool, dict[str, Any] | None, str]:
    """Execute one tool call on the live MCP server and parse the ToolResult."""
    try:
        async with _open_mcp_client(transport) as client:
            result = await client.call_tool(tool_name, arguments)
            payload = result.structured_content
            if payload is None and getattr(result, "content", None):
                raw_txt = result.content[0].text
                try:
                    payload = json.loads(raw_txt)
                except json.JSONDecodeError:
                    payload = None
            raw = json.dumps(payload, ensure_ascii=False) if payload is not None else str(result)
            return bool(result.is_error), payload if isinstance(payload, dict) else None, raw
    except Exception as exc:
        err_payload = {"status": "error", "error": {"message": str(exc)}}
        return True, err_payload, json.dumps(err_payload)


def _format_hf_prompt(
    tokenizer: Any,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
) -> str:
    template = getattr(tokenizer, "chat_template", "") or ""
    kwargs: dict[str, Any] = {
        "tokenize": False,
        "add_generation_prompt": True,
    }
    if tools:
        kwargs["tools"] = tools
    # Qwen3.5 XML templates place <think></think> before every tool_call and
    # support enable_thinking=False cleanly; Qwen3 JSON templates only emit
    # <think></think> on final non-tool responses, so omit it there.
    if "<function=" in template:
        kwargs["enable_thinking"] = False
    try:
        return tokenizer.apply_chat_template(messages, **kwargs)
    except TypeError:
        kwargs.pop("enable_thinking", None)
        return tokenizer.apply_chat_template(messages, **kwargs)


def _has_hf_safetensors_cached(model_id: str) -> bool:
    cache_name = f"models--{model_id.replace('/', '--')}"
    snap_dir = Path.home() / ".cache" / "huggingface" / "hub" / cache_name / "snapshots"
    return snap_dir.is_dir() and any(snap_dir.rglob("*.safetensors"))


def _has_ollama_model(model_tag: str) -> bool:
    if shutil.which("ollama") is None:
        return False
    try:
        proc = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return False
        for line in proc.stdout.splitlines()[1:]:
            if line.split() and line.split()[0] == model_tag:
                return True
    except Exception:
        return False
    return False


def _ollama_chat(
    model_tag: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    max_new_tokens: int,
    keep_alive: str | int = "5m",
    url: str = "http://127.0.0.1:11434/api/chat",
) -> tuple[str, list[dict[str, Any]], int]:
    payload: dict[str, Any] = {
        "model": model_tag,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": keep_alive,
        "options": {"temperature": 0.0, "num_predict": max_new_tokens, "num_ctx": 8192},
    }
    if tools:
        payload["tools"] = tools
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"Ollama returned HTTP {exc.code} at {url}: {detail or exc.reason}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Failed reaching Ollama at {url} ({exc}). Start Ollama or pass --9b-backend hf."
        ) from exc

    msg = body.get("message", {})
    content = str(msg.get("content") or "")
    gen_tokens = int(body.get("eval_count") or 0)
    native_calls: list[dict[str, Any]] = []
    for tc in msg.get("tool_calls") or []:
        fn = tc.get("function", {})
        if fn.get("name"):
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            native_calls.append({"name": str(fn["name"]), "arguments": args if isinstance(args, dict) else {}})
    if not native_calls and content:
        native_calls = parse_tool_calls(content)
    return content, native_calls, gen_tokens


def _unload_ollama_model(model_tag: str, url: str = "http://127.0.0.1:11434/api/generate") -> None:
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"model": model_tag, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception:
        pass


def _release_cuda(model: Any, tokenizer: Any, torch_mod: Any) -> None:
    del model, tokenizer
    gc.collect()
    if torch_mod is not None and torch_mod.cuda.is_available():
        torch_mod.cuda.empty_cache()
        if hasattr(torch_mod.cuda, "ipc_collect"):
            torch_mod.cuda.ipc_collect()


def _build_case_result_entry(
    case: EvalCase,
    candidates: list[dict[str, Any]],
    raw_turn1: str,
    tool_calls: list[dict[str, Any]],
    mcp_status: str | None,
    mcp_payload: dict[str, Any] | None,
    final_raw: str,
    latency_s: float,
    turn1_latency_s: float,
    gen_tokens: int,
    mcp_checked: bool,
) -> dict[str, Any]:
    scores = score_case_result(case, tool_calls, mcp_status, mcp_payload, final_raw, mcp_checked=mcp_checked)
    return {
        "case_id": case.case_id,
        "expected_tool": case.expected_tool or "__no_tool__",
        "prompt": case.prompt,
        "candidate_tools": [t["function"]["name"] for t in candidates],
        "raw_turn1": raw_turn1.strip(),
        "parsed_tool_calls": tool_calls,
        "mcp_status": mcp_status,
        "mcp_response": mcp_payload,
        "final_answer": strip_thinking(final_raw),
        "latency_s": round(latency_s, 3),
        "turn1_latency_s": round(turn1_latency_s, 3),
        "gen_tokens": int(gen_tokens),
        "tok_per_s": round(gen_tokens / latency_s, 1) if latency_s > 0 else 0.0,
        **scores,
    }


def _evaluate_hf_model(
    label: str,
    model_path: str,
    text_only: bool,
    cases: list[EvalCase],
    all_tools: list[dict[str, Any]],
    top_k_tools: int,
    compact_schemas: bool,
    transport: str,
    max_seq_length: int,
    max_new_tokens: int,
    skip_turn2: bool = False,
) -> dict[str, Any]:
    import torch
    from unsloth import FastLanguageModel

    log.info("[%s] Loading %s via Unsloth (4-bit, text_only=%s) ...", label, model_path, text_only)
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats(0)
    t_load0 = time.perf_counter()
    load_kwargs: dict[str, Any] = {
        "model_name": model_path,
        "max_seq_length": max_seq_length,
        "load_in_4bit": True,
        "dtype": None,
    }
    if text_only:
        load_kwargs["text_only"] = True
    model, tokenizer = FastLanguageModel.from_pretrained(**load_kwargs)
    FastLanguageModel.for_inference(model)
    tok = getattr(tokenizer, "tokenizer", tokenizer)
    load_s = round(time.perf_counter() - t_load0, 2)

    all_names = {t["function"]["name"] for t in all_tools}
    case_results: list[dict[str, Any]] = []
    eval_t0 = time.perf_counter()
    try:
        for idx, case in enumerate(cases, 1):
            candidates = select_candidate_tools(
                case.prompt,
                all_tools,
                top_k=top_k_tools,
                compact=compact_schemas,
                required_tool_names=case.required_tool_hints,
            )
            schema_map = {t["function"]["name"]: t["function"] for t in candidates}
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                {"role": "user", "content": case.prompt},
            ]
            t0 = time.perf_counter()
            prompt_1 = _format_hf_prompt(tokenizer, messages, candidates)
            inp_1 = tok(prompt_1, return_tensors="pt").to("cuda")
            in_len_1 = int(inp_1["input_ids"].shape[-1])
            with torch.inference_mode():
                out_1 = model.generate(**inp_1, max_new_tokens=max_new_tokens, do_sample=False)
            gen_toks = int(out_1[0].shape[-1] - in_len_1)
            raw_turn1 = tok.decode(out_1[0][in_len_1:], skip_special_tokens=False)
            turn1_s = time.perf_counter() - t0
            tool_calls = parse_tool_calls(raw_turn1, schema_map)

            mcp_status: str | None = None
            mcp_payload: dict[str, Any] | None = None
            final_raw = raw_turn1
            if tool_calls and tool_calls[0]["name"] in all_names:
                tc = tool_calls[0]
                is_err, mcp_payload, mcp_raw = asyncio.run(
                    call_mcp_tool(tc["name"], tc["arguments"], transport=transport)
                )
                mcp_status = "error" if is_err else (mcp_payload or {}).get("status", "unknown")
                if not skip_turn2:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_mcp_01",
                                    "type": "function",
                                    "function": {"name": tc["name"], "arguments": tc["arguments"]},
                                }
                            ],
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": "call_mcp_01",
                            "name": tc["name"],
                            "content": mcp_raw,
                        }
                    )
                    prompt_2 = _format_hf_prompt(tokenizer, messages, candidates)
                    inp_2 = tok(prompt_2, return_tensors="pt").to("cuda")
                    in_len_2 = int(inp_2["input_ids"].shape[-1])
                    with torch.inference_mode():
                        out_2 = model.generate(**inp_2, max_new_tokens=max_new_tokens, do_sample=False)
                    gen_toks += int(out_2[0].shape[-1] - in_len_2)
                    final_raw = tok.decode(out_2[0][in_len_2:], skip_special_tokens=True)

            total_s = time.perf_counter() - t0
            entry = _build_case_result_entry(
                case,
                candidates,
                raw_turn1,
                tool_calls,
                mcp_status,
                mcp_payload,
                final_raw,
                total_s,
                turn1_s,
                gen_toks,
                mcp_checked=not skip_turn2,
            )
            case_results.append(entry)
            if len(cases) > 5 and (idx % 10 == 0 or idx == len(cases)):
                strict_cnt = sum(1 for r in case_results if r["strict_pass"])
                log.info("[%s] %d/%d done (strict=%d/%d, last=%.2fs)", label, idx, len(cases), strict_cnt, idx, total_s)

        peak_vram_gb = round(torch.cuda.max_memory_allocated(0) / (1024**3), 2)
    finally:
        _release_cuda(model, tokenizer, torch)

    eval_total_s = round(time.perf_counter() - eval_t0, 2)
    return _summarize_model_run(label, f"hf:{model_path}", load_s, eval_total_s, peak_vram_gb, case_results)


def _evaluate_ollama_model(
    label: str,
    model_tag: str,
    cases: list[EvalCase],
    all_tools: list[dict[str, Any]],
    top_k_tools: int,
    compact_schemas: bool,
    transport: str,
    max_new_tokens: int,
    skip_turn2: bool = False,
) -> dict[str, Any]:
    log.info("[%s] Querying local Ollama model %s ...", label, model_tag)
    all_names = {t["function"]["name"] for t in all_tools}
    case_results: list[dict[str, Any]] = []
    eval_t0 = time.perf_counter()
    try:
        for idx, case in enumerate(cases, 1):
            candidates = select_candidate_tools(
                case.prompt,
                all_tools,
                top_k=top_k_tools,
                compact=compact_schemas,
                required_tool_names=case.required_tool_hints,
            )
            messages: list[dict[str, Any]] = [
                {"role": "system", "content": DEFAULT_SYSTEM_PROMPT},
                {"role": "user", "content": case.prompt},
            ]
            t0 = time.perf_counter()
            raw_turn1, tool_calls, gen_toks = _ollama_chat(
                model_tag, messages, candidates, max_new_tokens, keep_alive="5m"
            )
            turn1_s = time.perf_counter() - t0

            mcp_status: str | None = None
            mcp_payload: dict[str, Any] | None = None
            final_raw = raw_turn1
            if tool_calls and tool_calls[0]["name"] in all_names:
                tc = tool_calls[0]
                is_err, mcp_payload, mcp_raw = asyncio.run(
                    call_mcp_tool(tc["name"], tc["arguments"], transport=transport)
                )
                mcp_status = "error" if is_err else (mcp_payload or {}).get("status", "unknown")
                if not skip_turn2:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": raw_turn1 or "",
                            "tool_calls": [
                                {"function": {"name": tc["name"], "arguments": tc["arguments"]}}
                            ],
                        }
                    )
                    messages.append({"role": "tool", "tool_name": tc["name"], "content": mcp_raw})
                    final_raw, _, toks_2 = _ollama_chat(
                        model_tag, messages, candidates, max_new_tokens, keep_alive="5m"
                    )
                    gen_toks += toks_2

            total_s = time.perf_counter() - t0
            entry = _build_case_result_entry(
                case,
                candidates,
                raw_turn1,
                tool_calls,
                mcp_status,
                mcp_payload,
                final_raw,
                total_s,
                turn1_s,
                gen_toks,
                mcp_checked=not skip_turn2,
            )
            case_results.append(entry)
            if len(cases) > 5 and (idx % 10 == 0 or idx == len(cases)):
                strict_cnt = sum(1 for r in case_results if r["strict_pass"])
                log.info("[%s] %d/%d done (strict=%d/%d, last=%.2fs)", label, idx, len(cases), strict_cnt, idx, total_s)
    finally:
        _unload_ollama_model(model_tag)

    eval_total_s = round(time.perf_counter() - eval_t0, 2)
    return _summarize_model_run(label, f"ollama:{model_tag}", 0.0, eval_total_s, None, case_results)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = (len(sorted_vals) - 1) * pct
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - pos) + sorted_vals[hi] * (pos - lo)


def _summarize_model_run(
    label: str,
    source: str,
    load_s: float,
    eval_total_s: float,
    peak_vram_gb: float | None,
    case_results: list[dict[str, Any]],
) -> dict[str, Any]:
    n = max(1, len(case_results))
    lats = sorted(float(r["latency_s"]) for r in case_results)
    warm_lats = [float(r["latency_s"]) for r in case_results[1:]] if len(case_results) > 1 else lats
    tot_toks = sum(int(r.get("gen_tokens", 0)) for r in case_results)
    tot_case_s = sum(float(r["latency_s"]) for r in case_results)
    has_grounded = any("grounded_final_answer" in r["checks"] for r in case_results)
    grounded_pct = (
        round(100.0 * sum(1 for r in case_results if r["checks"].get("grounded_final_answer")) / n, 1)
        if has_grounded
        else None
    )
    return {
        "model": label,
        "source": source,
        "load_s": load_s,
        "eval_total_s": eval_total_s,
        "peak_vram_gb": peak_vram_gb,
        "cases": len(case_results),
        "tool_call_acc_pct": round(100.0 * sum(1 for r in case_results if r["checks"]["emitted_tool_call"]) / n, 1),
        "tool_name_acc_pct": round(100.0 * sum(1 for r in case_results if r["checks"]["correct_tool"]) / n, 1),
        "args_acc_pct": round(100.0 * sum(1 for r in case_results if r["checks"]["valid_args"]) / n, 1),
        "mcp_exec_acc_pct": round(100.0 * sum(1 for r in case_results if r["checks"]["mcp_executed_ok"]) / n, 1),
        "grounded_acc_pct": grounded_pct,
        "strict_e2e_acc_pct": round(100.0 * sum(1 for r in case_results if r["strict_pass"]) / n, 1),
        "avg_rubric_score_pct": round(sum(r["rubric_score_pct"] for r in case_results) / n, 1),
        "avg_latency_s": round(tot_case_s / n, 2),
        "warm_avg_latency_s": round(sum(warm_lats) / max(1, len(warm_lats)), 2),
        "p50_latency_s": round(_percentile(lats, 0.50), 2),
        "p95_latency_s": round(_percentile(lats, 0.95), 2),
        "gen_tokens_total": tot_toks,
        "tok_per_s": round(tot_toks / tot_case_s, 1) if tot_case_s > 0 else 0.0,
        "results": case_results,
    }


def _find_opaque_arg_keys(prompt: str, args: dict[str, Any] | None) -> tuple[str, ...]:
    if not args:
        return ()
    opaque: list[str] = []
    for k, v in args.items():
        if (
            isinstance(v, str)
            and (v.startswith(_OPAQUE_HANDLE_PREFIXES) or k.endswith("_handle"))
            and v not in prompt
        ):
            opaque.append(k)
    return tuple(opaque)


def _record_to_eval_case(case_id: str, rec: dict[str, Any]) -> EvalCase:
    msgs = rec.get("messages", [])
    user_msg = next((m["content"] for m in msgs if m.get("role") == "user"), "")
    asst_tc = next((m for m in msgs if m.get("role") == "assistant" and m.get("tool_calls")), None)
    exp_tool = None
    exp_args: dict[str, Any] | None = None
    if asst_tc:
        fn = asst_tc["tool_calls"][0].get("function", {})
        exp_tool = fn.get("name")
        exp_args = fn.get("arguments") if isinstance(fn.get("arguments"), dict) else None
    tool_hints = tuple(
        str(t.get("function", {}).get("name"))
        for t in (rec.get("tools") or [])
        if t.get("function", {}).get("name")
    )
    opaque_keys = _find_opaque_arg_keys(user_msg, exp_args)
    return EvalCase(
        case_id=case_id,
        prompt=user_msg,
        expected_tool=exp_tool,
        expected_args=exp_args,
        required_tool_hints=tool_hints,
        opaque_arg_keys=opaque_keys,
    )


def build_stratified_trained_cases(
    split_path: str | Path,
    per_tool: int = 1,
    limit: int | None = None,
) -> list[EvalCase]:
    """Select balanced unseen prompts covering all trained tools in ``test_split.jsonl``."""
    records = load_raw_jsonl(split_path)
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[primary_tool_key(rec)].append(rec)

    cases: list[EvalCase] = []
    for key in sorted(buckets):
        # Prefer self-contained prompts whose arguments do not rely on unseen handles.
        ordered = sorted(
            buckets[key],
            key=lambda r: len(_record_to_eval_case(key, r).opaque_arg_keys),
        )
        for j, rec in enumerate(ordered[: max(1, per_tool)]):
            cases.append(_record_to_eval_case(f"{key}#{j + 1}", rec))

    if limit is not None and limit > 0:
        return cases[:limit]
    return cases


def _load_eval_cases(args: argparse.Namespace) -> list[EvalCase]:
    if args.suite == "all_trained":
        split_file = args.test_split or str(Path(args.finetuned_1_7b) / "test_split.jsonl")
        return build_stratified_trained_cases(split_file, per_tool=args.per_tool, limit=args.limit)

    if args.test_split:
        rows = load_raw_jsonl(args.test_split)
        if args.limit and args.limit > 0:
            rows = rows[: args.limit]
        return [_record_to_eval_case(f"split_{idx}", rec) for idx, rec in enumerate(rows)]

    if args.suite == "benchmark":
        return list(DEFAULT_BENCHMARK_CASES)

    expected_args = DEFAULT_EXPECTED_ARGS if args.prompt == DEFAULT_PROMPT else None
    expected_tool = args.expected_tool if args.prompt == DEFAULT_PROMPT else (args.expected_tool or None)
    return [EvalCase("user_prompt", args.prompt, expected_tool, expected_args)]


def _print_comparison_report(summaries: list[dict[str, Any]], verbose: bool = False) -> None:
    print("\n" + "=" * 102)
    print("AAKAAR OS MCP — ACCURACY MATRIX")
    print("=" * 102)
    print(
        f"{'Model':<16} {'Cases':>5} {'Call%':>7} {'Tool%':>7} {'Args%':>7} "
        f"{'MCP%':>7} {'Ground%':>8} {'Rubric%':>8} {'Strict%':>8}"
    )
    print("-" * 102)
    for s in summaries:
        g_str = f"{s['grounded_acc_pct']:>6.1f}%" if s["grounded_acc_pct"] is not None else "   N/A "
        print(
            f"{s['model']:<16} "
            f"{s['cases']:>5} "
            f"{s['tool_call_acc_pct']:>6.1f}% "
            f"{s['tool_name_acc_pct']:>6.1f}% "
            f"{s['args_acc_pct']:>6.1f}% "
            f"{s['mcp_exec_acc_pct']:>6.1f}% "
            f" {g_str} "
            f"{s['avg_rubric_score_pct']:>7.1f}% "
            f"{s['strict_e2e_acc_pct']:>7.1f}%"
        )

    print("\n" + "=" * 102)
    print("AAKAAR OS MCP — SPEED & RESOURCE MATRIX")
    print("=" * 102)
    print(
        f"{'Model':<16} {'ColdLoad':>9} {'TotalEval':>10} {'AvgLat':>8} "
        f"{'WarmAvg':>8} {'P50Lat':>8} {'P95Lat':>8} {'Tok/s':>8} {'VRAM':>8}"
    )
    print("-" * 102)
    for s in summaries:
        vram_str = f"{s['peak_vram_gb']:.2f}GB" if s["peak_vram_gb"] is not None else "Ollama"
        print(
            f"{s['model']:<16} "
            f"{s['load_s']:>8.2f}s "
            f"{s['eval_total_s']:>9.2f}s "
            f"{s['avg_latency_s']:>7.2f}s "
            f"{s['warm_avg_latency_s']:>7.2f}s "
            f"{s['p50_latency_s']:>7.2f}s "
            f"{s['p95_latency_s']:>7.2f}s "
            f"{s['tok_per_s']:>8.1f} "
            f"{vram_str:>8}"
        )

    if verbose or all(s["cases"] <= 6 for s in summaries):
        print("\n--- Per-Case Model Details ---")
        for s in summaries:
            for res in s["results"]:
                print(
                    f"\n[{s['model']}] ({res['case_id']}) score={res['rubric_passed']}/{res['rubric_total']} "
                    f"({res['rubric_score_pct']}%) lat={res['latency_s']:.2f}s"
                )
                print(f"  Prompt        : {res['prompt']}")
                print(f"  MCP candidates: {res['candidate_tools']}")
                print(f"  Parsed call   : {res['parsed_tool_calls']} (mcp={res['mcp_status']})")
                print(f"  Final answer  : {res['final_answer'][:220]}")
    else:
        print("\n--- Sample Failures per Model (see JSON report for all cases) ---")
        for s in summaries:
            fails = [r for r in s["results"] if not r["strict_pass"]]
            print(f"\n[{s['model']}] {len(fails)}/{s['cases']} non-strict cases:")
            for res in fails[:8]:
                got_tool = res["parsed_tool_calls"][0]["name"] if res["parsed_tool_calls"] else "<none>"
                got_args = res["parsed_tool_calls"][0]["arguments"] if res["parsed_tool_calls"] else {}
                print(
                    f"  - {res['case_id']}: expected={res['expected_tool']} | got={got_tool} args={got_args} | "
                    f"checks={res['checks']}"
                )


def build_cli_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Benchmark Base 1.7B, Base 9B, and Fine-Tuned models on live MCP tool calling.")
    p.add_argument("--prompt", type=str, default=DEFAULT_PROMPT, help="User prompt to test.")
    p.add_argument("--expected-tool", type=str, default=DEFAULT_EXPECTED_TOOL, help="Expected MCP tool name for --prompt.")
    p.add_argument(
        "--suite",
        choices=("single", "benchmark", "all_trained"),
        default="single",
        help="Single prompt (default), 6-case benchmark, or 1 unseen prompt per trained tool (all_trained).",
    )
    p.add_argument("--test-split", type=str, default=None, help="Path to test_split.jsonl for unseen evaluation.")
    p.add_argument("--per-tool", type=int, default=1, help="Records per unique tool when --suite all_trained (default: 1).")
    p.add_argument("--limit", type=int, default=None, help="Optional cap on number of cases.")
    p.add_argument(
        "--models",
        nargs="+",
        default=["original-1.7b", "finetuned-1.7b", "original-9b"],
        choices=("original-1.7b", "finetuned-1.7b", "original-9b", "finetuned-9b"),
        help="Subset/order of models to run (HF models run before Ollama for clean VRAM).",
    )
    p.add_argument("--base-1.7b", dest="base_1_7b", type=str, default="Qwen/Qwen3-1.7B", help="Base 1.7B HF model ID.")
    p.add_argument("--finetuned-1.7b", dest="finetuned_1_7b", type=str, default="outputs/qwen3-1.7b-run-test", help="Fine-tuned 1.7B adapter/checkpoint directory.")
    p.add_argument("--base-9b", dest="base_9b", type=str, default="Qwen/Qwen3.5-9B", help="Base 9B HF model ID.")
    p.add_argument("--ollama-9b", dest="ollama_9b", type=str, default="qwen3.5:9b", help="Ollama tag for 9B when using Ollama backend.")
    p.add_argument("--9b-backend", dest="backend_9b", choices=("auto", "hf", "ollama"), default="auto", help="Backend for original 9B (default: auto uses HF if cached else local Ollama if available).")
    p.add_argument("--finetuned-9b", dest="finetuned_9b", type=str, default="outputs/qwen3.5-9b-aakaar-qlora", help="Optional fine-tuned 9B directory (used if included in --models).")
    p.add_argument("--transport", choices=("in_memory", "stdio"), default="in_memory", help="FastMCP transport (default: in_memory).")
    p.add_argument("--top-k-tools", type=int, default=5, help="Top-K live MCP tools passed per prompt, or 0 for all 93 (default: 5).")
    p.add_argument("--compact-schemas", action="store_true", default=False, help="Trim long tool docstring sections while keeping parameters intact.")
    p.add_argument("--skip-turn2", action="store_true", default=False, help="Benchmark Turn-1 tool call + live MCP execution without Turn-2 answer synthesis.")
    p.add_argument("--max-seq-length", type=int, default=4096, help="Context window limit for HF loading (default: 4096).")
    p.add_argument("--max-new-tokens", type=int, default=512, help="Generation token budget per turn (default: 512).")
    p.add_argument("--no-isolate", action="store_true", default=False, help="Run all HF models in-process instead of isolated subprocesses (reclaims 100%% CUDA context between models when disabled).")
    p.add_argument("--resume-report", action="store_true", default=False, help="Keep already-completed models from existing --report-out file.")
    p.add_argument("--verbose", action="store_true", default=False, help="Print full per-case output even on large suites.")
    p.add_argument("--report-out", type=str, default="outputs/mcp_compare_report.json", help="Output JSON report path.")
    return p


def _save_report(out_path: Path, cases: list[EvalCase], summaries: list[dict[str, Any]]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps({"cases": [asdict(c) for c in cases], "summaries": summaries}, indent=2),
        encoding="utf-8",
    )


def _evaluate_model_direct(
    model_key: str,
    use_ollama_9b: bool,
    args: argparse.Namespace,
    cases: list[EvalCase],
    all_tools: list[dict[str, Any]],
) -> dict[str, Any]:
    if model_key == "original-1.7b":
        return _evaluate_hf_model(
            "original-1.7b", args.base_1_7b, False, cases, all_tools,
            args.top_k_tools, args.compact_schemas, args.transport, args.max_seq_length, args.max_new_tokens, args.skip_turn2,
        )
    if model_key == "finetuned-1.7b":
        ckpt = resolve_finetuned_target(args.finetuned_1_7b)
        if ckpt is None:
            raise FileNotFoundError(f"No adapter/checkpoint found in {args.finetuned_1_7b}")
        return _evaluate_hf_model(
            "finetuned-1.7b", ckpt, False, cases, all_tools,
            args.top_k_tools, args.compact_schemas, args.transport, args.max_seq_length, args.max_new_tokens, args.skip_turn2,
        )
    if model_key == "finetuned-9b":
        ckpt_9b = resolve_finetuned_target(args.finetuned_9b)
        if ckpt_9b is None:
            raise FileNotFoundError(f"No adapter/checkpoint found in {args.finetuned_9b}")
        return _evaluate_hf_model(
            "finetuned-9b", ckpt_9b, True, cases, all_tools,
            args.top_k_tools, args.compact_schemas, args.transport, max(args.max_seq_length, 8192), args.max_new_tokens, args.skip_turn2,
        )
    if use_ollama_9b:
        return _evaluate_ollama_model(
            "original-9b", args.ollama_9b, cases, all_tools,
            args.top_k_tools, args.compact_schemas, args.transport, args.max_new_tokens, args.skip_turn2,
        )
    return _evaluate_hf_model(
        "original-9b", args.base_9b, True, cases, all_tools,
        args.top_k_tools, args.compact_schemas, args.transport, args.max_seq_length, args.max_new_tokens, args.skip_turn2,
    )


def _run_hf_subprocess(model_key: str, args: argparse.Namespace, worker_out: Path) -> dict[str, Any]:
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--suite",
        args.suite,
        "--prompt",
        args.prompt,
        "--expected-tool",
        args.expected_tool,
        "--per-tool",
        str(args.per_tool),
        "--models",
        model_key,
        "--base-1.7b",
        args.base_1_7b,
        "--finetuned-1.7b",
        args.finetuned_1_7b,
        "--base-9b",
        args.base_9b,
        "--finetuned-9b",
        args.finetuned_9b,
        "--9b-backend",
        args.backend_9b,
        "--transport",
        args.transport,
        "--top-k-tools",
        str(args.top_k_tools),
        "--max-seq-length",
        str(args.max_seq_length),
        "--max-new-tokens",
        str(args.max_new_tokens),
        "--no-isolate",
        "--report-out",
        str(worker_out),
    ]
    if args.test_split:
        cmd.extend(["--test-split", args.test_split])
    if args.limit is not None:
        cmd.extend(["--limit", str(args.limit)])
    if args.compact_schemas:
        cmd.append("--compact-schemas")
    if args.skip_turn2:
        cmd.append("--skip-turn2")
    log.info("Spawning isolated VRAM subprocess for %s ...", model_key)
    subprocess.run(cmd, check=True)
    data = json.loads(worker_out.read_text(encoding="utf-8"))
    worker_out.unlink(missing_ok=True)
    return data["summaries"][0]


def main() -> None:
    args = build_cli_parser().parse_args()
    all_tools = asyncio.run(fetch_mcp_tools(transport=args.transport))
    cases = _load_eval_cases(args)
    log.info("Connected to Aakaar OS MCP server (%s): %d live tools, %d eval cases.", args.transport, len(all_tools), len(cases))

    # Run HF models first (in isolated subprocesses so CUDA context fully exits before Ollama).
    use_ollama_9b = False
    if "original-9b" in args.models:
        if args.backend_9b == "ollama":
            use_ollama_9b = True
        elif args.backend_9b == "auto" and not _has_hf_safetensors_cached(args.base_9b) and _has_ollama_model(args.ollama_9b):
            use_ollama_9b = True
            log.info("HF safetensors for %s not cached; auto-selected local Ollama '%s'.", args.base_9b, args.ollama_9b)

    out_path = Path(args.report_out)
    summaries: list[dict[str, Any]] = []
    completed_keys: set[str] = set()
    if args.resume_report and out_path.is_file():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        summaries = list(prev.get("summaries", []))
        completed_keys = {s["model"] for s in summaries if "model" in s}
        if completed_keys:
            log.info("Loaded completed models from %s: %s", out_path, sorted(completed_keys))

    ordered_models = [m for m in args.models if not (m == "original-9b" and use_ollama_9b)]
    if "original-9b" in args.models and use_ollama_9b:
        ordered_models.append("original-9b")

    isolate_hf = (not args.no_isolate) and len(ordered_models) > 1
    for model_key in ordered_models:
        if model_key in completed_keys:
            continue
        is_hf = not (model_key == "original-9b" and use_ollama_9b)
        if isolate_hf and is_hf:
            worker_file = out_path.with_name(f".worker_{model_key.replace('.', '_')}_{out_path.name}")
            summary = _run_hf_subprocess(model_key, args, worker_file)
        else:
            summary = _evaluate_model_direct(model_key, use_ollama_9b, args, cases, all_tools)
        summaries.append(summary)
        _save_report(out_path, cases, summaries)

    _print_comparison_report(summaries, verbose=args.verbose)
    log.info("Saved detailed comparison report to %s", out_path)


if __name__ == "__main__":
    main()
