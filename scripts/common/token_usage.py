"""Tokens the evaluation itself spends on Bedrock - the RAGAS LLM and the custom judge.

Every chat reply carries Bedrock's own count (`usage_metadata`). Output tokens are as billed,
so on models that always think (Opus 5.5) they include the hidden thinking, which is most of them.

Each step appends an entry to runs/<run>/artifacts/token_usage.json, so a re-run (--only-nan,
--tc, the NaN retry pass) adds to the total instead of replacing it: the file is what the run cost.
Not counted: the Titan embedding calls (answer_relevancy, answer_correctness), which Bedrock bills
separately at a small fraction of the chat price, and the chatbot's own tokens (the developers'
Langfuse holds those).
"""

import json
import threading
from datetime import datetime
from pathlib import Path

FILE = "token_usage.json"
NOT_COUNTED = ("Titan embedding calls (answer_relevancy, answer_correctness); "
               "the chatbot's own tokens (developers' Langfuse)")


class Meter:
    """Running total of chat calls and tokens; safe to share across judge worker threads."""

    def __init__(self):
        self.calls = self.input_tokens = self.output_tokens = 0
        self._lock = threading.Lock()

    def add(self, message):
        um = getattr(message, "usage_metadata", None) or {}
        with self._lock:
            self.calls += 1
            self.input_tokens += int(um.get("input_tokens") or 0)
            self.output_tokens += int(um.get("output_tokens") or 0)

    def merge(self, other: "Meter"):
        with self._lock:
            self.calls += other.calls
            self.input_tokens += other.input_tokens
            self.output_tokens += other.output_tokens

    def ragas_parser(self, llm_result):
        """RAGAS `token_usage_parser`: called once per LLM call; counts here, reports zero to RAGAS."""
        from ragas.cost import TokenUsage
        for gens in llm_result.generations:
            for g in gens:
                self.add(getattr(g, "message", None))
        return TokenUsage(input_tokens=0, output_tokens=0)

    def as_dict(self) -> dict:
        return {"calls": self.calls, "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.input_tokens + self.output_tokens}


def record(run_dir: Path, step: str, meter: Meter, model: str, **extra) -> dict:
    """Append one step's spend to the run's ledger and refresh the per-step and overall totals."""
    path = Path(run_dir) / "artifacts" / FILE
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"entries": []}
    data["entries"].append({"step": step, "when": datetime.now().isoformat(timespec="seconds"),
                            "model": model, **meter.as_dict(), **extra})
    keys = ("calls", "input_tokens", "output_tokens", "total_tokens")
    by_step = {}
    for e in data["entries"]:
        s = by_step.setdefault(e["step"], dict.fromkeys(keys, 0))
        for k in keys:
            s[k] += e.get(k, 0)
    data["by_step"] = by_step
    data["total"] = {k: sum(s[k] for s in by_step.values()) for k in keys}
    data["not_counted"] = NOT_COUNTED
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def load(run_dir: Path):
    path = Path(run_dir) / "artifacts" / FILE
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def summary_lines(data: dict) -> list:
    """Console summary: one line per step and the total."""
    if not data:
        return ["  Tokens: not recorded for this run"]
    out = [f"  {'Tokens':<10}{'calls':>8}{'input':>14}{'output':>14}{'total':>14}"]
    for step, s in list(data["by_step"].items()) + [("TOTAL", data["total"])]:
        out.append(f"  {step:<10}{s['calls']:>8,}{s['input_tokens']:>14,}{s['output_tokens']:>14,}"
                   f"{s['total_tokens']:>14,}")
    out.append(f"  (not counted: {data.get('not_counted', NOT_COUNTED)})")
    return out
