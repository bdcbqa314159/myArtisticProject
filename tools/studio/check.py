#!/usr/bin/env python3
"""What the studio panel must never do.

    python3 tools/studio/check.py

The panel writes to the files the site is built from, and it is the one
tool here with a graphical surface — so the things it must refuse are
exactly the things nobody will think to try by hand.

Every case below is a bug that existed. The control-character one wrote
a file that `objects.check()` approved and `zola build` then refused,
which is the shape of failure that matters most: a panel that can break
the site from a text box is not an editor, it is a hazard.

Runs against a COPY. The real content file is never touched.
"""

import re
import struct
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "studio"))

import contextlib                                           # noqa: E402
import io                                                   # noqa: E402

import edit                                                 # noqa: E402
import objects                                              # noqa: E402
import server                                               # noqa: E402

# The panel, as one body of text: the Python that routes and the two
# pages it serves. They were one file; `panel.html` and `list.html` were
# lifted out of it, and every assertion below that looks for a phrase —
# a message the guide quotes, a listener bound in the capture phase —
# has to keep seeing all three or it would pass by looking at less.
STUDIO = ROOT / "tools" / "studio"
PAGES = ("panel.html", "list.html")
def read(name: str) -> str:
    """One part of the panel, or "" if it is not there.

    Tolerant on purpose. Reading them eagerly raised FileNotFoundError
    at import and the guard that exists to NAME the missing page never
    ran — a traceback instead of one sentence saying which file to put
    back.
    """
    page = STUDIO / name
    return page.read_text(encoding="utf-8") if page.exists() else ""


SERVER = "\n".join([read("server.py")] + [read(name) for name in PAGES])


def a_jpeg_of(width: int, height: int) -> bytes:
    """A JPEG header that claims these dimensions, and no image data.

    Enough for a size reader, which is all the pixel guard looks at.
    Writing a real encoder here would test Pillow, which this project
    does not have and does not want.
    """
    sof0 = (b"\xff\xc0"
            + struct.pack(">HBHHB", 17, 8, height, width, 3)
            + b"\x00" * 9)
    return (b"\xff\xd8\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00"
            + b"\x00" * 9 + sof0 + b"0" * 2000)


def _object_after(text: str, at: int) -> "str | None":
    """The `{...}` starting at `at`, brace-matched. None if it never closes.

    Brace-matched rather than matched by regex because every interesting
    call spans lines and contains nested objects — `[^}]*` stops at the
    first inner brace and silently describes half the call.
    """
    if at >= len(text) or text[at] != "{":
        return None
    depth = 0
    for i in range(at, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[at:i + 1]
    return None


def _no_comments(js: str) -> str:
    """The page with its JavaScript comments blanked out.

    They are full of colons and commas — "the header is
    `data:<type>;base64,`" sits inside one of the very object literals
    read below — and a parser that counts punctuation without doing this
    reads the prose as keys.
    """
    js = re.sub(r"/\*.*?\*/", " ", js, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", " ", js)


def _top_level_keys(body: str) -> "set[str]":
    """The keys of one object literal, not its values.

    Split on top-level commas, then take what is before the first
    colon. Taking anything before a comma instead counted `project:
    reel` as sending both `project` and `reel` — the value read as a
    shorthand key.
    """
    depth, pieces, word = 0, [], ""
    for ch in body[1:-1]:
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if depth == 0 and ch == ",":
            pieces.append(word)
            word = ""
            continue
        word += ch
    pieces.append(word)

    keys = set()
    for piece in pieces:
        name = piece.split(":", 1)[0].strip()     # `{alt}` is shorthand
        if re.fullmatch(r"[a-z_]+", name):
            keys.add(name)
    return keys


def routes_sent(page: str) -> "dict[str, set[str]]":
    """Each route the panel posts to, and the keys it puts in the body."""
    page = _no_comments(page)
    found: "dict[str, set[str]]" = {}
    for call in re.finditer(r'(?:send|post)\("/([a-z-]+)",\s*', page):
        route = call.group(1)
        body = _object_after(page, call.end())
        if body is None:
            # Loud rather than absent: a call this cannot read is a
            # route this check is not covering, and silence there is
            # how a check comes to mean nothing.
            found.setdefault(route, set()).add("unreadable-call")
            continue
        found.setdefault(route, set()).update(_top_level_keys(body))
    return found


def keys_read(source: str, route: str) -> "set[str] | None":
    """The body keys the server reads inside its branch for `route`.

    None when there is no branch at all, which is a different fault
    from a branch that reads the wrong names.

    ANCHORED ON THE BRANCH, not on the route name. `route ==
    "showreel"` first appears in the size cap above the chain —
    `168 * 1024 * 1024 if route == "showreel"` — so matching the name
    alone sliced from there to the end and reported every key in every
    branch, identically, for two different routes. It looked like a
    check finding faults and was a check reading the wrong text.
    """
    start = re.search(rf'(?m)^[ \t]*(?:el)?if route == "{re.escape(route)}":',
                      source)
    if not start:
        return None
    rest = source[start.end():]
    nxt = re.search(r'(?m)^[ \t]*(?:elif route == |else:)', rest)
    return set(re.findall(r'body\.get\("([a-z_]+)"',
                          rest[: nxt.start()] if nxt else rest))


def without_portfolio(page: str) -> str:
    """The page with its projects and photographs taken out.

    The real page carries a full portfolio — five projects on some
    references, which is the cap — so adding two more is refused for a
    reason that has nothing to do with what is being tested. Stripping
    first makes these cases independent of how full the page happens to
    be, the same lesson as asserting deltas rather than totals.
    """
    out, skip = [], False
    for line in page.splitlines(keepends=True):
        if line.startswith("[[extra.project]]") or line.startswith("[[extra.photo]]"):
            skip = True
            continue
        if skip and (line.startswith("[[") or line.startswith("# ----")):
            skip = False
        if not skip:
            out.append(line)
    return "".join(out)


def main() -> int:
    bad: "list[str]" = []
    # Counted as they run, never written down. The number at the end was
    # a literal, and a literal goes stale the first time a check is
    # added without anyone remembering to raise it — so the line said 58
    # while the file asserted something else.
    points = 0

    def ok(condition: bool, what: str) -> None:
        nonlocal points
        points += 1
        if not condition:
            bad.append(what)

    def saying(call: "Callable[..., object]", fragment: str,
               what: str) -> None:
        """Refused, AND for the stated reason.

        Several of these guards are doubled: remove the early, friendly
        one and `objects.check()` still refuses inside `_commit`. Good
        for safety and useless for testing — mutation showed the early
        guard could be deleted with every assertion still passing. So
        where the MESSAGE is the thing a person acts on, the message is
        what gets asserted.
        """
        nonlocal points
        points += 1
        try:
            call()
        except edit.Refused as problem:
            if fragment.lower() not in str(problem).lower():
                bad.append(f"{what} — refused, but said {str(problem)!r}")
            return
        except Exception as problem:                        # noqa: BLE001
            bad.append(f"{what} — raised {problem!r} instead of refusing")
            return
        bad.append(what)

    def refuses(call: "Callable[..., object]", what: str) -> None:
        nonlocal points
        points += 1
        try:
            call()
        except edit.Refused:
            return
        except Exception as problem:                        # noqa: BLE001
            bad.append(f"{what} — raised {problem!r} instead of refusing")
            return
        bad.append(what)

    # The writers report what they did, which is right for a person and
    # noise for a test.
    # What the real paths are, so they can be put back. The verbs reach
    # them through the module that owns them — `edit.surgery` — which is
    # what makes redirecting them work at all; it also means a path left
    # pointing at a deleted temporary directory breaks every check after
    # this block rather than being harmlessly ignored. It did.
    real = (edit.surgery.ROOT, edit.surgery.CONTENT, edit.surgery.CONFIG,
            objects.CONTENT)
    untouched = real[1].read_bytes()
    # And what the real content directory holds. The bytes of one file
    # are not enough: the verb that attaches a photograph writes it to
    # `ROOT/content/<name>`, and when only the front-matter path was
    # redirected this check dropped real image files into the
    # repository — noticed by `git status`, not by the check.
    around = {f.name for f in (real[0] / "content").iterdir()}

    with tempfile.TemporaryDirectory() as raw, contextlib.redirect_stdout(io.StringIO()):
        tmp = Path(raw)
        shutil.copytree(ROOT / "content", tmp / "content")
        # ROOT as well as CONTENT. `attach` writes the photograph to
        # `ROOT/content/<name>`, so patching only the front-matter path
        # left this check dropping real image files into the repository —
        # found by `git status`, not by the check, which is the wrong way
        # round and the reason it is written down here.
        edit.surgery.ROOT = tmp
        edit.surgery.CONTENT = tmp / "content" / "_index.md"
        # `_commit` re-checks with objects.check(), which reads its OWN
        # path — so without this the panel's safety net was validating
        # the real file while the test edited a copy, and every refusal
        # it is supposed to make looked like an acceptance.
        objects.CONTENT = edit.surgery.CONTENT
        edit.surgery.CONFIG = tmp / "config.toml"
        shutil.copy2(ROOT / "config.toml", edit.surgery.CONFIG)
        full_page = edit.surgery.CONTENT.read_text(encoding="utf-8")
        original = without_portfolio(full_page)
        edit.surgery.CONTENT.write_text(original, encoding="utf-8")

        # --- the characters that cannot be written ----------------------
        # A TOML basic string is ended by a quote and escaped by a
        # backslash — both handled — and is INVALID if it carries a raw
        # control character. That is the whole set, which is why input
        # validation is enough here and no build is needed to prove it.
        for code in (0x00, 0x07, 0x0b, 0x0c, 0x1f, 0x7f):
            refuses(lambda c=code: edit.set_text("about_title", f"a{chr(c)}b"),
                    f"a control character ({code}) was accepted into the page")
        for code in (0x0a, 0x0d):
            refuses(lambda c=code: edit.set_text("about_title", f"a{chr(c)}b"),
                    f"a newline ({code}) was accepted into the page")

        # EVERY writer, not just the one. There are three ways into these
        # files — a page sentence, an object field, a config value — and
        # mutation testing found this: deleting the guard from `write`
        # changed nothing here, because only `set_text` was being tried.
        # A check that covers one of three doors is a check that will be
        # believed about all three.
        refuses(lambda: edit.write("reference", 1, "name", "a\x07b"),
                "a control character was accepted into an object field")
        refuses(lambda: edit.set_config("extra.contact", "vcard_role", "a\x07b"),
                "a control character was accepted into the configuration")
        refuses(lambda: edit.attach("reference", 1, "x.jpg", b"\xff\xd8\xff" + b"0" * 20000,
                                    "a\x07b"),
                "a control character was accepted as a photograph's description")

        # --- the fence this file is held together by ---------------------
        # `+++` separates the front matter from the page, and all four
        # readers of this file find it by splitting on exactly that. A
        # value carrying one halves the front matter. `commit` already
        # undid the write — the audit that found this watched it do so —
        # but what came back named the symptom ("no reference objects at
        # all") and not the cause, so the guard is here, by name, at
        # every door.
        for door, call in (
            ("a sentence", lambda: edit.set_text("about_title", "a +++ b")),
            ("an object field", lambda: edit.write("reference", 1, "name", "a +++ b")),
            ("the configuration",
             lambda: edit.set_config("extra.contact", "vcard_role", "a +++ b")),
        ):
            saying(call, "+++", f"the front-matter fence was accepted into {door}")

        # AND THE REFUSAL CARRIES THE REASON. `commit` runs
        # `objects.check()` with its printing captured, and the first
        # complaint becomes the message. Mutation found this unasserted:
        # break the extraction and every refusal above still refused,
        # just generically — which is the state the audit started from.
        ok(edit.surgery.refusal(
            "\n  CONTENT OBJECTS\n\n    - no pillar objects at all\n"
           ).endswith("no pillar objects at all"),
           "a refusal no longer repeats what the checker said, so the panel "
           "can only report that something was wrong")

        # --- two faces in one sentence -----------------------------------
        # A field may mark a stretch of itself with `((two parens))` and
        # the template turns it into one span. That is only safe while
        # nothing else in a value can be markup, so the angle brackets
        # are refused here rather than escaped later — measured first:
        # 1043 string values across the content and the configuration,
        # not one of which contains either character.
        for door, call in (
            ("a sentence", lambda: edit.set_text("about_title", "A <b>bold</b> idea")),
            ("an object field", lambda: edit.write("reference", 1, "name", "a > b")),
            ("the configuration",
             lambda: edit.set_config("extra.contact", "vcard_role", "<span>")),
        ):
            saying(call, "angle brackets", f"markup was accepted into {door}")

        saying(lambda: edit.set_text("about_title", "Ideas become ((experiences."),
               "never closes",
               "a stretch opened in the second face and never closed was "
               "accepted — everything after it would be set in that face")
        saying(lambda: edit.set_text("about_title", "Ideas )) become"),
               "without opening",
               "a stray closing marker was accepted")
        saying(lambda: edit.set_text("about_title", "((one ((inside another))))"),
               "inside another", "nested markers were accepted")

        # ...and the ordinary ones still are. A refusal that is too broad
        # is its own bug: this is a French site, and the client's own
        # words carry accents, apostrophes and dashes.
        for text in ("Créer, c'est décider", "Déjà — vu", 'He said "oui"',
                     "a\\b", "Ænigma · 100 %", "C++ and the grid",
                     "a++b", "Ideas become ((experiences)).",
                     "Deux ((visages)) dans une ((phrase)).", "Art & Design"):
            try:
                edit.set_text("about_title", text)
            except edit.Refused as problem:
                bad.append(f"ordinary text was refused: {text!r} ({problem})")

        # ...and what was written survives the round trip intact.
        edit.set_text("about_title", 'He said "oui" — déjà')
        line = re.search(r'^about_title = (.*)$',
                         edit.surgery.CONTENT.read_text(encoding="utf-8"), re.M)
        ok(line is not None and line.group(1) == r'"He said \"oui\" — déjà"',
           "a quote in a value was not escaped on the way into the file")

        # --- the allowlist ----------------------------------------------
        # The [extra] block also holds the film, the poster and the
        # navigation. A panel that could reach those could point the page
        # at a film that is not there, or empty the menu.
        for key in ("video", "poster", "nav", "ecosystem_fields",
                    "ecosystem_title", "title", "template"):
            refuses(lambda k=key: edit.set_text(k, "x"),
                    f"{key} is writable from the panel and must not be")

        refuses(lambda: edit.set_text("about_title", ""),
                "an empty value was accepted")
        refuses(lambda: edit.set_text("about_title", "x" * (edit.MAX_LEN + 1)),
                "an over-long value was accepted")

        # --- only above the first object --------------------------------
        # `name` and `text` appear inside every reference too. Writing a
        # heading into a reference would be a quiet disaster to find.
        before = edit.surgery.CONTENT.read_text(encoding="utf-8")
        cut = before.index("\n[[")
        edit.set_text("work_note", "Changed by the check.")
        after = edit.surgery.CONTENT.read_text(encoding="utf-8")
        ok(after[after.index("\n[["):] == before[cut:],
           "writing a page field changed something inside the objects")

        # --- the record is not editable ---------------------------------
        # A verified role is verified by checking it against something.
        # A box a browser could tick would make the gate meaningless.
        for field in ("verified", "verified_on", "evidence", "image"):
            refuses(lambda f=field: edit.write("reference", 1, f, "x"),
                    f"{field} is writable from the panel and must not be")

        # --- a bad edit is undone, not reported ------------------------
        edit.surgery.CONTENT.write_text(original, encoding="utf-8")
        refuses(lambda: edit.write("reference", 1, "name", ""),
                "an empty required field was accepted")
        ok(edit.surgery.CONTENT.read_text(encoding="utf-8") == original,
           "a refused edit left the file changed")

        # --- photographs -------------------------------------------------
        # The panel can now drop a file onto the page, which makes these
        # the checks standing between a portfolio and a broken image.
        jpeg = b"\xff\xd8\xff" + b"0" * 30000
        png = bytes.fromhex("89504e470d0a1a0a") + b"0" * 30000

        saying(lambda: edit.attach("reference", 1, "x.jpg", jpeg, ""),
               "description",
               "a photograph with no description is refused, but not for a "
               "reason anyone can act on")
        refuses(lambda: edit.attach("reference", 1, "x.jpg", b"not an image" * 3000,
                                    "a description"),
                "a file that is not an image was accepted")
        refuses(lambda: edit.attach("reference", 1, "x.jpg", b"", "a description"),
                "an empty file was accepted")
        refuses(lambda: edit.attach("reference", 1, "x.jpg",
                                    b"\xff\xd8\xff" + b"0" * (edit.MAX_IMAGE + 1),
                                    "a description"),
                "a photograph past the size limit was accepted")

        # AND PAST THE PIXEL LIMIT, which the byte limit above does not
        # govern: a 12MB JPEG is comfortably 6000px. The repository a
        # site is kept in is public, so a camera original dropped here
        # is a camera original published. The site never shows one
        # larger than 2000px, so the extra bytes buy a leak and nothing
        # else.
        saying(lambda: edit.attach("reference", 1, "x.jpg",
                                   a_jpeg_of(6000, 4000), "a description"),
               "long edge",
               "a camera original was accepted, or refused without saying "
               "that its size is the problem")
        saying(lambda: edit.attach_photo("r1-a", "x.jpg",
                                        a_jpeg_of(6000, 4000), "a description"),
               "long edge",
               "attach_photo takes a camera original — the reference path is "
               "guarded and the project path is not")
        ok(edit.drops.long_edge(a_jpeg_of(2000, 1333)) == 2000,
           "a 2000px web export is mismeasured, so the limit cannot be trusted")
        ok(edit.drops.long_edge(b"RIFF\x00\x00\x00\x00WEBPVP8 ") is None,
           "an unmeasurable file reports a size instead of None, which would "
           "refuse it on a guess")
        saying(lambda: edit.attach("capability", 1, "x.jpg", jpeg, "a description"),
               "photograph",
               "attaching a photograph to something that has none is refused, "
               "but not for a reason anyone can act on")
        refuses(lambda: edit.attach("reference", 1, "x.jpg", jpeg, edit.UNWRITTEN),
                "the placeholder was accepted as a description")

        # The extension comes from the CONTENT. A PNG called .jpg is a
        # thing people really do send, and a name that lies about what a
        # file is misleads every tool that touches it afterwards.
        edit.attach("reference", 1, "misnamed.jpg", png, "A PNG, misnamed.")
        named = re.search(r'^image = "(.*)"$',
                          edit.surgery.CONTENT.read_text(encoding="utf-8"), re.M)
        ok(named is not None and named.group(1).endswith(".png"),
           "a PNG sent as .jpg was stored under the name it lied about")

        # Never overwrite: another object may point at the file that is
        # already there, and replacing it would change that one silently.
        edit.attach("reference", 2, "misnamed.png", png[:-1] + b"1", "A different one.")
        both = re.findall(r'^image = "(.*)"$',
                          edit.surgery.CONTENT.read_text(encoding="utf-8"), re.M)
        ok(len(set(both)) == len(both),
           "two references ended up pointing at the same photograph")

        # --- projects and their photographs ------------------------------
        # DELTAS, not totals. These asserted an empty page — two
        # projects, two photographs — and the moment the page gained a
        # stand-in portfolio they were measuring the content rather than
        # the change, and failed for being right about the wrong thing.
        edit.surgery.CONTENT.write_text(original, encoding="utf-8")

        roomy = 1

        before_p = {p["id"] for p in objects.blocks(objects.front_matter(), "extra.project")}
        before_s = len(objects.blocks(objects.front_matter(), "extra.photo"))

        edit.add_project(roomy)
        edit.add_project(roomy)
        made = objects.blocks(objects.front_matter(), "extra.project")
        fresh = [p["id"] for p in made if p["id"] not in before_p]
        ok(len(fresh) == 2, f"two adds produced {len(fresh)} project(s)")
        ok(len(set(fresh)) == 2,
           f"a second project did not get its own id: {fresh}")
        ok(all(i.startswith(f"r{roomy}-") for i in fresh),
           f"a project added to reference {roomy} landed elsewhere: {fresh}")

        # Filled to the cap, it says so — rather than failing with the
        # checker's words about a file the reader has never seen.
        for _ in range(3):
            edit.add_project(roomy)
        saying(lambda: edit.add_project(roomy), "already has five",
               "adding to a full reference is refused, but not for a "
               "reason anyone who pressed a button can act on")
        edit.surgery.CONTENT.write_text(original, encoding="utf-8")
        edit.add_project(roomy)
        edit.add_project(roomy)
        fresh = [p["id"] for p in objects.blocks(objects.front_matter(), "extra.project")]

        # `saying`, not `refuses`: the checker refuses these too, so
        # deleting the early guard left every assertion passing and the
        # message useless. Third time this pattern has appeared — the
        # guard that is doubled is the guard that needs its words tested.
        saying(lambda: edit.add_project(0), "no reference 0",
               "a project on reference 0 is refused, but not for a reason "
               "anyone can act on")
        saying(lambda: edit.add_project(99), "no reference 99",
               "a project on reference 99 is refused, but not for a reason "
               "anyone can act on")

        mine = fresh[0] if fresh else "r1-a"
        edit.attach_photo(mine, "une.jpg", jpeg, "Une description.")
        edit.attach_photo(mine, "deux.jpg", jpeg + b"x", "Une autre.")
        shots = objects.blocks(objects.front_matter(), "extra.photo")
        ok(len(shots) == before_s + 2,
           f"a reel did not grow: {len(shots) - before_s} photograph(s) added")
        ok(len({s["file"] for s in shots}) == len(shots),
           "two photographs ended up as the same file")

        saying(lambda: edit.attach_photo(mine, "x.jpg", jpeg, ""),
               "description",
               "a photograph into a reel with no description is refused, but "
               "not for a reason anyone can act on")
        saying(lambda: edit.attach_photo("ghost", "x.jpg", jpeg, "Une description."),
               "no project has the id",
               "a photograph into a project that does not exist is refused, "
               "but not for a reason anyone can act on")
        refuses(lambda: edit.attach_photo(mine, "x.jpg", b"nope" * 3000, "Une description."),
                "a file that is not an image was added to a reel")

        # BOTH OR NEITHER. Removing a project alone leaves its
        # photographs naming something gone — which the checker refuses,
        # so the edit is undone and the button looks broken rather than
        # forbidden.
        edit.remove_project(mine)
        after = objects.front_matter()
        ok(not any(p["id"] == mine for p in objects.blocks(after, "extra.project")),
           "the project was not removed")
        ok(not any(s["project"] == mine for s in objects.blocks(after, "extra.photo")),
           "a removed project left its photographs behind, naming nothing")
        refuses(lambda: edit.remove_project("ghost"),
                "removing a project that does not exist was accepted")

        edit.surgery.CONTENT.write_text(original, encoding="utf-8")
        refuses(lambda: edit.write("reference", 99, "name", "x"),
                "an index past the end was accepted")
        refuses(lambda: edit.write("nonesuch", 1, "name", "x"),
                "an unknown object kind was accepted")

    (edit.surgery.ROOT, edit.surgery.CONTENT, edit.surgery.CONFIG,
     objects.CONTENT) = real

    # THE POINT OF ALL THAT REDIRECTION, asserted rather than assumed.
    # Every verb above writes, and several delete; the client's real
    # content file must come out of it byte for byte. If the paths are
    # ever copied into a second place — a `from .surgery import CONTENT`
    # anywhere — the redirection would quietly miss, the checks would
    # still pass, and this is the line that would not.
    ok(real[1].read_bytes() == untouched,
       "the checks wrote to the REAL content file. They run against a copy; "
       "something is writing through a path that was not redirected")
    strays = sorted({f.name for f in (real[0] / "content").iterdir()} - around)
    ok(not strays,
       f"the checks left {len(strays)} file(s) in the real content directory "
       f"({', '.join(strays[:4])}). A verb is writing through ROOT rather "
       f"than through the module that owns it")

    # --- the panel's own page ------------------------------------------
    # Structural, because the browser half cannot be driven here: the
    # headless browser runs no animation frames and cannot click. These
    # guard the two fixes most likely to be undone by someone tidying.
    # FIRST, because every assertion after it reads that text. A page
    # that has moved or been emptied would otherwise fail fifteen
    # checks at once and name none of them.
    for name in PAGES:
        page = STUDIO / name
        ok(page.exists() and len(page.read_text(encoding="utf-8")) > 2000,
           f"tools/studio/{name} is missing or nearly empty — the panel "
           f"serves it, and the checks below read it")

    ok('doc.addEventListener("click"' in SERVER and "}, true);" in SERVER,
       "the frame's clicks are no longer caught in the capture phase — "
       "bound to elements instead, the site's own handlers run first and "
       "clicking a button to rename it scrolls the page")
    ok("new AbortController()" in SERVER,
       "an edit no longer cleans up its listeners, so a second edit of the "
       "same element saves twice")
    ok("innerText" in SERVER and ".innerHTML" not in SERVER,
       "the panel reads innerHTML somewhere — pasted markup would reach a "
       "line of TOML")
    ok("data-reel" in SERVER and '"/photo"' in SERVER,
       "a photograph can no longer be dropped onto a project's reel")
    ok('"/project-add"' in SERVER and '"/project-remove"' in SERVER,
       "the panel can no longer add or remove a project")
    ok("data-photo" in SERVER and 'ev.dataTransfer' in SERVER,
       "the panel no longer accepts a photograph dropped on the page")
    ok(SERVER.count('doc.addEventListener("dragover"') >= 1
       and SERVER.count('doc.addEventListener("drop"') >= 1,
       "a file dropped OUTSIDE a photograph is no longer swallowed — the "
       "browser's default navigates the frame away to the bare file, and "
       "there is no obvious way back")
    ok("cache: \"no-store\"" in SERVER,
       "the rebuild poll can be served from cache, which would make it "
       "see the old page for ever")

    # --- the guide quotes the panel, so the panel must still say it ----
    #
    # GUIDE.fr.md walks a non-technical reader through the panel in
    # French, quoting its English wording at each step. The moment a
    # message is reworded the guide describes something that is not on
    # screen — which is the usual way a handover document turns into a
    # lie, and the reason OBJECTS.md is generated rather than written.
    guide = ROOT / "GUIDE.fr.md"
    # TRACKED, so absent means gone rather than not-yet-written — and a
    # guard that carries on would take this whole assertion with it in
    # silence, which is the shape audit five spent its time on.
    if not guide.exists():
        bad.append("GUIDE.fr.md is not there, so nothing checked that the "
                   "guide still describes the panel a client is being "
                   "walked through")
    else:
        quoted = set(re.findall(r"«\s*(.*?)\s*»", guide.read_text(encoding="utf-8")))
        for phrase in sorted(quoted):
            # Typographic quotes are the guide's; the source uses plain
            # ones, and the ellipsis survives either way.
            if phrase.replace("\u2019", "'") not in SERVER:
                bad.append(
                    f"GUIDE.fr.md quotes the panel saying {phrase!r}, and it "
                    "does not say that any more"
                )

    # ---- the allowlist has to keep up with the page --------------------
    #
    # TEXT_FIELDS decides what prose the panel may change. It fell a long
    # way behind without anyone noticing: the contact form arrived with
    # seventeen sentences of its own and not one was added, so the only
    # part of the page that answers a visitor was the only part nobody
    # could reword. Nothing said so, because an allowlist is silent
    # about what is not on it.
    #
    # This compares it against what the template actually renders.
    import re as _re
    edit_src = (STUDIO / "edit" / "words.py").read_text(encoding="utf-8")
    allowed = set(_re.findall(
        r'^\s*"([a-z_]+)":',
        edit_src[edit_src.index("TEXT_FIELDS"):edit_src.index("def set_text")],
        _re.M))
    template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    shown = set(_re.findall(r"\be\.([a-z_]+)", template))
    # Only the scalars, which live BEFORE the first [[array]] — the same
    # cut `set_text` makes. Without it `project = "r1-a"` inside a
    # photograph counts as a page-level field and the check reports a
    # name nobody can act on.
    body = (ROOT / "content" / "_index.md").read_text(encoding="utf-8")
    front = body.split("+++")[1] if body.count("+++") >= 2 else body
    cut = front.find("\n[[")
    prose = set(_re.findall(r'^([a-z_]+)\s*=\s*"',
                           front if cut < 0 else front[:cut], _re.M))

    # Written by a verb of their own, never typed: `attach_showreel`
    # puts the film and its still in place and sets these to the paths
    # it chose. A text box pointing at a file that is not there is a
    # broken player.
    BY_A_VERB = {"video", "poster"}

    behind = sorted((shown & prose) - allowed - BY_A_VERB)
    if behind:
        bad.append(
            f"the panel cannot change {len(behind)} piece(s) of prose the page "
            f"shows: {', '.join(behind)}. Add them to TEXT_FIELDS in "
            f"tools/studio/edit/words.py, or to BY_A_VERB here if something "
            f"else "
            f"writes them"
        )

    # ---- and on the allowlist is not the same as reachable -------------
    #
    # The panel edits what is MARKED: a field that is allowed and
    # rendered but carries no `data-edit` is a word nobody can click,
    # and nothing said so either. Twenty-five were in that state at
    # once, the whole contact form among them.
    marked = set(_re.findall(r'data-edit="([a-z_]+)"', template))

    # Except the replies the form speaks while a message is sent. They
    # are never on the page as text — they live inside the `data-says`
    # JSON and are put on screen by the script — so there is nothing to
    # click, and they are reworded from the words list on /form, which
    # the next check holds to listing every one of them.
    ONLY_AS_A_REPLY = {
        "err_mail_invalid", "err_mail_long", "err_mail_missing",
        "err_mail_one", "err_message_bad", "err_message_links",
        "err_message_long", "err_message_missing", "err_subject",
        "form_sending", "form_sent", "form_failed", "form_offline",
    }
    unreachable = sorted((allowed & shown & prose)
                         - marked - ONLY_AS_A_REPLY - BY_A_VERB)
    if unreachable:
        bad.append(
            f"{len(unreachable)} piece(s) of prose the panel is allowed to "
            f"change cannot be clicked: {', '.join(unreachable)}. Mark them "
            f"with data-edit in templates/index.html, or say here why there "
            f"is nothing to click"
        )

    # ---- and every sentence has a second way in -------------------------
    #
    # Rendered, not grepped: the list is only useful if it actually
    # holds every field the panel is allowed to change, and a mention
    # of `words_section` in the source says nothing about that.
    listed = set(_re.findall(r'data-text="([a-z_]+)"', server.words_section()))
    absent = sorted(set(edit.TEXT_FIELDS) - listed)
    if absent:
        bad.append(
            f"the words list on /form does not offer {len(absent)} field(s) "
            f"the panel may change: {', '.join(absent)}. Add them to "
            f"words_section in tools/studio/server.py, or take them off "
            f"TEXT_FIELDS — for anything not rendered on the page, that "
            f"list is the only way in"
        )
    ok(listed >= ONLY_AS_A_REPLY,
       "the form's replies are on no page and now on no list either — "
       "there is no way left to reword a single one of them")

    ok('"/logo"' in SERVER and "marks_section" in SERVER,
       "the panel can no longer put the client's own logo in place, so the "
       "browser tab keeps the drawn stand-in with nothing saying how to "
       "replace it")
    ok('"/logo-remove"' in SERVER,
       "a logo can be put in place and not taken back off")
    ok('"/font"' in SERVER and "faces_section" in SERVER,
       "the panel can no longer put their typeface in place, so a font stack "
       "can be named with nothing loading it — which is the state the "
       "section exists to make visible")
    ok('"/font-remove"' in SERVER,
       "a typeface can be put in place and not taken back off")

    # The message box is a modal dialog and the button that opens it is
    # itself a word to edit — so in the panel that click is caught and
    # the form is never seen. The panel adds its own way in.
    ok("box.showModal()" in SERVER,
       "the panel no longer opens the message box, so the twelve words "
       "inside it are marked and unreachable")

    # ---- the two halves agree about what is being sent ------------------
    #
    # The panel is a browser talking to a local server over JSON, which
    # means the key names are a contract written twice and enforced
    # nowhere. `/showreel` and `/dossier` sent `file` carrying a whole
    # data URL while the server read `data` expecting bare base64 — so a
    # film and a document could not be attached, and the only symptom
    # was the panel saying something had gone wrong.
    #
    # `ruff`'s F821 caught the other half of that bug, because the
    # server read those keys off a name it did not have. This catches the
    # half a linter cannot see: both sides defined, neither agreeing.
    for route, sent in sorted(routes_sent(read("panel.html")).items()):
        read_here = keys_read(read("server.py"), route)
        if read_here is None:
            bad.append(f"/{route} is sent by the panel and the server has no "
                       f"branch for it")
            continue
        for key in sorted(sent - read_here):
            bad.append(f"/{route}: the panel sends {key!r} and the server "
                       f"never reads it")
        for key in sorted(read_here - sent):
            bad.append(f"/{route}: the server reads {key!r} and the panel "
                       f"never sends it")
        points += 1

    if bad:
        print("\n  THE STUDIO PANEL\n")
        for b in bad:
            print(f"    - {b}")
        print()
        return 1

    print(f"\n  studio: the panel refuses what it must, at {points} points, "
          f"and the guide still quotes it correctly\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
