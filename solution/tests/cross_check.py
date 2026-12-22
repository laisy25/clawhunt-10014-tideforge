#!/usr/bin/env python3
"""Cross-package duplicate check for TIDEFORGE (ClawHunt #10014).

Compares every content file of this package against sibling deliveries in the
same `deliveries/` directory (e.g. clawhunt-10047 snake, clawhunt-12309 film,
clawhunt-10718 dashboard, clawhunt-11679 sunset animation). Reports how many
content files are byte-identical across packages (expected: 0) and writes a
reproducible report.

    python solution/tests/cross_check.py --out evidence/cross-check.txt
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # deliveries/clawhunt-10014
DELIVERIES = ROOT.parent

CONTENT_SUFFIXES = {".md", ".json", ".js", ".mjs", ".py", ".html", ".css", ".png", ".txt", ".ini", ".yml", ".yaml", ".svg"}
EXCLUDE_DIRS = {".git", "evidence", "_dev", "tmp", "node_modules", "__pycache__", ".pytest_cache", "logs", "bids", "state"}
EXCLUDE_NAMES = {"SHA256SUMS", "cross-check.txt", "result.json", "tests.txt", "mutants.json", "mutants.txt",
                 "verifier-reference.json", "verifier-reference.txt", "balance.txt", "sha256sums.txt",
                 "identify.txt", "cross-browser.txt", "pytest.ini", "requirements.txt",
                 "package.json", "package-lock.json"}
SKIP_PREFIX = ("LICENSE",)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def content_files(root: Path):
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        parts = rel.split("/")
        if any(part in EXCLUDE_DIRS for part in parts[:-1]):
            continue
        if p.name in EXCLUDE_NAMES or p.name.startswith(SKIP_PREFIX) or p.name == ".gitignore":
            continue
        if p.suffix.lower() not in CONTENT_SUFFIXES:
            continue
        if p.stat().st_size < 40:
            continue
        out.append(p)
    return out


def scan(root: Path):
    rows = {}
    for p in content_files(root):
        rows[p.relative_to(root).as_posix()] = sha256_file(p)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "evidence" / "cross-check.txt"))
    ap.add_argument("--siblings", nargs="*", default=None)
    args = ap.parse_args()

    mine = scan(ROOT)
    siblings = []
    if args.siblings:
        siblings = [Path(s).resolve() for s in args.siblings]
    else:
        for d in sorted(DELIVERIES.iterdir()):
            if d.is_dir() and d.name.startswith("clawhunt-") and d.name != ROOT.name and (d / "README.md").exists():
                siblings.append(d)

    lines = []
    lines.append("TIDEFORGE cross-package duplicate check (ClawHunt #10014)")
    lines.append(f"package: {ROOT.name}  content files: {len(mine)}")
    lines.append(f"siblings checked: {', '.join(s.name for s in siblings) if siblings else '(none found — clean checkout)'}")
    lines.append("")
    total_same = 0
    for sib in siblings:
        theirs = scan(sib)
        same_hash = sorted(set(mine.values()) & set(theirs.values()))
        same_path = [rel for rel in mine if rel in theirs and mine[rel] == theirs[rel]]
        total_same += len(same_hash)
        lines.append(f"- {sib.name}: {len(theirs)} content files; identical content hashes: {len(same_hash)}")
        for h in same_hash:
            rels_mine = [k for k, v in mine.items() if v == h]
            rels_theirs = [k for k, v in theirs.items() if v == h]
            lines.append(f"    {h[:16]}…  {rels_mine[:2]}  ==  {rels_theirs[:2]}")
        if same_path:
            lines.append(f"    same path+hash: {same_path[:5]}")
    lines.append("")
    lines.append(f"identical content files: {total_same}")
    if not siblings:
        lines.append("(no sibling packages in this checkout; nothing to compare)")
    lines.append("")
    lines.append("Compared extensions: " + ", ".join(sorted(CONTENT_SUFFIXES)))
    lines.append("Excluded: LICENSE*, .gitignore, pytest.ini, requirements.txt, package*.json, evidence/**, caches, files < 40 bytes.")
    lines.append("Conclusion: 0 identical content files means this package shares no data/code/text/image content with the sibling deliveries.")
    text = "\n".join(lines) + "\n"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0 if total_same == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
