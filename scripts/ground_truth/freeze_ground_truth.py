# -*- coding: utf-8 -*-
"""
Freeze a ground-truth version: validate it, then write MANIFEST.json recording the SHA-256 of the
dataset files, the register, the changelog, the status ledger, and EVERY corpus file the dataset
cites (with its page count). Anyone can then show that a score was produced against exactly this
reference and exactly these source pages - and `validate_ground_truth.py --manifest` fails the
moment any of them changes.

    python scripts/ground_truth/freeze_ground_truth.py --label v3.5
    python scripts/ground_truth/validate_ground_truth.py --manifest
"""
import sys
import json
import argparse
import collections
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.common import cited_contexts as CC
from scripts.ground_truth import validate_ground_truth as V
def freeze(gt_dir: Path, label: str) -> Path:
    gt_path = gt_dir / "ground_truth_dataset.json"
    problems = V.validate(gt_path, C.STATUS_LEDGER, quiet=True)
    if problems:
        print(f"  refusing to freeze: {len(problems)} validation problem(s)")
        for p in problems[:20]:
            print("    -", p)
        sys.exit(1)

    gt = json.load(open(gt_path, encoding="utf-8"))
    maps, cache = CC.corpus_stem_map(), {}
    files = {}
    for rel in ("ground_truth_dataset.json", "ground_truth_dataset.csv",
                "client_claims_recheck_register.json", "CHANGELOG.md", "build_plan.json"):
        p = gt_dir / rel
        if p.exists():
            files[str(p.relative_to(C.PROJECT_ROOT))] = C.sha256_of(p)
    files[str(C.STATUS_LEDGER.relative_to(C.PROJECT_ROOT))] = C.sha256_of(C.STATUS_LEDGER)

    cited = {}
    for fp in sorted(V.cited_files(gt, maps)):
        cache[fp] = CC.load_pages(fp)
        cited[str(fp.relative_to(C.PROJECT_ROOT))] = {"sha256": C.sha256_of(fp), "pages": len(cache[fp])}

    tiers = collections.Counter(g.get("tier") for g in gt)
    behs = collections.Counter(g.get("expected_behaviour") for g in gt)
    man = {
        "_about": "Frozen state of this ground-truth version. Verify with "
                  "`python scripts/ground_truth/validate_ground_truth.py --manifest`. Any change to a listed file "
                  "invalidates the freeze and needs a new CHANGELOG entry and a new freeze.",
        "label": label,
        "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "entries": len(gt),
        "scored_words": sum(len(g.get("ground_truth", "").split()) for g in gt),
        "supporting_words": sum(len(g.get("supporting_detail", "").split()) for g in gt),
        "citations": sum(1 for g in gt for c in g.get("source_pages", "").split(";") if c.strip()),
        "longest_core_words": max(len(g.get("ground_truth", "").split()) for g in gt),
        "tiers": dict(sorted(tiers.items(), key=lambda kv: str(kv[0]))),
        "expected_behaviour": dict(behs),
        "validator": "PASS",
        "files": files,
        "cited_corpus_files": cited,
    }
    out = gt_dir / "MANIFEST.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(man, f, indent=2, ensure_ascii=False)
    print(f"  frozen {label}: {len(gt)} entries, {man['scored_words']:,} scored words, "
          f"{man['citations']} citations, {len(cited)} cited corpus files")
    print(f"  wrote {out}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Freeze a ground-truth version (validate + MANIFEST.json)")
    ap.add_argument("--gt-version", default=None, help="default: config.GROUND_TRUTH_VERSION")
    ap.add_argument("--label", required=True, help="e.g. v3.5 - recorded in the manifest")
    a = ap.parse_args()
    ver = a.gt_version or C.GROUND_TRUTH_VERSION
    freeze(C.PROJECT_ROOT / "input" / "ground_truth" / ver, a.label)
