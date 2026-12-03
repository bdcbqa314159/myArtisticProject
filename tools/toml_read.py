#!/usr/bin/env python3
"""Reading values out of TOML, in one place.

Python 3.9 has no `tomllib`, and adding a dependency for four small
tools would be worse than this. What was worse still was four tools each
writing their own regex: they agreed with each other only by
coincidence, and a change to one left the others reading the file
differently.

THAT HAPPENED AGAIN, which is why this file now has four functions
instead of three. The extraction was made and then not finished: two
tools used it while ten went on hand-rolling, in twenty-three places and
eleven distinct regexes. Most were `^key\\s*=\\s*"([^"]*)"` retyped.
Nine were not anchored at all, and that is not a stylistic difference:

    re.search(r'name\\s*=\\s*"([^"]*)"', block)

matches the tail of `vcard_name`, `host_name` and `processor_name`.
Measured across content/_index.md and config.toml, twenty-two key names
are the tail of another key — `text` inside `about_text`, `title`
inside five others. None of them shared a block with its longer
neighbour, so nothing misread anything, which is precisely what "agreed
by coincidence" means.

WHY `^` IS SAFE. Measured rather than assumed: no key in
content/_index.md, content/_index.fr.md or config.toml is indented, in
any of the three. A block's fields sit at column 0 like everything else,
so anchoring costs nothing and refuses the longer-neighbour match.

WHAT THIS DELIBERATELY IS NOT. A TOML parser. It reads flat
`key = "value"` and `key = true` out of a region someone else has
already cut out — a `[[array]]` block, or front matter. Arrays, tables,
multi-line strings and escapes are out of scope; `tools/objects.py` and
the studio's writers do their own surgery and must, because they
preserve comments and byte offsets this cannot see.
"""

import re
from pathlib import Path


def quoted(key: str) -> str:
    r"""The pattern for `key = "…"`, group 1 being the value.

    Public because a caller that REWRITES the file needs the match
    itself, for `.start()` and `.end()` — `tools/newsite.py` splices a
    new value in by offset, and so cannot use `value()`. Sharing the
    pattern is the point; sharing the function is only the usual way of
    doing it.

    Use with `re.M`. The `^` is what stops `name` matching the tail of
    `vcard_name`; see the note at the top of this file.
    """
    return rf'^{re.escape(key)}\s*=\s*"([^"]*)"'


def value(text: str, key: str) -> str:
    """The first `key = "…"` in `text`, stripped. Empty if absent."""
    m = re.search(quoted(key), text, re.M)
    return m.group(1).strip() if m else ""


def values(text: str, key: str) -> "list[str]":
    """Every `key = "…"` in `text`, in order, each stripped.

    For the keys that repeat: one `file` per photograph, one `project`
    per photograph. An empty list when there are none — which reads the
    same as "no photographs", and is the honest answer.
    """
    return [found.strip() for found in re.findall(quoted(key), text, re.M)]


def present(text: str, key: str) -> bool:
    """Is `key` written at all, whatever it says?

    Distinct from `value(…) != ""` and the distinction matters:
    `status = ""` is a field somebody left blank, which is a different
    fault from a field nobody wrote. The checks that report "no status"
    mean the second.
    """
    return re.search(rf'^{re.escape(key)}\s*=\s*"', text, re.M) is not None


def section(text: str, name: str) -> str:
    """The lines under `[name]`, up to the next table. Empty if absent.

    Needed because a bare key is not always the question: there are two
    `access_key` fields in config.toml and they mean opposite things —
    one is the studio's, one is the client's, and reading the wrong one
    would report a live site as ready to launch. Cut the section, then
    read the key inside it.

    Written twice before this: once as `[^\\[]*?` inside a single
    regex, once as a hand-rolled header-then-next-bracket walk in the
    studio panel. The regex version also matched across a comment
    containing `[`, which is a fault waiting for its first comment.
    """
    header = re.search(rf"^\[{re.escape(name)}\]\s*$", text, re.M)
    if not header:
        return ""
    rest = text[header.end():]
    nxt = re.search(r"^\[", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def flag(text: str, key: str) -> bool:
    """`key = true`, as a boolean. Anything else, including absent, is False."""
    return re.search(rf"^{re.escape(key)}\s*=\s*true\s*$", text, re.M) is not None


def front_matter(path: Path) -> str:
    """The TOML between the +++ fences. Empty if there are none."""
    parts = path.read_text(encoding="utf-8").split("+++")
    return parts[1] if len(parts) >= 3 else ""
