"""One-off: send a single held-out-free, discovery-free contract to Savant to measure its
tokenizer against Claude's and against the chars/4 estimate. Approved by Casey 2026-12-11.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import anthropic  # noqa: E402
from common import ROOT, connect, load_text  # noqa: E402
import savant  # noqa: E402

used = set()
for f in ("discovery", "heldout"):
    used |= {r["archive_name"] for r in json.loads((ROOT / "data/manifests" / f"{f}.json").read_text())["contracts"]}

con = connect()
name, est = next(
    (n, e) for n, e in con.execute(
        "SELECT archive_name, est_tokens FROM contracts JOIN triage USING(archive_name) "
        "WHERE is_commercial_supply=1 AND est_tokens BETWEEN 9000 AND 12000 ORDER BY archive_name")
    if n not in used)
text = load_text(name)
claude = anthropic.Anthropic().messages.count_tokens(
    model="claude-sonnet-5-5", messages=[{"role": "user", "content": text}]).input_tokens

resp, entry = savant.call(
    "calibration-1", [{"role": "user", "content": text + "\n\nReply with the word OK."}],
    max_tokens=2000, reasoning_effort="low", phase="calibration",
    extra_meta={"contract": name, "chars": len(text), "chars_div_4": est, "claude_tokens": claude})
print(json.dumps(entry, indent=1))
print(f"Savant/est ratio {entry['prompt_tokens'] / est:.3f}; Savant/Claude ratio {entry['prompt_tokens'] / claude:.3f}")
