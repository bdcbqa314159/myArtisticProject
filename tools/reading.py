#!/usr/bin/env python3
"""The checks that need no browser — made by reading the page.

Lifted out of `tools/render-check.py`, which was 2282 lines doing two
jobs. `browser.py` and `variants.py` came out of it earlier, when it was
2345; this is the rest of that extraction, which had stalled almost
exactly where it began.

THE SEAM IS NOT COSMETIC. A check here is handed the built HTML or the
stylesheet and answers from the text. A check left behind in
render-check.py is handed a `chrome` executable and drives the page.
Those are different instruments with different failure modes — the
first cannot see paint, the second cannot run in CI without a browser —
and the project has been burned by confusing them: a layout box stood
in for what was painted and hid `overflow: clip` for two releases.

Keeping them in one file made that confusion easy. The signature is now
the answer: no `chrome` argument, no browser, no opinion about paint.
"""

import html as html_module
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check(html: str, where: str) -> "list[str]":
    """What must be true of a page a browser has finished with."""
    bad = []

    if 'class="js' not in html and "class='js" not in html and " js" not in html[:400]:
        bad.append(f"{where}: the script never ran — nothing else here means anything")

    # The cover. Both halves: the class that shows it, and the element.
    if "booting" in html[:400]:
        bad.append(f"{where}: still `booting` — the page was never shown")
    # THE CLASS AS A WORD, not as a whole attribute value.
    #
    # This read `'class="loader"' in html` and could never match. A
    # cover is only ever LEFT BEHIND in its leaving state, so the thing
    # on the page at that moment is `class="loader is-leaving"` — and
    # the literal with its closing quote does not appear in it. The one
    # fault this check exists for was the one it could not see.
    # Measured: hiding the cover instead of removing it passed cleanly.
    if re.search(r'class="[^"]*\bloader\b', html):
        bad.append(
            f"{where}: the cover is still in the document. It should be removed, "
            "not hidden — a cover that is merely hidden can come back, and did"
        )

    # NOT asserted: whether a split headline has been released.
    #
    # The `in` class is added inside requestAnimationFrame, and whether
    # that frame runs before --dump-dom captures the page is a race the
    # harness cannot control: the same page gives `split in` at a 1000ms
    # virtual-time budget, `split` at 3000ms, and `split in` again at
    # 8000ms. An assertion over that tests a coincidence, and a check
    # that can fail while the code is right is as useless as one that
    # passes while it is wrong — it only teaches you to ignore it.
    #
    # The screenshots show whether the headline arrived. That is the
    # right instrument for a one-frame question.

    return bad


TALK_BTN = re.compile(r'class="btn(?: primary)? bubble"')


ANY_BTN = re.compile(r'class="?btn[^">]*"?')


def check_marks_declared(css: str) -> "list[str]":
    """Structural: choosing a ground means choosing the marks for it.

    This is the whole reason the marks moved off `prefers-color-scheme`.
    A palette is a block that sets `--bg`; if it may set a ground without
    saying which marks go on it, the two can drift apart again — and the
    drift is invisible until someone looks at that palette on a real
    screen, which is how the last one was found."""
    bad = []
    for block in re.findall(r"\{([^{}]*)\}", css):
        if "--bg:" not in block:
            continue
        for token in ("--mark-for-light", "--mark-for-dark"):
            if token not in block:
                ground = re.search(r"--bg:\s*([^;]+);", block)
                bad.append(
                    f"css: a palette sets a ground "
                    f"({ground.group(1).strip() if ground else '?'}) without "
                    f"setting `{token}`. Every block that chooses `--bg` must "
                    f"choose the marks that go on it")
    return bad


def check_loops_close(css: str) -> "list[str]":
    """Every lap must close — in position, in size, and in velocity.

    This is the fault that was reported: "we have at some point a
    breaking point". There were two, and only one of them was visible
    in the position.

    A Brownian BRIDGE pins x(T) = x(0) and says nothing about the
    derivative, so looping one still breaks. The paths are periodic
    Fourier sums now, which close in every derivative — and this checks
    the consequence rather than the construction: the change in
    velocity across the seam must be no worse than the largest such
    change anywhere else on the lap. If the seam is the roughest point,
    it is a seam."""
    bad = []
    for name, body in re.findall(r"@keyframes (drop-\d+) \{\n(.*?)\n\}", css, re.S):
        pts = [(float(x), float(y), float(sc)) for x, y, sc in re.findall(
            r"translate\((-?[\d.]+)px, (-?[\d.]+)px\) scale\(([\d.]+)\)", body)]
        if len(pts) < 8:
            bad.append(f"css: `@keyframes {name}` has only {len(pts)} waypoints — "
                       f"too few to follow a curve without cornering")
            continue

        gap = math.hypot(pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1])
        if gap > 0.15:
            bad.append(f"css: `@keyframes {name}` ends {gap:.2f}px from where it "
                       f"began, so the word jumps once a lap")

        # The swell closed at a half cycle for three of six words, which
        # snapped the size back by as much as 24% every lap. Invisible
        # in the position, very visible on the page.
        if abs(pts[-1][2] - pts[0][2]) > 0.002:
            bad.append(f"css: `@keyframes {name}` ends at scale "
                       f"{pts[-1][2]:.3f} having begun at {pts[0][2]:.3f} — the "
                       f"word snaps back to size once a lap. The swell needs a "
                       f"whole number of cycles to the lap")

        n = len(pts) - 1
        seg = [(pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1])
               for i in range(n)]
        mean = sum(math.hypot(*v) for v in seg) / n or 1
        jerk = [math.hypot(seg[(i + 1) % n][0] - seg[i][0],
                           seg[(i + 1) % n][1] - seg[i][1]) / mean for i in range(n)]
        if jerk[-1] > max(jerk) * 0.95 and jerk[-1] > 0.2:
            bad.append(f"css: `@keyframes {name}` turns harder at the seam "
                       f"({jerk[-1]:.2f}) than anywhere else on the lap — that "
                       f"is a break, not a drift")
        if max(jerk) > 0.9:
            bad.append(f"css: `@keyframes {name}` changes direction by "
                       f"{max(jerk):.2f} of its own speed in one step. The "
                       f"curve is being sampled too coarsely for its highest "
                       f"mode and the word jerks")
    return bad


def check_cloud_css(css: str) -> "list[str]":
    """No custom property may appear inside the drift keyframes.

    HONEST ABOUT WHAT THIS IS: a structural guard, not a measurement.
    Whether an animation actually runs on the compositor cannot be read
    from JavaScript, and this harness has no way to ask. What it can do
    is hold the shape that makes compositing possible — keyframes whose
    values must be re-resolved from custom properties are computed on
    the main thread, and that is what made the drift land on the pixel
    grid and look stepped on a 1x screen.

    So this fails if the shorter, tempting form comes back. It cannot
    tell you the drift is smooth; it can tell you it is still eligible
    to be."""
    bad = []
    for name, body in re.findall(r"@keyframes (drop-\d+) \{([^}]*(?:\}[^@]*?)*?)\n\}",
                                 css):
        if "var(" in body:
            bad.append(f"css: `@keyframes {name}` uses a custom property. "
                       f"Those keyframes cannot be handed to the compositor, "
                       f"so the drift is computed on the main thread and "
                       f"lands on the pixel grid — which is what made it look "
                       f"stepped on a desktop")
    if not re.search(r"@keyframes drop-1 \{", css):
        bad.append("css: the drift keyframes are gone")
    return bad


def check_no_pdf_served(out: Path) -> "list[str]":
    """Nothing in the built site is a PDF, and no page image is served
    at a size the page does not use.

    The promise is narrow and worth keeping exact: a file the browser
    renders is a file the reader already has, so the only honest version
    of "not downloadable" is that the document was never published. This
    is what holds that true."""
    bad = []
    pdfs = [p for p in out.rglob("*") if p.suffix.lower() == ".pdf"]
    if pdfs:
        bad.append(f"doc: the built site serves {pdfs[0].name}. The PDF is "
                   f"meant to stay behind — only its pages are published")

    # The 1600px originals are build inputs, not output. `ignored_content`
    # keeps them out, and ONLY the `**/` form of the glob does — measured.
    originals = list(out.glob("dossier-*.jpg"))
    if originals:
        bad.append(f"doc: {len(originals)} full-size page image(s) are served "
                   f"as well as the derivatives ({originals[0].name}). Check "
                   f"`ignored_content` in config.toml still starts with `**/`")
    return bad


# Surfaces that cover the screen and are MEANT to be seen through, with
# the reason. Everything else that covers the screen must be opaque and
# must not be sized by the browser's chrome.
# Fixed on purpose, with the reason. Everything else that covers the
# screen must be parked at the scroll position instead — see below.
FIXED_ON_PURPOSE = {
    ".veil": "a blur over the page for a few hundred milliseconds while a "
             "jump happens. It is never the thing a reader is looking at, "
             "and it holds no photograph.",
    ".loader": "the cover, which is up before there is a scroll position to "
               "park at.",
}


SEE_THROUGH_ON_PURPOSE = {
    ".veil": "the crossing veil — a blur over the page for a few hundred "
             "milliseconds while a jump happens, which is the whole effect. "
             "It holds no photograph and takes no pointer events.",
}


def check_full_screen_surfaces(site_css: str) -> "list[str]":
    """Every surface that covers the screen obeys the same two rules.

    THIS EXISTS BECAUSE ONE BUG WAS REPORTED FIVE TIMES. The open
    patchwork's photograph was challenged by Safari's toolbar — it
    shrank when the bar slid in, and the page showed through the gap —
    and each fix addressed the surface that had been reported rather
    than asking what was true of all of them. The carousel and the
    document had both faults the whole time.

    ONE: the height must not depend on the browser's chrome. `dvh` IS
    the chrome by definition, and `inset: 0` with a height as well is
    over-constrained — the browser decides which to drop, and on a
    phone it decided differently than in every browser used to check
    it.

    TWO: the ground must be opaque. A see-through backdrop turns every
    pixel the surface fails to cover into a window onto the page
    underneath, so the smallest slip becomes the front page showing
    through instead of nothing at all.

    Read from the stylesheet rather than a browser: the fault only
    appears on a real phone, so the only thing that can be checked
    everywhere is the rule itself.
    """
    bad = []
    # COMMENTS FIRST. The rule below is explained in a comment that
    # names `inset: 0` and `100dvh` as the things not to do, and the
    # first version of this check read those words as declarations and
    # failed on the very rules that obey it. Three checks in this
    # repository have now been fooled by a comment; strip them before
    # reading anything.
    site_css = re.sub(r"/\*.*?\*/", " ", site_css, flags=re.S)

    # FLATTEN THE MEDIA QUERIES. The rule reader below takes everything
    # before a `{` as a selector, so a rule inside `@media (max-width:
    # 49.9375rem)` was reported as a surface called `49.9375rem)`. The
    # mobile menu lives in one, and a check that cannot name what it
    # found is a check nobody acts on.
    flat = re.sub(r"@media[^{]*\{", " ", site_css)
    for m in re.finditer(r"(?m)^([^\n{}]+)\{([^}]*)\}", flat):
        selector, body = m.group(1).strip(), m.group(2)
        if not re.search(r"(?m)^\s*position:\s*fixed", body):
            continue
        # Covers the screen? Either pinned on all sides, or pinned at the
        # top with a viewport height.
        covers = ("inset: 0" in body
                  or re.search(r"(?m)^\s*height:\s*100[ds]?[lv]?vh", body))
        if not covers:
            continue
        name = selector.split()[-1].split(">")[-1].strip()
        allowed = next((k for k in SEE_THROUGH_ON_PURPOSE if k in selector), None)

        # FIXED CANNOT REACH THE WHOLE SCREEN ON A PHONE.
        #
        # Measured on the device that had the fault: the page is told
        # its viewport is 641px tall, `clientHeight` agrees, and every
        # point past it reads OUTSIDE — while the screen shows content
        # below that line under the floating toolbar. The browser
        # paints a strip it never tells the page about and draws the
        # page's own scrolling content into it. A fixed element is not
        # drawn there. It stops at the top of that strip, and the page
        # shows beneath it.
        #
        # Seven fixes were spent on bigger fixed boxes before that was
        # measured. A surface that must cover the screen is parked at
        # the scroll position instead and becomes ordinary document
        # content, which the browser does paint into the strip.
        if re.search(r"(?m)^\s*position:\s*fixed", body) and not any(
                k in selector for k in FIXED_ON_PURPOSE):
            bad.append(
                f"surfaces: {name} covers the screen with `position: fixed`. "
                f"A fixed element cannot paint into the strip the browser "
                f"keeps below the viewport it reports, so the page shows "
                f"through underneath it. Park it at the scroll position "
                f"(`--open-at`, written by src/work.ts) and let it be part "
                f"of the page")

        if re.search(r"(?m)^\s*height:\s*100dvh", body):
            bad.append(
                f"surfaces: {name} is sized with `100dvh`, which is the "
                f"browser's toolbar by definition — it shrinks the moment the "
                f"bar slides in. Anchor it at the top with `100lvh`")

        has_height = re.search(r"(?m)^\s*height:\s*\S", body)
        if "inset: 0" in body and has_height:
            bad.append(
                f"surfaces: {name} pins both ends with `inset: 0` AND sets a "
                f"height. That is over-constrained, the browser picks which "
                f"to drop, and a phone picked differently from every browser "
                f"this was checked in")

        ground = re.search(r"(?m)^\s*background:\s*([^;]+);", body)
        if ground and "transparent" in ground.group(1) and not allowed:
            bad.append(
                f"surfaces: {name} has a see-through ground "
                f"({ground.group(1).strip()[:48]}). Every pixel it fails to "
                f"cover becomes a window onto the page underneath — which is "
                f"how the front page kept showing behind the photographs. "
                f"Paint the blur in a layer behind it instead")
        if ground is None and not allowed:
            bad.append(
                f"surfaces: {name} covers the screen with no ground of its "
                f"own, so whatever it does not cover is the page itself")
    return bad


def check_form_words(html: str, where: str) -> "list[str]":
    """The form's messages survive the journey into the page.

    They travel as JSON inside an HTML attribute, and they are the
    client's prose — so sooner or later one of them will contain a
    quote, an apostrophe or an ampersand.

    They used to be pasted into the JSON by hand:

        data-says='{"err_mail_missing":"{{ e.err_mail_missing }}", ...}'

    One double quote in any single message broke the whole object.
    `contact.ts` catches the parse failure and falls back to `{}`, so
    EVERY message on the form then showed as its own key —
    "err_mail_missing" where a sentence should be. The page built, and
    content, objects, fr, contact and render all passed in silence.
    Measured, with a quote in one message.
    """
    found = re.search(r"data-says='([^']*)'", html) \
        or re.search(r'data-says="([^"]*)"', html)
    if not found:
        return [f"{where}: the form carries no words at all"]

    raw = html_module.unescape(found.group(1))
    try:
        words = json.loads(raw)
    except ValueError as broken:
        return [f"{where}: the form's messages are not valid JSON "
                f"({broken}). Every one of them will show as its key "
                f"instead of its sentence, and nothing else will say so"]

    # The keys `contact.ts` asks for by name. A missing one shows as the
    # key; an extra one is harmless but means the two have drifted.
    wanted = {"form_sending", "form_sent", "form_failed", "form_offline",
              "err_mail_missing", "err_mail_invalid", "err_mail_long",
              "err_mail_one", "err_subject", "err_message_missing",
              "err_message_long", "err_message_bad", "err_message_links"}
    missing = sorted(wanted - set(words))
    if missing:
        return [f"{where}: the form has no words for {', '.join(missing)} — "
                f"the reader would be shown the key instead"]
    empty = sorted(k for k, v in words.items() if not str(v).strip())
    if empty:
        return [f"{where}: {', '.join(empty)} is empty, which reads as "
                f"nothing happening at all"]
    return []


def check_shape(html: str, where: str) -> "list[str]":
    """The two buttons that open the form look like the form.

    They must not read as the same action as "Explore selected work",
    which moves down the page. The difference is the outline, so this
    asserts the class that carries it — on both, and on nothing else.

    A count, not a presence: the fault worth catching is the shape
    falling off ONE of the two, which a presence check sees as fine."""
    bad = []

    # Every opener of the form, by the attribute that makes it one.
    openers = re.findall(r'<a [^>]*data-talk[^>]*>', html)

    # The CLASS attribute, not the tag. `data-talk` contains "talk" too,
    # so a substring test over the whole tag calls every opener shaped —
    # it passed a mutation only because the minifier happened to put the
    # attributes in an order where it still broke.
    def classes(tag: str) -> "list[str]":
        found = re.search(r'class="([^"]*)"|class=([^\s>]+)', tag)
        return (found.group(1) or found.group(2)).split() if found else []

    shaped = [a for a in openers if "bubble" in classes(a)]
    if len(openers) != 2:
        bad.append(f"{where}: {len(openers)} buttons open the form, expected 2 "
                   "(the hero and the foot of Contact)")
    if len(shaped) != len(openers):
        bad.append(f"{where}: {len(openers) - len(shaped)} of the form's "
                   "buttons has lost its shape — the two must match")

    # And the shape is not on anything that is not an opener. A page
    # where every button is a speech bubble has no distinction left.
    elsewhere = len(TALK_BTN.findall(html)) - len(shaped)
    if elsewhere > 0:
        bad.append(f"{where}: {elsewhere} button(s) wear the form's shape "
                   "without opening the form")

    return bad


def check_shape_css(css: str) -> "list[str]":
    """The shape is a shape, and the press is untouched.

    `.btn.talk` may change the outline. What it must not do is restate
    `transform` or `transition`, which is where the press and the
    release live — the brief was explicit that the press survives and
    only the shape changes. A `transform` on the rule itself would
    compete with `:active`; one on `::after` only moves the ellipsis."""
    bad = []

    rule = re.search(r"\.btn\.bubble\s*\{([^}]*)\}", css)
    if rule is None:
        return ["css: `.btn.bubble` is gone — the two buttons have no shape"]
    body = rule.group(1)
    if "border-radius" not in body:
        bad.append("css: `.btn.bubble` no longer changes the outline")
    for forbidden in ("transform", "transition", "animation"):
        if forbidden in body:
            bad.append(f"css: `.btn.bubble` sets `{forbidden}`, which is what "
                       "the press is made of — the shape may change, the "
                       "press may not")

    # The press on a hovering device must be written for the HOVERED
    # button. Without these the desktop press flashes the outline button
    # from near-white to the dark ground and back — measured.
    for sel in (".btn:not(.primary):hover:active", ".btn.primary:hover:active"):
        if sel not in css:
            bad.append(f"css: `{sel}` is gone. On a desktop the pointer is "
                       "always hovering when it presses, so without it the "
                       "press is written for a state that never happens there")

    after = re.search(r"\.btn\.bubble::after\s*\{([^}]*)\}", css)
    if after is None:
        bad.append("css: the ellipsis is gone")
    elif after.group(1).count("content") < 2:
        bad.append("css: the ellipsis has only one `content` declaration. "
                   "The alternative-text form is dropped whole by browsers "
                   "that do not know it, so the plain one must come first")

    return bad


GROUP = re.compile(r'<details[^>]*\bclass=["\']?group[\s"\'>]')


SHOTS = re.compile(r'\bclass=["\']?shots ')


SLOT = {k: re.compile(rf'\bslot-{k}[\s"\'>]') for k in range(1, 6)}


LAZY = re.compile(r'\bloading=["\']?lazy')


LOOK = re.compile(r'class=["\']?look[\s"\'>]')


IN_CHIP = re.compile(r'patch-count[^>]*>\s*<i')


def check_gallery(html: str) -> "list[str]":
    """The three levels are all there, and the right way round."""
    bad = []

    if len(GROUP.findall(html)) != 1:
        bad.append(f"gallery: one reference has projects, "
                   f"{len(GROUP.findall(html))} fridges rendered")

    # Five projects, so five prints on the fridge — and each appears
    # twice, once on the card and once at the front.
    for k in range(1, 6):
        many = len(SLOT[k].findall(html))
        if many != 2:
            bad.append(f"gallery: slot {k} appears {many} time(s); it belongs "
                       "on the card and again at the front")

    # The light that says there is more inside. One per fridge, and
    # OUT of the count chip: at 9px inside a label it read as
    # punctuation and had to be pointed out, which is the opposite of
    # what it is for.
    # ONE PER PRINT IN THE FOCUS, not one on the card. The card is one
    # photograph and obviously a thing to tap; the focus is five of
    # them and nothing there said that each one opens in turn.
    lights = len(LOOK.findall(html))
    if lights != 5:
        bad.append(f"gallery: 5 projects in the focus, {lights} light(s) "
                   "inviting a tap")
    patch_with_a_look = (r'<figure class=["\']?patch["\']?>'
                         r'(?:(?!</figure>).)*class=["\']?look')
    if re.search(patch_with_a_look, html, re.S):
        bad.append("gallery: the light is back on the card, where the next "
                   "move is already obvious — it belongs in the focus")
    if IN_CHIP.search(html):
        bad.append("gallery: the light is back inside the count chip, where "
                   "it reads as punctuation rather than as an invitation")

    shots = len(SHOTS.findall(html))
    if shots != 5:
        bad.append(f"gallery: 5 projects, {shots} of them open a carousel")

    # THE BIG ONE IS NOT LAZY, and the carousel is.
    #
    # Six photographs — one per reference, what the page carried before
    # the gallery — so the cover waits for them exactly as it used to.
    # Made lazy with the rest, four of six had not arrived by the time a
    # phone reached them: a dark panel with prints floating on nothing.
    ground = re.search(r'<li class=["\']?slot-1["\']?>\s*<img[^>]*>', html)
    if not ground:
        bad.append("gallery: the fridge has no photograph underneath it")
    elif LAZY.search(ground.group(0)):
        bad.append("gallery: a reference's photograph is lazy, so the card "
                   "can be reached before it arrives")

    for shot in ("Probe photograph one", "Probe photograph two",
                 "Probe photograph three"):
        # EVERY occurrence, not the first. A project's first photograph
        # is also its cover, and the cover is eager on purpose — so
        # searching for one tag found the cover and called the carousel
        # eager. The carousel copy is the one that must be lazy.
        tags = re.findall(r"<img[^>]*" + re.escape(shot) + r"[^>]*>", html)
        if not tags:
            bad.append(f"gallery: {shot!r} is on no page")
        elif not any(LAZY.search(t) for t in tags):
            bad.append(f"gallery: {shot!r} is eager everywhere it appears, "
                       "so the card waits for the whole carousel")

    return bad


def check_takes_turns(css: str) -> "list[str]":
    """One light at a time, which is what the fifth attempt is.

    Five lights pulsing in step read as five notifications on someone's
    photographs. They take turns now, by nothing more than a delay per
    slot — so the failure to guard against is not a broken animation
    but a copy-paste: five slots, five identical delays, and the page
    is quietly back to what the client did not like, with every check
    still green.
    """
    delays = re.findall(r"\.shots\.slot-(\d)\s*\{\s*--look-delay:\s*([0-9.]+)s", css)
    if len(delays) < 5:
        return [f"turns: {len(delays)} of the five print slots give their "
                f"light a delay; without one they light together"]
    spread = {d for _slot, d in delays}
    if len(spread) != len(delays):
        return [f"turns: the slots share a delay ({', '.join(sorted(spread))}) "
                f"— their lights come on together, which is the thing being "
                f"fixed"]
    if "infinite both" not in css or "animation: turn" not in css:
        return ["turns: the light no longer takes a turn at all — the "
                "animation that brings it in and out is gone"]
    return []


def check_live(html: str) -> "list[str]":
    """What must be true of the page the public would get."""
    bad = []

    if "noindex" in html:
        bad.append("live: still noindex — the page would never be found")
    # The palette toggle this used to look for no longer exists
    # anywhere, so that assertion could not fail — and a check that
    # cannot fail is worse than none, because it is still counted.
    # What matters now is that the published page ARRIVES IN CREAM:
    # no palette baked into the HTML, nothing read before first paint.
    if "data-palette=" in html:
        bad.append("live: a palette is baked into the published page. Every "
                   "visit begins in cream, and only a press on the page "
                   "changes that")
    # The BADGE, not the words. The demo's placeholder alt text reads
    # "Stand-in photograph…", so matching the phrase anywhere made a
    # check that could never pass — and a check that always fails is
    # read once and ignored afterwards.
    #
    # The badge is the thing that nearly shipped: it was tied to the
    # presence of an image rather than to whether the image was a
    # placeholder, so on launch day it would have been printed across
    # the client's own photographs.
    # The footer's "link to configure" label is the studio's own note to
    # itself. content-check.py already refuses to publish an unset social
    # link, so this is the second lock on the same door — the first one is
    # a rule in a script, and this one is what the browser actually got.
    if "link to configure" in html:
        bad.append(
            "live: a social link still shows the studio's placeholder label"
        )

    if 'class="stand-in"' in html or "class=stand-in" in html:
        bad.append(
            "live: the stand-in badge is on the published page — it would "
            "sit on the client's own photographs"
        )
    if "class=\"skip\"" not in html and "class=skip" not in html:
        bad.append("live: no skip link")
    if "<main" not in html:
        bad.append("live: no main landmark")

    return bad
