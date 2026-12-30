"""Run the small, versioned BriefReady rule benchmark (standard library only)."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules import analyse  # noqa: E402


def main() -> int:
    cases = json.loads((ROOT / "evaluation" / "cases.json").read_text(encoding="utf-8"))
    counts = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    exact = 0
    for case in cases:
        expected = {(field, status) for field, status in case["expected"]}
        result = analyse(case["text"])
        actual = {(item["field"], item["status"]) for item in result["findings"] if item["field"] not in {"none", "project_type"}}
        exact += expected == actual
        for label in expected | actual:
            if label in expected and label in actual:
                counts[label]["tp"] += 1
            elif label in actual:
                counts[label]["fp"] += 1
            else:
                counts[label]["fn"] += 1
        if expected != actual:
            print(f"MISMATCH {case['id']}: expected={sorted(expected)} actual={sorted(actual)}")
    tp = sum(item["tp"] for item in counts.values())
    fp = sum(item["fp"] for item in counts.values())
    fn = sum(item["fn"] for item in counts.values())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    print(f"Cases: {len(cases)}")
    print(f"Exact case match: {exact}/{len(cases)} ({exact / len(cases):.1%})")
    print(f"Micro precision: {precision:.3f} | recall: {recall:.3f} | F1: {f1:.3f}")
    print("Note: this is a small hand-authored regression set, not an independent accuracy study.")
    return 0 if exact == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
