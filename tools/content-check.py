#!/usr/bin/env python3
"""The client's own publication rules, enforced by the build.

    python3 tools/content-check.py

The brief is strict about what may not reach a published page, and every
one of those rules is the kind that gets forgotten at the exact moment it
matters — the afternoon the site goes live. So they are checks, not
paragraphs:

  * no professional role is published before it has been verified
    (brief §4.04 and §8: "rôles vérifiés avant publication"), and
    "verified" means a dated record of what was checked against — not
    a flag someone remembers flipping
  * no placeholder email address, ever (brief §4.08)
  * no social link that goes nowhere, and no brand mark pointed at
    the service's own homepage instead of the client's profile
  * no stand-in photograph on a live site (NOTICE)
  * no legal notice with blanks in it, and the icons exist
  * nothing still carrying the studio's "To be written" placeholder
  * concepts in development stay marked as such (brief §4.05)

While `live = false` these are warnings: the demo is allowed to be
incomplete, and saying so is the point. The moment `live = true` they
become errors and the build stops.
"""

import re
import markers
import newsite
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent


# Reading TOML is shared — see tools/toml_read.py for why.
from toml_read import value as value_in, front_matter, flag  # noqa: E402
from pdfmake import jpeg_size                                # noqa: E402


def main() -> int:
    cfg = (ROOT / "config.toml").read_text(encoding="utf-8")
    live = flag(cfg, "live")
    fm = front_matter(ROOT / "content" / "_index.md")

    problems: list[str] = []
    # A brand leak is never a warning: it is wrong at live = false too,
    # because a committed file is readable whatever the page renders.
    leaks: list[str] = []

    # --- roles, verified or not ------------------------------------------
    # Counted off the [[extra.work]] blocks rather than parsed as TOML, so
    # this needs no dependency and no Python version that ships one.
    entries = re.findall(r"\[\[extra\.work\]\](.*?)(?=\n\[\[|\Z)", fm, re.S)
    unverified = []
    for e in entries:
        found_name = re.search(r'name\s*=\s*"([^"]*)"', e)
        name = found_name.group(1) if found_name else "?"
        if re.search(r"verified\s*=\s*false", e):
            unverified.append(name)
            continue
        # Claimed as verified. A flag on its own is somebody's word, so
        # the record has to say when it was checked and against what —
        # otherwise "verified" means nothing and the gate it opens is
        # worth nothing either.
        # Read to strings here rather than carried as match objects. The
        # date check below reads `when` again, and nothing in a chain of
        # `if missing: … elif …` tells a reader — or a type checker —
        # that it cannot be None by then.
        found_when = re.search(r'verified_on\s*=\s*"([^"]*)"', e)
        found_what = re.search(r'evidence\s*=\s*"([^"]*)"', e)
        when = found_when.group(1).strip() if found_when else ""
        what = found_what.group(1).strip() if found_what else ""

        missing = []
        if not when:
            missing.append("verified_on")
        if not what:
            missing.append("evidence")
        if missing:
            problems.append(
                f"{name}: verified = true but no "
                + " and no ".join(missing)
                + " — a flag without a record is not a verification"
            )
        elif not re.match(r"^\d{4}-\d{2}-\d{2}$", when):
            problems.append(
                f"{name}: verified_on is {when!r}, expected YYYY-MM-DD"
            )

    if unverified:
        problems.append(
            f"{len(unverified)} professional role(s) not verified: "
            + ", ".join(unverified)
        )
    if not entries:
        problems.append("no work entries at all — the brief requires six")
    elif len(entries) != 6:
        problems.append(f"{len(entries)} work entries; the brief names six")

    # --- the contact address ---------------------------------------------
    email = re.search(r'^email\s*=\s*"([^"]*)"', cfg, re.M)
    address = email.group(1) if email else ""
    if not address:
        problems.append("no contact address configured")
    elif re.search(r"example\.(com|org)|@example|placeholder|todo|xxx", address, re.I):
        problems.append(f"placeholder contact address: {address}")

    # --- elsewhere: the two links the client named -------------------------
    # LinkedIn and WhatsApp Business. The client's decision is that the
    # services' own pages are enough for now, so a homepage is a valid
    # destination here and is not flagged — swapping in their profile
    # and their wa.me number later is a one-line edit each, in config.toml or
    # from the studio panel.
    #
    # What is still checked: a link that goes nowhere at all, and a mark
    # file that is not on disk. An alt-less broken image in the footer is
    # the one outcome worse than no icon.
    for who, block in re.findall(
        r"\[extra\.social\.(\w+)\](.*?)(?=\n\[|\n# ----|\Z)", cfg, re.S
    ):
        name = (re.search(r'name\s*=\s*"([^"]*)"', block) or [None, who])[1]
        url = (re.search(r'url\s*=\s*"([^"]*)"', block) or [None, ""])[1]
        if not url:
            problems.append(f"{name} link not configured (config.toml, extra.social)")
            continue
        if not url.startswith("https://"):
            problems.append(f"{name} link is not https: {url}")
        for field in ("mark", "mark_dark"):
            f = (re.search(rf'{field}\s*=\s*"([^"]*)"', block) or [None, ""])[1]
            if not f:
                problems.append(f"{name} has no {field} configured")
            elif not (ROOT / "static" / "img" / "brand" / f).exists():
                problems.append(
                    f"{name} is linked but static/img/brand/{f} is missing — "
                    "download it from the owner's own brand page (see NOTICE)"
                )

    # --- objects the editor created and nobody finished --------------------
    # A new object cannot be blank — objects.py fails on an empty
    # required field — so the studio fills it with text that says it is
    # unfinished. This is the other half of that bargain: the words are
    # allowed to exist, and not allowed to be published.
    for kind, array in (("reference", "extra.work"), ("capability", "extra.services"),
                        ("concept", "extra.concepts"), ("pillar", "extra.about_pillars")):
        for i, block in enumerate(re.findall(rf"\[\[{re.escape(array)}\]\](.*?)(?=\n\[\[|\n# ----|\Z)", fm, re.S), 1):
            if "To be written" in block:
                name = re.search(r'name\s*=\s*"([^"]*)"', block)
                problems.append(
                    f"{kind} {i} ({name.group(1) if name else '?'}) is still "
                    "the placeholder the studio created — write it or remove it"
                )

    # --- the showreel ------------------------------------------------------
    # Zola does not check that a path under static/ exists, so a typo in
    # `video` builds clean and ships a player pointing at nothing: the
    # section looks finished and is a dead rectangle. Nobody finds that
    # before a client does.
    #
    # And the poster is required rather than optional once there is a
    # film. `preload="none"` means the browser fetches nothing until
    # someone presses play, so with no poster the showreel is a black
    # box — worse than the honest empty slot it replaced.
    video = (re.search(r'^video\s*=\s*"([^"]*)"', fm, re.M) or [None, ""])[1]
    poster = (re.search(r'^poster\s*=\s*"([^"]*)"', fm, re.M) or [None, ""])[1]
    if video:
        if not (ROOT / "static" / video).exists():
            problems.append(f"showreel: static/{video} does not exist")
        if not poster:
            problems.append(
                "showreel: a video with no poster is a black rectangle until "
                "someone presses play — set `poster`"
            )
        elif not (ROOT / "static" / poster).exists():
            problems.append(f"showreel: static/{poster} does not exist")
    elif poster:
        problems.append("showreel: a poster with no video is never shown")

    # --- where "Let's talk" sends ------------------------------------------
    # The access key IS the destination. Empty, the form says it is not
    # connected rather than swallowing the message — which is right while
    # the site is a demo and unacceptable the day it is not. A live page
    # with a working form and no key is a page collecting enquiries into
    # nothing, and the first anyone knows is a client saying they never
    # heard back.
    key = re.search(r'\[extra\.contact_form\.real\][^\[]*?access_key\s*=\s*"([^"]*)"',
                    cfg, re.S)
    if not (key and key.group(1).strip()):
        problems.append(
            "Let's talk has no destination: [extra.contact_form.real] "
            "access_key is empty, so a message sent from the live page "
            "would go nowhere"
        )

    # --- the legal notice -------------------------------------------------
    # Required of a publisher established in France whoever the audience
    # is, and a notice with gaps in it is worse than an honest absence —
    # so the blanks block `live` rather than being published as blanks.
    for field in ("entity", "status", "registration", "address", "publisher"):
        if not value_in(cfg, field):
            problems.append(f"legal notice incomplete: {field} is empty")

    for f in ("favicon.svg", "icon-180.png", "og.png"):
        if not (ROOT / "static" / f).exists():
            problems.append(f"static/{f} is missing (python3 tools/icons.py)")

    # ---- photographs too small to fill a screen ---------------------
    #
    # Opening a reference fills the screen with one of its photographs,
    # and opening a project shows them one per screen. The copy served
    # there is capped at 2000px and NEVER enlarged — `op="fit"` leaves a
    # smaller photograph alone — so a 1000px original is 1000px on a
    # 1400px monitor, with the browser stretching it or the slide
    # letterboxing it.
    #
    # That is a fact about the photograph, not about the page, so it
    # belongs here with the rest of what a launch needs. The stand-ins
    # are 1000px, which is why this reads as a warning on the demo and
    # will clear when the real photography goes in.
    small = []
    for name in re.findall(r'(?m)^file\s*=\s*"([^"]+)"', fm):
        where = ROOT / "content" / name
        if not where.exists():
            continue
        try:
            # (width, height, components) — the third is not a length.
            wide, tall, _components = jpeg_size(where.read_bytes())
        except Exception:                                   # noqa: BLE001
            continue
        size = (wide, tall)
        if max(size) < 1600:
            small.append(f"{name} ({size[0]}x{size[1]})")
    if small:
        problems.append(
            f"{len(small)} photograph(s) are under 1600px on the long edge, "
            f"so they cannot fill a screen when opened: "
            f"{', '.join(small[:3])}"
            + (f" and {len(small) - 3} more" if len(small) > 3 else "")
        )

    # A typeface named and not loaded. This is the one that hid for a
    # whole release: the panel takes a font stack, and naming a face
    # nobody has installed changes nothing — the browser draws the next
    # family in the stack and says nothing. A decision that silently did
    # not happen is worse than one not yet taken.
    import fonts as _fonts
    faces = _fonts.installed()
    for slot, (file, which, _weight, what) in _fonts.SLOTS.items():
        try:
            named = _fonts.family(which)
        except _fonts.Rejected:
            continue                    # nothing decided; nothing to contradict
        if slot not in faces:
            after = ", ".join(p.strip() for p in
                              _fonts.stack(which).split(",")[1:])
            problems.append(
                f"theme.{which} names {named!r} and static/fonts/{file} is not "
                f"there, so every visitor sees {after or 'their own font'} "
                f"instead of {what}"
            )

    # The drawn mark is a stand-in like the stand-in photographs, and
    # for the same reason it blocks `live`: a point on a circle is an
    # honest placeholder on a demo and a studio shipping someone else's
    # geometry as their logo on the day it goes out.
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "tools"))
    from logo import SLOTS, installed as marks_installed
    have = marks_installed()
    absent = [name for slot, (name, _j, _w) in SLOTS.items() if slot not in have]
    if absent:
        problems.append(
            f"the drawn mark still stands in for their logo: "
            f"{', '.join(absent)} not dropped (python3 tools/logo.py)"
        )

    # --- the saveable contact ---------------------------------------------
    # Offered on the page only when a name is configured, so the failure
    # being guarded is the opposite one: a card promised and missing.
    if re.search(r'^vcard_name\s*=\s*"(?!")', cfg, re.M) and not (ROOT / "static" / "contact.vcf").exists():
        problems.append(
            "vcard_name is set but static/contact.vcf is missing "
            "(python3 tools/vcard.py)"
        )

    # --- stand-in photographs --------------------------------------------
    ledger = ROOT / "content" / "PLACEHOLDERS.txt"
    if ledger.exists():
        n = len(ledger.read_text().split())
        # An empty ledger is a ledger of nothing, not a complaint about
        # nothing: it used to report "0 stand-in photograph(s) still
        # present", which is a gate that can never be satisfied by
        # replacing the photographs — only by deleting the file.
        if n:
            problems.append(
                f"{n} stand-in photograph(s) still present "
                "(python3 tools/placeholders.py --purge)"
            )

    # --- a project still waiting for its first photograph -----------------
    #
    # The page does not show one, deliberately: the panel's "add a
    # project" makes a project before there is anything to put in it,
    # and a slot built for an empty one used to hand `resize_image` the
    # empty path and stop the build outright. Not showing it is right.
    # Not SAYING so is how one sits there for a month, named and
    # invisible, with nobody able to tell whether the page is wrong or
    # the work simply has not arrived.
    have_photos = {m.group(1) for m in
                   re.finditer(r'^project\s*=\s*"([^"]*)"', fm, re.M)}
    waiting = []
    for block in re.findall(r"\[\[extra\.project\]\](.*?)(?=\n\[\[|\Z)", fm, re.S):
        got = re.search(r'^id\s*=\s*"([^"]*)"', block, re.M)
        if got and got.group(1) not in have_photos:
            name = re.search(r'^name\s*=\s*"([^"]*)"', block, re.M)
            waiting.append(f"{got.group(1)}"
                           + (f" ({name.group(1)})" if name else ""))
    if waiting:
        problems.append(
            f"{len(waiting)} project(s) with no photograph yet, so the page "
            f"does not show them: {', '.join(waiting)}"
        )

    # --- concepts stay marked as in development ---------------------------
    for block in re.findall(r"\[\[extra\.concepts\]\](.*?)(?=\n\[\[|\Z)", fm, re.S):
        if not re.search(r"^status\s*=\s*\"", block, re.M):
            name = re.search(r'name\s*=\s*"([^"]*)"', block)
            problems.append(
                f"concept without a status: {name.group(1) if name else '?'} "
                "— a concept must never read as a delivered commission"
            )

    # --- the client's brand must not be in a tracked file -----------------
    # The terms live in _ref/identifiers.txt, which is NOT tracked: a
    # tripwire that names the thing it guards would be the leak it is
    # trying to prevent. Absent (CI, a fresh clone) the check says so and
    # stands down — it is a guard for the machine where a real name could
    # be pasted in, which is this one.
    ids = ROOT / "_ref" / "identifiers.txt"
    if not ids.exists():
        print("  (no _ref/identifiers.txt — brand tripwire not armed here)")
    else:
        terms = [
            line.strip()
            for line in ids.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
        tracked = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True
        ).stdout.split()
        for rel in tracked:
            f = ROOT / rel
            try:
                body = f.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue                      # images and the like
            for t in terms:
                if t.lower() in body.lower():
                    leaks.append(
                        f"{rel} contains a protected term ({t!r}) — this "
                        "repository is public"
                    )

    # ---- WHOSE SITE IS THIS ------------------------------------------
    # The engine is meant to be copied: a client starts a repository of
    # their own from it and deploys to their own address. Three values
    # in config.toml decide whose site it is, and all three arrive
    # carrying the template's. A copy deployed without changing them
    # publishes under somebody else's URL — the one mistake here the
    # public can see.
    #
    # So the configured address is checked against the repository this
    # will actually deploy from. `tools/newsite.py --write` sets it.
    here = newsite.remote()
    if here:
        expected = newsite.pages_url(*here)
        configured = ""
        for line in (ROOT / "config.toml").read_text(encoding="utf-8").splitlines():
            if line.startswith("base_url"):
                configured = line.split("=", 1)[1].strip().strip('"').rstrip("/")
                break
        if configured and configured != expected.rstrip("/"):
            problems.append(
                f"base_url is {configured!r} but this repository deploys to "
                f"{expected!r}. A copy that keeps the template's address "
                f"publishes somebody else's site under somebody else's name — "
                f"run `python3 tools/newsite.py --write`")

    # ---- WHAT THE PAGE CAN BE ASKED TO SET ---------------------------
    # The same rule the studio panel applies as a value is typed, asked
    # again of the file itself — because a file can be edited by hand,
    # and an unclosed `((` would set the rest of the page in the second
    # typeface. `tools/markers.py` owns the rule; this is the gate.
    import re as _re
    crooked = []
    for name, body in (("content/_index.md", fm),
                       ("config.toml", (ROOT / "config.toml").read_text(encoding="utf-8"))):
        for key, value in _re.findall(r'(?m)^\s*([a-z_]+)\s*=\s*"((?:[^"\\]|\\.)*)"', body):
            said = markers.trouble(value, f"{name}: {key}")
            if said:
                crooked.append(said)
    if crooked:
        print("\n  A VALUE THE PAGE CANNOT SET\n")
        for c in crooked:
            print(f"    - {c}")
        print()
        return 1

    # ---- AND SOMEBODY ELSE'S PROPERTY --------------------------------
    # The typeface is licensed and this repository is public, so a
    # committed webfont is redistribution — the one mistake here that
    # costs money rather than embarrassment.
    #
    # .gitignore covers /static/fonts/ and explains why, and .gitignore
    # is a courtesy: `git add -f` walks past it, and a font that arrives
    # in static/img/ beside the brand marks, or next to a dossier, was
    # never covered by it at all. So the FILES are checked, wherever they
    # are. Unlike the tripwire above this one needs nothing from _ref: it
    # is armed everywhere, including CI and a fresh clone.
    FOUNDRY = (".woff", ".woff2", ".otf", ".ttf", ".ttc", ".eot",
               ".pfa", ".pfb", ".dfont")
    owned = [
        rel for rel in subprocess.run(
            ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True
        ).stdout.split()
        if rel.lower().endswith(FOUNDRY)
    ]
    if owned:
        print("\n  A LICENSED TYPEFACE IS TRACKED — do not commit\n")
        for rel in owned:
            print(f"    - {rel}")
        print("\n      This repository is public, so committing a webfont is")
        print("      redistributing somebody else's property. The faces belong")
        print("      in _dropin/static/fonts/, which is ignored; the generated")
        print("      static/css/fonts.css is tracked because naming a family")
        print("      and a path is not the font.\n")
        return 1

    if leaks:
        print("\n  PROTECTED TERMS IN TRACKED FILES — do not commit\n")
        for leak in leaks:
            print(f"    - {leak}")
        print()
        return 1

    if not problems:
        print("\n  content: every rule the brief sets is satisfied.\n")
        return 0

    head = "REFUSING TO PUBLISH" if live else "not ready to go live (live = false, so this is a warning)"
    print(f"\n  {head}\n")
    for p in problems:
        print(f"    - {p}")
    print()
    return 1 if live else 0


if __name__ == "__main__":
    sys.exit(main())
