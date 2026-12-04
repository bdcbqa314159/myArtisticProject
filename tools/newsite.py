#!/usr/bin/env python3
"""Point a fresh copy of the engine at its own home.

    python3 tools/newsite.py                        # say what it would change
    python3 tools/newsite.py --write                # change it
    python3 tools/newsite.py --domain exemple.fr    # its own address, not Pages

WHAT THIS IS FOR. The engine is meant to be copied: a client starts a
repository of their own from it, drops their material in, and deploys
to their own address. Three values decide whose site it is — the base
URL, the title and the author link — and all three arrive carrying the
template's. A copy deployed without changing them publishes somebody
else's site under somebody else's name, which is the one mistake here
that is visible to the public.

So this reads where the copy actually lives, from its git remote, and
writes that in. It will not run in the template itself: renaming the
original by accident is the other way to get this wrong.

WHAT IT DOES NOT TOUCH. LICENSE and NOTICE travel with every copy
unchanged — they are the terms the copy is held under, not decoration.
The engine keeps its name inside them, and in the one comment at the
top of the stylesheet, because that is the name of the software rather
than the name of the site.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import toml_read

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_REPO = "bdcbqa314159/myArtisticProject"


def remote() -> "tuple[str, str] | None":
    """The owner and repository this copy is pushed to."""
    got = subprocess.run(["git", "remote", "get-url", "origin"],
                         cwd=ROOT, capture_output=True, text=True)
    if got.returncode != 0:
        return None
    url = got.stdout.strip()
    # The repository name may contain dots — `owner.github.io` is the
    # usual one, and stopping at the first dot turned it into `owner`,
    # which resolves to the wrong address and 404s every asset. So the
    # name runs to the end, with an optional `.git` taken off.
    m = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?/?$", url)
    return (m.group(1), m.group(2)) if m else None


def pages_url(owner: str, repo: str) -> str:
    """Where GitHub Pages will serve it.

    A repository named `owner.github.io` is served at the root; every
    other one is served from a folder of its own name. Getting this
    wrong means every asset 404s, which is why it is worked out rather
    than typed.
    """
    if repo.lower() == f"{owner.lower()}.github.io":
        return f"https://{owner.lower()}.github.io"
    return f"https://{owner.lower()}.github.io/{repo}"


def own_domain(argv: "list[str]") -> "str | bool | None":
    """The address from `--domain`, as a URL. None if not asked for.

    `False` means asked for and refused, so the caller stops — a bad
    `base_url` is the one mistake here that breaks every asset on the
    page at once, and it breaks it silently: the HTML arrives and the
    stylesheet 404s.

    WHY THIS EXISTS. `pages_url` can only produce
    `owner.github.io/repo`, which is where a copy lives while it is
    being reviewed. It is not where it ends up. A site moving to its
    own domain had no way to say so, and 200 absolute URLs — every
    stylesheet, script, icon and og:image — are baked into the built
    page from this one value.
    """
    for i, arg in enumerate(argv):
        if arg == "--domain":
            # The next argument, unless there isn't one or it is another
            # flag. Falling through to the Pages address here would give
            # someone who ASKED for their own domain the wrong one, and
            # say nothing about it.
            nxt = argv[i + 1] if i + 1 < len(argv) else ""
            given = "" if nxt.startswith("-") else nxt
        elif arg.startswith("--domain="):
            given = arg.split("=", 1)[1]
        else:
            continue

        name = given.strip().rstrip("/")
        name = re.sub(r"^https?://", "", name)
        if not name:
            print("\n  --domain needs a name, e.g. --domain exemple.fr\n")
            return False
        if "/" in name:
            print(f"\n  {name!r} has a path in it. A site lives at the root of")
            print("  its domain here; give the host alone.\n")
            return False
        if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
                            r"(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", name):
            print(f"\n  {name!r} does not look like a domain name. Lower case,")
            print("  no spaces, at least one dot — e.g. exemple.fr\n")
            return False
        return f"https://{name}"
    return None


def main() -> int:
    write = "--write" in sys.argv
    where = remote()
    if not where:
        print("\n  no git remote called `origin`, so there is nothing to read.")
        print("  Create the repository first, push it, then run this.\n")
        return 1

    owner, repo = where
    if f"{owner}/{repo}" == TEMPLATE_REPO:
        print(f"\n  this IS the template ({TEMPLATE_REPO}).")
        print("  Nothing to point anywhere. Run this in a copy.\n")
        return 0

    config = ROOT / "config.toml"
    text = config.read_text(encoding="utf-8")

    asked = own_domain(sys.argv)
    if asked is False:
        return 1
    url = asked or pages_url(owner, repo)

    changes = []
    for field, value in (("base_url", url),
                         ("title", repo),
                         ("author_url", f"https://github.com/{owner}")):
        # The pattern is shared, the match is not: this splices the new
        # value in by offset, so it needs `.start()` and `.end()` and
        # cannot go through `toml_read.value`.
        found = re.search(toml_read.quoted(field), text, re.M)
        if not found or found.group(1) == value:
            continue
        changes.append((field, found.group(1), value))
        text = text[:found.start()] + f'{field} = "{value}"' + text[found.end():]

    readme = ROOT / "README.md"
    head = readme.read_text(encoding="utf-8")
    first = head.split("\n", 1)[0]
    new_first = f"# {repo}"
    readme_change = first.startswith("# ") and first != new_first

    if not changes and not readme_change:
        print(f"\n  {owner}/{repo} is already pointed at itself. Nothing to do.\n")
        return 0

    print(f"\n  {owner}/{repo} — served at {url}\n")
    for field, was, now in changes:
        print(f"    config.toml  {field}")
        print(f"        was  {was or '(empty)'}")
        print(f"        now  {now}")
    if readme_change:
        print(f"    README.md    {first}  ->  {new_first}")

    if not write:
        print("\n  Nothing written. Run again with --write.\n")
        return 0

    config.write_text(text, encoding="utf-8")
    if readme_change:
        readme.write_text(new_first + head[len(first):], encoding="utf-8")
    print("\n  Written. What is left is yours to do:")
    print("    - drop the real material through _dropin/ (python3 tools/dropin.py)")
    print("    - set [extra.contact_form.real] access_key")
    print("    - fill the legal notice in config.toml")
    print("    - LICENSE and NOTICE stay as they are: they are the terms")
    print("      this copy is held under.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
