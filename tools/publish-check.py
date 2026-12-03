#!/usr/bin/env python3
"""What the build publishes, and what it must never publish.

    python3 tools/publish-check.py        # after a build

A static site has no routes, no login and nothing that executes, so the
only way to leak from one is to PUT A FILE IN IT. That makes the
published directory the whole attack surface, and worth a check of its
own.

WHAT WENT WRONG, AND WHY NOTHING CAUGHT IT.

`resize_image` reads the originals in content/ to make every crop the
page shows. Zola also copies content/ into the output as it stands, so
105 full-size originals were published at the site root — and no page
linked one of them. Unlinked read as unreachable, and it is not: the
page serves `work-r1-a-01.<hash>.webp`, and `/work-r1-a-01.jpg`
answered with the original. Not a guess, a derivation.

Harmless while those were stand-ins. After handover they are the
client's photographs at full resolution, carrying whatever the camera
wrote into them, on a page built to show chosen crops at chosen sizes.

So the rule is not "the file is not linked". It is that an original
never reaches the output at all, whatever the route — a glob that
stops matching, a copy in static/, a new content directory.

WHY `.jpg` AND NOT EVERY IMAGE. The published icons, the share image
and the brand marks are `.png` and `.svg`, they are meant to be
fetched, and they are small by nature. The photographs are the `.jpg`
in content/, and they are the only images in this project that a
reader is not supposed to be able to take away.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"

# Where the crops live. These ARE meant to be published — they are what
# every `<img>` on the page points at.
DERIVATIVES = "processed_images"


def originals_published() -> "list[Path]":
    """Every original photograph that reached the output."""
    found = []
    for photo in sorted(PUBLIC.rglob("*.jpg")) + sorted(PUBLIC.rglob("*.jpeg")):
        if DERIVATIVES in photo.parts:
            continue                      # a crop, not an original
        found.append(photo)
    return found


def main() -> int:
    if not PUBLIC.is_dir():
        print("\n  no public/ — run `zola build` first\n", file=sys.stderr)
        return 1

    leaked = originals_published()
    crops = len(list((PUBLIC / DERIVATIVES).glob("*"))) if (PUBLIC / DERIVATIVES).is_dir() else 0

    if leaked:
        shown = ", ".join(str(p.relative_to(PUBLIC)) for p in leaked[:4])
        more = f" and {len(leaked) - 4} more" if len(leaked) > 4 else ""
        print("\n  AN ORIGINAL PHOTOGRAPH IS BEING PUBLISHED\n")
        print(f"    {len(leaked)} of them: {shown}{more}")
        print()
        print("    The page links none of these, which is not the same as nobody")
        print("    being able to fetch them: the filename is derivable from the")
        print("    crop the page DOES serve. After handover these are the")
        print("    client's photographs at full resolution.")
        print()
        print("    `ignored_content` in config.toml is what keeps them out of the")
        print("    output while `resize_image` still reads them. If a glob there")
        print("    stopped matching, it will look exactly like one that works.\n")
        return 1

    if crops == 0:
        print("\n  NOTHING WAS PUBLISHED FOR THE PAGE TO SHOW\n")
        print(f"    No {DERIVATIVES}/ in the output, and no originals either, so")
        print("    this check passed by finding an empty build rather than a")
        print("    clean one. A glob in `ignored_content` that is too wide takes")
        print("    the crops with it.\n")
        return 1

    print(f"\n  publish: {crops} crop(s) served, no original photograph in the "
          f"output\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
