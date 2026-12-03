#!/usr/bin/env python3
"""The privacy notice still describes the site it is attached to.

    python3 tools/legal-check.py        # after a build

TWO FALSE STATEMENTS WERE PUBLISHED FOR WEEKS, and this exists because
neither could have been caught by reading the notice or by looking at
the site.

  * "There is no form. The contact link opens your own mail
    application" — true when it was written, and never re-read after
    the form was built.

  * "the page is not permitted to send data anywhere" — ALSO true when
    it was written, because `connect-src` read `'none'` and so the
    form could not deliver. Fixing the form turned a correct sentence
    into a false one, in the same release, and nothing connected the
    two.

That second one is the instructive failure. The notice was not
neglected; it was accurate, and a change somewhere else invalidated it.
A comment in the template said "it must be re-read if that ever stops
being true", which is a note to a person who has no way of knowing
when that moment arrives.

So the claims are compared against the built page and the policy it
carries. What makes this possible is that the interesting claims are
all checkable facts: is there a form, where may the page send data,
and who receives it.

WHAT THIS CANNOT DO. It cannot tell you the notice is COMPLETE, or
lawful, or that the three sentences about the processor match what that
company currently says about itself. It catches the notice contradicting
the site — which is the failure that happened twice.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"


def notices() -> "list[Path]":
    """Every published notice, so a second language is covered the day it
    exists rather than the day someone remembers this file.

    The contradiction list below is English, and a French notice will
    not trip it — but the test that matters most across languages is
    whether the processor is NAMED, and that one works on any of them.
    """
    return sorted(PUBLIC.rglob("legal/index.html"))

META = re.compile(r"<meta\s[^>]*Content-Security-Policy[^>]*>", re.I)
CONTENT = re.compile(r'content=(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', re.I | re.S)
FORM_ACTION = re.compile(
    r"<form\s[^>]*\saction=(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))", re.I)

# A claim, and the fact that would make it false. Each of these was
# published; neither is hypothetical.
CONTRADICTIONS = [
    ("there is no form",
     "says there is no form, and the page carries one"),
    ("not permitted to send data anywhere",
     "says the page may not send data anywhere, and the policy names "
     "somewhere it may"),
    ("nothing is sent through this site",
     "says nothing is sent through the site, and the form posts to "
     "another company"),
    ("never sees what you write",
     "says the site never sees what you write, and what you write is "
     "posted to a processor"),
]


def words(html: str) -> str:
    """The notice as a reader meets it: tags gone, spacing normal."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).lower()


def policy_of(html: str) -> str:
    tag = META.search(html)
    if not tag:
        return ""
    found = CONTENT.search(tag.group(0))
    return next((g for g in (found.groups() if found else ()) if g), "")


def may_send_somewhere(policy: str) -> bool:
    """Does `connect-src` name a destination, as opposed to refusing all?"""
    for directive in policy.split(";"):
        name, _, rest = directive.strip().partition(" ")
        if name == "connect-src":
            rest = rest.strip()
            return bool(rest) and rest != "'none'"
    return False


def main() -> int:
    found = notices()
    if not found:
        print("\n  no legal/index.html in public/ — run `zola build` first, "
              "and if the notice moved, this check has to move with it\n",
              file=sys.stderr)
        return 1

    # Every page that carries a form, and where each one posts to.
    hosts = set()
    has_form = False
    for page in sorted(PUBLIC.rglob("*.html")):
        html = page.read_text(encoding="utf-8")
        for quoted, single, bare in FORM_ACTION.findall(html):
            has_form = True
            action = quoted or single or bare
            if action.startswith(("http://", "https://")):
                hosts.add(action.split("/")[2])

    problems = []
    for page in found:
        where = page.relative_to(PUBLIC)
        notice = page.read_text(encoding="utf-8")
        said = words(notice)
        sends = may_send_somewhere(policy_of(notice))

        # 1. The notice contradicting the page it is attached to.
        facts = {"there is no form": has_form,
                 "not permitted to send data anywhere": sends,
                 "nothing is sent through this site": bool(hosts),
                 "never sees what you write": bool(hosts)}
        for claim, why in CONTRADICTIONS:
            if claim in said and facts[claim]:
                problems.append(f"{where}: the notice {why} — remove or "
                                f"rewrite “{claim}”")

        # 2. Someone else handling a visitor's message, and not being named.
        for host in sorted(hosts):
            stem = host.split(".")[-2] if host.count(".") >= 1 else host
            if stem not in said:
                problems.append(
                    f"{where}: a form posts to {host}, and the notice never "
                    "names them. A visitor is entitled to know who receives "
                    "what they type before they type it")

        # 3. The notice promising nothing third-party while a form posts out.
        if hosts and "loads nothing from anyone else" in said and \
                "handled by" not in said:
            problems.append(
                f"{where}: the notice says the site loads nothing from anyone "
                "else, which is about INBOUND requests and reads as a claim "
                "about all of them — say what goes out as well")

    if problems:
        print("\n  THE PRIVACY NOTICE AND THE SITE DISAGREE\n")
        for p in problems:
            print(f"    - {p}")
        print("\n    These sentences are what a visitor is told about their own")
        print("    data. Two of them were false in public for weeks, and one")
        print("    became false because a fix elsewhere was correct.\n")
        return 1

    named = ", ".join(sorted(hosts)) or "nobody"
    print(f"\n  legal: {len(found)} notice(s) agree with the page — form: "
          f"{'yes' if has_form else 'no'}, may send to: {named}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
