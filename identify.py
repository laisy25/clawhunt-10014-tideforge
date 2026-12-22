#!/usr/bin/env python3
"""TIDEFORGE package fingerprint (dedup / provenance helper).

    python identify.py            # human-readable fingerprint + key hashes
    python identify.py --json     # machine-readable
    python identify.py --compare ../clawhunt-10047   # compare against another package

The fingerprint is the SHA-256 over "<relative path>:<sha256>\\n" of every
content file in the package (excluding generated evidence, caches, scratch
directories and hash manifests). The same content always yields the same
fingerprint; an edited copy yields a different one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

CONTENT_SUFFIXES = {".md", ".json", ".js", ".mjs", ".py", ".html", ".css", ".png", ".txt", ".ini", ".yml", ".yaml", ".svg"}
EXCLUDE_DIRS = {".git", "evidence", "_dev", "tmp", "node_modules", "__pycache__", ".pytest_cache", "logs"}
EXCLUDE_NAMES = {"SHA256SUMS", "cross-check.txt", "result.json", "tests.txt", "mutants.json", "mutants.txt",
                 "verifier-reference.json", "verifier-reference.txt", "balance.txt", "sha256sums.txt",
                 "identify.txt", "cross-browser.txt"}
KEY_FILES = [
    "task/TASK.md", "materials/data/game.json", "materials/design/tokens.json",
    "materials/design/VISUAL_SPEC.md", "materials/reference/ref-02-lowtide.png",
    "materials/reference/ref-03-hightide.png", "docs/RUBRIC.md", "docs/SOURCES_AND_LICENSES.md",
    "solution/index.html", "solution/src/engine.js", "solution/src/render.js", "solution/src/main.js",
    "verifier/oracle.py", "verifier/run_verifier.py", "verifier/scenarios.py",
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def content_files(root: Path) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        parts = rel.split("/")
        if any(part in EXCLUDE_DIRS for part in parts[:-1]):
            continue
        if p.name in EXCLUDE_NAMES or p.name.startswith("LICENSE") or p.name == ".gitignore":
            continue
        if p.suffix.lower() not in CONTENT_SUFFIXES:
            continue
        if p.stat().st_size == 0:
            continue
        out.append(p)
    return out


def fingerprint(root: Path):
    rows = []
    for p in content_files(root):
        rows.append((p.relative_to(root).as_posix(), sha256_file(p)))
    rows.sort()
    h = hashlib.sha256()
    for rel, digest in rows:
        h.update(f"{rel}:{digest}\n".encode("utf-8"))
    return h.hexdigest(), rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--compare", default=None)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    fp, rows = fingerprint(ROOT)
    key = {}
    for rel in KEY_FILES:
        p = ROOT / rel
        if p.exists():
            key[rel] = sha256_file(p)
    payload = {
        "package": "clawhunt-10014-tideforge",
        "title": "TIDEFORGE · 潮铸防线 — 塔防 Visual Coding 网页游戏（专家）",
        "task": 10014,
        "fingerprint": fp,
        "content_files": len(rows),
        "key_hashes": key,
    }
    if args.compare:
        other = Path(args.compare).resolve()
        if not other.exists():
            print(f"compare target not found: {other}", file=sys.stderr)
            sys.exit(2)
        ofp, orows = fingerprint(other)
        mine = {rel: d for rel, d in rows}
        theirs = {rel: d for rel, d in orows}
        same_path_same = [rel for rel in mine if rel in theirs and mine[rel] == theirs[rel]]
        same_hash_any = sorted(set(mine.values()) & set(theirs.values()))
        payload["compare"] = {
            "path": str(other), "fingerprint": ofp, "content_files": len(orows),
            "same_fingerprint": ofp == fp,
            "same_path_same_hash": same_path_same[:20],
            "identical_content_hashes": len(same_hash_any),
        }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"package    : {payload['package']}")
        print(f"title      : {payload['title']}")
        print(f"fingerprint: {fp}")
        print(f"files      : {payload['content_files']} content files hashed")
        print("key hashes :")
        for rel, digest in key.items():
            print(f"  {digest[:16]}…  {rel}")
        if args.compare:
            c = payload["compare"]
            print(f"compare    : {c['path']}  fingerprint={c['fingerprint'][:16]}…  same={c['same_fingerprint']}")
            print(f"  same path+hash: {len(c['same_path_same_hash'])}  identical hashes anywhere: {c['identical_content_hashes']}")
        if args.list:
            for rel, digest in rows:
                print(f"  {digest}  {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
