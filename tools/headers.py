#!/usr/bin/env python3
"""The security headers a real web server can send, and a meta tag cannot.

    python3 tools/headers.py           # write static/.htaccess
    python3 tools/headers.py --check   # fail if it has drifted

WHY THIS EXISTS. Measured on the live site: **zero** security headers.

    curl -sI <site> | grep -ci 'content-security-policy|x-content-type-
      options|referrer-policy|permissions-policy'   ->  0

Not a defect — GitHub Pages serves static files and will not send headers
you ask for. The page carries its policy as a `<meta http-equiv>` instead,
which the browser honours for the document. But a meta tag can only express
a Content-Security-Policy. `X-Content-Type-Options`, `Referrer-Policy` and
`Permissions-Policy` have no meta form at all: they are headers or they are
nothing.

So this writes an `.htaccess`, which does nothing where it is today and
works the moment the files sit on an Apache host — which is what OVH shared
hosting is. Nothing to remember on the day of the move.

THE TRAP, and the reason the CSP is duplicated rather than improved here.

If a page arrives with BOTH a CSP header and a CSP meta tag, the browser
enforces **both**, and the effective policy is their INTERSECTION. A header
that is merely different from the meta tag is therefore not an upgrade: it
is a page where only the rules present in both apply, and anything the two
disagree about is forbidden. A stylesheet can vanish that way.

Which is why the CSP written below is copied from `templates/_head.html`
byte for byte, and why `--check` fails the build when the two stop
matching. The three headers that are NOT a CSP are the actual gain here;
the CSP line is there so that moving to a host which sends it does not
change the policy by accident.

IF THE HOST IS nginx instead of Apache, this file is inert and the same
directives go in a `server` block. The content is the part that was thought
about; the syntax is ten minutes.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import toml_read                                            # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HEAD = ROOT / "templates" / "_head.html"
CONFIG = ROOT / "config.toml"
OUT = ROOT / "static" / ".htaccess"

META = re.compile(
    r'<meta http-equiv="Content-Security-Policy" content="(.*?)">', re.S)
# `{{ config.extra.contact_form.endpoint }}` and anything shaped like it.
VARIABLE = re.compile(r"\{\{\s*config\.((?:[a-z_]+\.)*[a-z_]+)\s*\}\}")


def resolved(text: str) -> str:
    """The template's value with its `config.*` lookups filled in.

    The first version of this wrote the policy straight out of the
    template and shipped `connect-src {{ config.extra.contact_form.
    endpoint }}` to the server — a policy naming a host called `{{`.
    `tools/csp-check.py` carries the same lesson in its own docstring,
    about hashing the built page rather than the source, and this is
    the same mistake in a different file: the template is not what is
    served.

    Resolving from config.toml rather than from the built page because
    this file is an INPUT to the build — it has to exist before `zola
    build` runs, or it never reaches the output at all.
    """
    config = CONFIG.read_text(encoding="utf-8")

    def fill(found: "re.Match[str]") -> str:
        path = found.group(1).split(".")
        key = path[-1]
        where = ".".join(path[:-1])
        value = toml_read.value(toml_read.section(config, where), key)
        if not value:
            raise SystemExit(
                f"\n  templates/_head.html uses config.{found.group(1)}, and "
                f"config.toml has no value for it.\n  A policy with a hole in "
                f"it is worse than no header at all.\n")
        return value

    return VARIABLE.sub(fill, text)


def policy() -> str:
    """The CSP the page actually carries, on one line, as a header sends it.

    Read from the template rather than written here twice: the point is
    that there is one policy, not two that agree today.
    """
    found = META.search(HEAD.read_text(encoding="utf-8"))
    if not found:
        raise SystemExit("\n  no Content-Security-Policy meta tag in "
                         "templates/_head.html — if it moved, this has to "
                         "move with it\n")
    one_line = re.sub(r"\s+", " ", found.group(1)).strip()
    return resolved(one_line)


def htaccess(csp: str) -> str:
    return f"""# Written by tools/headers.py. Do not edit by hand —
# `python3 tools/headers.py --check` fails the build when this file and
# templates/_head.html disagree about the policy.
#
# Inert on GitHub Pages, which sends no headers you ask for. Live the
# moment these files sit on an Apache host.

<IfModule mod_headers.c>

  # The same policy the page carries as a meta tag, byte for byte. A
  # browser given both enforces the INTERSECTION of the two, so a header
  # that merely differs would silently forbid whatever they disagree
  # about.
  Header always set Content-Security-Policy "{csp}"

  # No meta-tag equivalent exists for the three below. They are headers
  # or they are nothing, which is why this file is the only way to have
  # them at all.

  # A .css served as text/plain is not re-read as a stylesheet, and a
  # file whose declared type is ignored is how a harmless upload becomes
  # a script.
  Header always set X-Content-Type-Options "nosniff"

  # A visitor arriving from elsewhere does not hand this site the page
  # they came from. Origin only, and only over HTTPS.
  Header always set Referrer-Policy "strict-origin-when-cross-origin"

  # Nothing here uses a camera, a microphone, a location or a payment
  # handler, so nothing here should be able to ask for one.
  Header always set Permissions-Policy "camera=(), microphone=(), \\
geolocation=(), payment=(), usb=(), magnetometer=(), gyroscope=()"

</IfModule>

# Do not list the contents of a directory that has no index. The site
# names every file it serves; anything else is nobody's business.
Options -Indexes

# NO `.git`, AND THIS IS NOT HYPOTHETICAL. OVH's Git integration deploys
# by CLONING a branch into the site's root folder, which leaves `.git`
# sitting there beside `index.html`. An exposed `.git` is not a curiosity:
# the objects under it are enough to reconstruct the repository, and there
# are off-the-shelf tools that do exactly that from a URL.
#
# `FilesMatch` is not enough on its own — it matches a file's own name, and
# the interesting paths are `.git/objects/ab/cdef…`, whose last segment has
# no dot in it at all. So the directory is refused by path as well.
RedirectMatch 404 "/\\.git(/|$)"

# And every other dotfile, at any depth. Measured against the build: the
# only one it produces is this file, which Apache reads and never serves.
<FilesMatch "^\\.">
  Require all denied
</FilesMatch>

# Formats this site never serves, refused at the server for the case
# where one reaches the host by a route the build never saw. A dossier
# is published as page images and never as the PDF, by design.
#
# `.jpg` IS NOT ON THIS LIST, and that is deliberate. The originals are
# kept out of the output by `ignored_content` in config.toml and checked
# by tools/publish-check.py — the real guarantee lives there. Denying
# `.jpg` here looked like a free second layer and would have broken the
# showreel: its poster is `video/poster.jpg`, it is referenced by the
# page, and the film would have shown a black rectangle until somebody
# pressed play. A belt-and-braces rule that breaks a legitimate file is
# not caution, it is a bug with a good excuse.
<FilesMatch "\\.(psd|ai|pdf|zip|tiff?|raw|cr2|nef|arw)$">
  Require all denied
</FilesMatch>
"""


def main() -> int:
    csp = policy()
    want = htaccess(csp)
    check = "--check" in sys.argv

    if check:
        if not OUT.exists():
            print(f"\n  {OUT.relative_to(ROOT)} is missing. Write it with:")
            print("      python3 tools/headers.py\n")
            return 1
        if OUT.read_text(encoding="utf-8") != want:
            print("\n  THE HEADERS AND THE PAGE DISAGREE\n")
            print("    static/.htaccess is not what templates/_head.html now")
            print("    says. A browser given two different policies enforces")
            print("    the intersection, so this is not a cosmetic drift — it")
            print("    is a page where rules missing from either one stop")
            print("    applying.\n")
            print("    Fix it with:  python3 tools/headers.py\n")
            return 1
        print(f"\n  headers: static/.htaccess matches the page's own policy "
              f"({len(csp)} chars), and carries 3 headers a meta tag cannot\n")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(want, encoding="utf-8")
    print(f"\n  wrote {OUT.relative_to(ROOT)} — the page's own policy plus "
          f"nosniff, Referrer-Policy and Permissions-Policy.")
    print("  Inert on GitHub Pages; live on an Apache host.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
