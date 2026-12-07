"""CI check: the committed outputs must match what `make all` just rebuilt.

Every value must be identical, with one exception: the network layout's node positions
("x", "y" in network.json) come from a force layout whose floating-point results differ
slightly between CPUs and BLAS builds, so they may differ by up to 0.01 (on a 0-1 scale).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted(
    [*ROOT.glob("web/static/data/*.json"), *ROOT.glob("data/processed/*.json")]
)  # fmt: skip
LAYOUT_KEYS = {"x", "y"}
LAYOUT_TOL = 0.01


def diff(a, b, path: str, out: list[str]) -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            out.append(f"{path}: keys differ")
            return
        for k in a:
            if k in LAYOUT_KEYS and isinstance(a[k], float | int) and isinstance(b[k], float | int):
                if abs(a[k] - b[k]) > LAYOUT_TOL:
                    out.append(f"{path}.{k}: {a[k]} vs {b[k]}")
            else:
                diff(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: length {len(a)} vs {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            diff(x, y, f"{path}[{i}]", out)
    elif a != b:
        out.append(f"{path}: {a!r} vs {b!r}")


def main() -> int:
    problems: list[str] = []
    for f in FILES:
        rel = f.relative_to(ROOT).as_posix()
        committed = subprocess.run(
            ["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True
        )
        if committed.returncode != 0:
            problems.append(f"{rel}: not committed")
            continue
        diff(json.loads(committed.stdout), json.loads(f.read_text()), rel, problems)
    for p in problems[:50]:
        print(p)
    print(f"{len(FILES)} files checked, {len(problems)} differences")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
