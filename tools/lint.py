#!/usr/bin/env python3
"""Run ruff and mypy over the Python, if they are here.

    python3 tools/lint.py

WHY IT CAN SKIP. Everything else in this repository runs on what a Mac
already has: Zola for the site, the standard library for the panel, and
the compiled JavaScript committed so a preview needs no Node. Making
`npm test` hard-fail without two pip packages would break that for the
person this is built for, who edits content and never touches a tool.

So: if they are installed, they run and a problem fails the suite. If
they are not, this says so and exits 0 — and CI installs them from
`requirements-dev.txt`, so the guarantee holds where merging happens.
That is the same bargain `tools/phone.py` makes about the simulator, in
the opposite direction.

WHAT THEY ARE FOR. Not tidiness. ruff's F821 found three dead routes in
the studio panel the day it was first run: `showreel`, `dossier` and
`dossier-remove` each read a name their function does not have, so
attaching a film, attaching a document and removing one raised
NameError. Those slots are used for the first time at handover, which is
the worst moment to discover it. The rule selection in pyproject.toml is
deliberately bugs-over-style for that reason.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def tool(name: str) -> "list[str] | None":
    """How to invoke `name`, or None if it is not available.

    Tried on PATH first, then as a module of the running interpreter —
    `pip install --user` puts things where the shell cannot always see
    them, and a check that reports "not installed" about something that
    is installed teaches people to ignore it.
    """
    found = shutil.which(name)
    if found:
        return [found]
    ran = subprocess.run([sys.executable, "-m", name, "--version"],
                         capture_output=True, text=True)
    return [sys.executable, "-m", name] if ran.returncode == 0 else None


def main() -> int:
    ruff = tool("ruff")
    mypy = tool("mypy")

    if not ruff and not mypy:
        print("\n  lint: ruff and mypy are not installed — skipped.")
        print("  Install them with:")
        print("      python3 -m pip install -r requirements-dev.txt")
        print("  CI runs both regardless, so this is a local convenience")
        print("  and not a way around them.\n")
        return 0

    problems = []

    if ruff:
        ran = subprocess.run([*ruff, "check", str(ROOT)], cwd=ROOT,
                             capture_output=True, text=True)
        if ran.returncode != 0:
            problems.append(("ruff", ran.stdout or ran.stderr))
    else:
        print("\n  lint: ruff is not installed — only mypy ran.")

    if mypy:
        ran = subprocess.run([*mypy], cwd=ROOT, capture_output=True, text=True)
        if ran.returncode != 0:
            problems.append(("mypy", ran.stdout or ran.stderr))
    else:
        print("\n  lint: mypy is not installed — only ruff ran.")

    if problems:
        for who, said in problems:
            print(f"\n  {who.upper()} HAS SOMETHING TO SAY\n")
            for line in said.strip().splitlines():
                print(f"    {line}")
        print()
        return 1

    both = "ruff and mypy" if (ruff and mypy) else ("ruff" if ruff else "mypy")
    print(f"\n  lint: {both} clean over tools/\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
