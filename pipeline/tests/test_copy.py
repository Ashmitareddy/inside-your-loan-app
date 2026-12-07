"""The site copy may only show numbers through {claim:id} tokens."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORY = ROOT / "web" / "src" / "lib" / "copy" / "story.json"
CLAIMS = ROOT / "web" / "static" / "data" / "claims.json"

# digits allowed outside tokens: chapter labels like "01 ·", and licence names
ALLOWED = [r"\b0\d ·", r"CC BY 2\.5", r"para 12\(i\)"]
BANNED_WORDS = ["spy", "spies", "steal", "illegal", "fraud", "scam", "dangerous app"]


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def test_every_token_resolves():
    ids = {c["id"] for c in json.loads(CLAIMS.read_text())}
    used = set()
    for s in strings(json.loads(STORY.read_text())):
        used |= set(re.findall(r"\{claim:([a-z0-9_]+)\}", s))
    missing = used - ids
    assert not missing, f"copy uses unknown claims: {sorted(missing)}"


def test_no_hand_typed_numbers():
    offenders = []
    for s in strings(json.loads(STORY.read_text())):
        t = re.sub(r"\{claim:[a-z0-9_]+\}", "", s)
        t = re.sub(r"<[^>]+>", "", t)  # html attributes
        for pat in ALLOWED:
            t = re.sub(pat, "", t)
        if re.search(r"\d", t):
            offenders.append(s[:80])
    assert not offenders, f"digits outside claim tokens: {offenders}"


def test_no_accusatory_words():
    text = " ".join(strings(json.loads(STORY.read_text()))).lower()
    hits = [w for w in BANNED_WORDS if re.search(rf"\b{w}\b", text)]
    assert not hits, f"wording to remove or justify: {hits}"


def test_every_claim_has_provenance():
    for c in json.loads(CLAIMS.read_text()):
        assert set(c) == {"id", "value", "unit", "n", "description", "source_file", "computed_by"}
        assert c["source_file"] and c["computed_by"]
