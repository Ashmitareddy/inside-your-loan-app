"""Item B (claims audit) and the banned-words check. Verifier's own code.

Run: uv run python -m verify.claims_audit
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
claims = json.loads((ROOT / "web/static/data/claims.json").read_text())
ids = {c["id"] for c in claims}
story_txt = (ROOT / "web/src/lib/copy/story.json").read_text()
story = json.loads(story_txt)


def strings(o, path=""):
    if isinstance(o, str):
        yield path, o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from strings(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from strings(v, f"{path}[{i}]")


problems = []
used = set()
for path, s in strings(story):
    toks = re.findall(r"\{claim:([a-z0-9_]+)\}", s)
    used |= set(toks)
    for t in toks:
        if t not in ids:
            problems.append(f"unknown claim id {t} at {path}")
    bare = re.sub(r"\{claim:[a-z0-9_]+\}", "", s)
    bare = re.sub(r"<[^>]+>", "", bare)
    for m in re.finditer(r"\d", bare):
        problems.append(
            f"digit outside a claim token at {path}: "
            f"...{bare[max(0, m.start() - 25) : m.end() + 15]}..."
        )

print(f"claims: {len(claims)}; ids used in copy: {len(used)}")
fields = {"id", "value", "unit", "n", "description", "source_file", "computed_by"}
for c in claims:
    miss = fields - set(c)
    if miss:
        problems.append(f"claim {c['id']} missing fields {miss}")
    if not (ROOT / c["source_file"]).exists():
        problems.append(f"claim {c['id']} source_file missing: {c['source_file']}")
    cb = c["computed_by"].split("::")[0].split(":")[0]
    if not (ROOT / cb).exists():
        problems.append(f"claim {c['id']} computed_by missing: {c['computed_by']}")
    if (
        c["unit"] == "percent"
        and c["n"] is None
        and not c["id"].startswith(("ci_level", "twin_jaccard", "max_jaccard"))
    ):
        problems.append(f"percent claim without n: {c['id']}")
dup = len(claims) - len(ids)
if dup:
    problems.append(f"{dup} duplicate claim ids")

# hand-typed numbers in Svelte markup (outside <script>/<style>, outside {...} expressions)
for f in sorted((ROOT / "web/src").rglob("*.svelte")):
    src = f.read_text()
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", src, flags=re.S)
    lines = body.splitlines()
    for ln in lines:
        text = re.sub(r"\{[^{}]*\}", "", ln)  # drop expressions
        text = re.sub(r"<[^>]*>", " ", text)  # drop tags + attributes
        if re.search(r"\d", text) and text.strip():
            problems.append(f"digit in markup text {f.relative_to(ROOT)}: {text.strip()[:90]}")

# banned words in all site copy + built page
BANNED = ["spy", "spies", "spying", "steal", "illegal", "fraud", "scam", "dangerous"]
built = (ROOT / "web/build/index.html").read_text().lower()
visible = re.sub(r"<script.*?</script>|<style.*?</style>", "", built, flags=re.S)
visible = re.sub(r"<[^>]+>", " ", visible)
for w in BANNED:
    for src_name, txt in (("story.json", story_txt.lower()), ("built index.html text", visible)):
        for m in re.finditer(rf"\b{w}\w*", txt):
            problems.append(
                f"banned word '{m.group(0)}' in {src_name}: "
                f"...{txt[max(0, m.start() - 60) : m.end() + 40]}..."
            )
for f in sorted((ROOT / "web/src").rglob("*.svelte")):
    t = f.read_text().lower()
    for w in BANNED:
        for m in re.finditer(rf"\b{w}\w*", t):
            problems.append(
                f"banned word '{m.group(0)}' in {f.relative_to(ROOT)}: "
                f"...{t[max(0, m.start() - 50) : m.end() + 30]}..."
            )

print(f"\n{len(problems)} findings")
for p in problems:
    print(" -", p)
