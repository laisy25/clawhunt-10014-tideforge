#!/usr/bin/env python3
"""One-command verification for the TIDEFORGE package (ClawHunt #10014).

    python verify_all.py                 # tests + verifier + balance + identify + cross-check (~90 s)
    python verify_all.py --with-mutants  # + 12 mutants + empty submission (~8 min)
    python verify_all.py --with-browser  # + Chromium/Firefox smoke (~15 s)
    python verify_all.py --out evidence/verify-all.txt

Checks the toolchain versions first, then runs each evidence script in a child
process with hidden console windows (Windows), captures its output and prints a
summary. Exit code 0 only when every requested step passed.

Environment note: this script was written and run on Windows 11 x64 with
Python 3.14 / Node 24 / Playwright 1.62 (Chromium 1234, Firefox 1538) /
Pillow 12. Linux and macOS were NOT run for this delivery; the reference game
is a static front-end and the verifier is pure Python, so the same commands
should work on any machine with Python 3 + Chromium + Pillow + pytest +
playwright (see README §2 / docs/SOURCES_AND_LICENSES.md §5).
"""
from __future__ import annotations

import argparse
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOLUTION = ROOT / "solution"


def run(cmd, cwd=None, timeout=900):
    kwargs = {"cwd": str(cwd) if cwd else None, "capture_output": True, "text": True,
              "encoding": "utf-8", "errors": "replace", "timeout": timeout}
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["creationflags"] = 0x00000200 | 0x08000000
        kwargs["startupinfo"] = si
    return subprocess.run([str(c) for c in cmd], **kwargs)


def versions():
    out = []
    out.append(f"OS        : {platform.platform()} ({platform.machine()})")
    out.append(f"Python    : {platform.python_version()} ({sys.executable})")
    r = run([sys.executable, "-m", "pytest", "--version"])
    out.append(f"pytest    : {(r.stdout or r.stderr).strip()}")
    r = run([sys.executable, "-c", "import playwright, PIL; print('playwright', playwright.__version__ if hasattr(playwright,'__version__') else 'installed', '| pillow', PIL.__version__)"])
    out.append(f"libs      : {(r.stdout or r.stderr).strip()}")
    r = run(["node", "--version"])
    out.append(f"Node      : {(r.stdout or r.stderr).strip()}")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            for name in ("chromium", "firefox"):
                try:
                    b = getattr(pw, name).launch(headless=True)
                    out.append(f"{name:9s} : {b.version}")
                    b.close()
                except Exception as exc:  # noqa: BLE001
                    out.append(f"{name:9s} : unavailable ({str(exc).splitlines()[0][:80]})")
    except Exception as exc:  # noqa: BLE001
        out.append(f"browsers  : unavailable ({exc})")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-mutants", action="store_true")
    ap.add_argument("--with-browser", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    lines = []
    lines.append("TIDEFORGE one-command verification (ClawHunt #10014)")
    lines.append(f"at        : {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
    lines.append("")
    lines.append("== environment ==")
    lines.extend("  " + v for v in versions())
    lines.append("")
    steps = [
        ("pytest (solution)", [sys.executable, "-m", "pytest", "-q"], SOLUTION, "passed"),
        ("verifier (reference solution)", [sys.executable, "verifier/run_verifier.py", "--submission", "solution", "--out", "evidence/verifier-reference.json"], ROOT, "status=resolved"),
        ("balance self-check", ["node", "solution/tools/balance_sim.mjs"], ROOT, "BALANCE OK"),
        ("identify fingerprint", [sys.executable, "identify.py"], ROOT, "fingerprint:"),
        ("cross-package duplicate check", [sys.executable, "solution/tests/cross_check.py", "--out", "evidence/cross-check.txt"], ROOT, "identical content files: 0"),
    ]
    if args.with_browser:
        steps.append(("cross-browser smoke", [sys.executable, "verifier/cross_browser_smoke.py"], ROOT, "MATCH"))
    if args.with_mutants:
        steps.append(("mutation testing", [sys.executable, "verifier/mutants/apply_mutants.py", "--out", "evidence/mutants.json"], ROOT, "wrote evidence"))

    ok = True
    for name, cmd, cwd, marker in steps:
        t0 = time.time()
        r = run(cmd, cwd=cwd)
        out = (r.stdout or "") + (r.stderr or "")
        passed = r.returncode == 0 and marker in out
        if name == "mutation testing" and passed:
            try:
                import json
                mj = json.loads((ROOT / "evidence" / "mutants.json").read_text(encoding="utf-8"))
                passed = bool(mj.get("all_ok")) and mj.get("caught") == mj.get("mutants") + 1
            except Exception:
                passed = False
        ok = ok and passed
        tail = [l.strip() for l in out.strip().splitlines() if l.strip()][-2:]
        lines.append(f"[{'PASS' if passed else 'FAIL'}] {name} ({time.time() - t0:.1f}s, rc={r.returncode})")
        for t in tail:
            lines.append(f"       {t[:180]}")
    lines.append("")
    lines.append(f"RESULT: {'ALL PASS' if ok else 'FAILED'}")
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        p = Path(args.out)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
