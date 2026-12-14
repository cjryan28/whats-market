"""SubQ Savant client (OpenAI-compatible). Used in Phase 2a/2b only, plus one logged
calibration call Casey approved on 2026-12-11.

Every call is appended to reports/savant-calls.jsonl (metadata and token counts only, no
contract text). Raw responses go to data/raw/savant/ (gitignored).

Docs checked 2026-12-11 (docs.subq.ai): base URL https://api.subq.ai/v1, model
subq-savant-1.4, 4M-token window shared by input and output, temperature must be omitted or 1,
reasoning cannot be disabled (reasoning_effort low|high|max), usage returned in responses.
"""
import json
import os
import sys
import time
from pathlib import Path

from openai import OpenAI

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT  # noqa: E402  (loads .env)

BASE_URL = "https://api.subq.ai/v1"
CALL_LOG = ROOT / "reports" / "savant-calls.jsonl"
RAW_DIR = ROOT / "data" / "raw" / "savant"
# Price per 1M tokens from the spec (docs pages did not render numbers). Check the console.
PRICE_IN, PRICE_OUT = 0.10, 0.50


def _env(name):
    return (os.environ.get(name) or "").split("#")[0].strip()


def client(timeout=3600.0):
    return OpenAI(api_key=_env("SUBQ_API_KEY"), base_url=BASE_URL, timeout=timeout, max_retries=0)


def model():
    return _env("SUBQ_MODEL") or "subq-savant-1.4"


def call(label, messages, *, max_tokens=None, reasoning_effort="high", seed=None,
         response_format=None, phase="", extra_meta=None):
    """One non-streaming chat completion. Logs metadata; saves the raw response."""
    params = {"model": model(), "messages": messages}
    if max_tokens:
        params["max_tokens"] = max_tokens
    if seed is not None:
        params["seed"] = seed
    if response_format:
        params["response_format"] = response_format
    extra = {"reasoning_effort": reasoning_effort}
    t0 = time.time()
    resp = client().chat.completions.create(**params, extra_body=extra)
    elapsed = time.time() - t0
    u = resp.usage
    reasoning = getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", None)
    entry = {
        "label": label, "phase": phase, "model": resp.model, "id": resp.id,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t0)),
        "seconds": round(elapsed, 1),
        "prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
        "reasoning_tokens": reasoning,
        "finish_reason": resp.choices[0].finish_reason,
        "est_cost_usd": round((u.prompt_tokens * PRICE_IN + u.completion_tokens * PRICE_OUT) / 1e6, 4),
        "params": {k: v for k, v in params.items() if k != "messages"} | extra,
    }
    if extra_meta:
        entry.update(extra_meta)
    CALL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with CALL_LOG.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / f"{label}.json").write_text(resp.model_dump_json(indent=1))
    return resp, entry
