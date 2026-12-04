#!/usr/bin/env python3
"""The same probes, asked of WebKit instead of Chrome.

    python3 tools/phone.py            # the covering surfaces
    python3 tools/phone.py edges      # any other probe, by name
    python3 tools/phone.py --list

WHY THIS EXISTS. Every browser check in this repository drives headless
Chrome. A week was spent on a fault that only appeared in Mobile Safari
— the patchwork's photograph being cut short by the browser's own
toolbar — and six fixes were "verified" by a browser that could not
reproduce it. The checks were not wrong; they were asked of the one
engine that had nothing to say.

So this runs the probes already in `tools/probes/` against the iOS
Simulator. Same probe, same verdict format, different engine. It is NOT
part of `npm test`: CI has no simulator, and a check that cannot run in
CI pretending to be one is how a suite starts lying. It is a tool a
person runs before trusting a change that touches layout.

WHAT IT STILL CANNOT SEE. The simulator has no floating toolbar that
appears on a drag, so the strip a real phone paints below the viewport
it reports is absent here too. What the simulator does give is WebKit's
answers — `lvh` against `svh`, how a fixed element resolves, whether a
transform captures a descendant — and those differed from Chrome's at
every point that mattered.

HOW IT TALKS BACK. A probe writes its verdict into `<p id=o>`. Nothing
can read that from outside the simulator, so a few lines are appended
to the probe page which watch that element and send its text home as an
image request. The local server records it. That is the whole channel.
"""
from __future__ import annotations

import http.server
import json
import re
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "tools" / "probes"
PORT = 8791
WAIT = 45          # seconds to wait for a verdict before giving up


# The shim that gets the verdict out of the simulator. `img-src` is not
# a concern here: a probe page is ours, with no policy of its own.
BEACON = """
<script>
(function () {
  var last = "", tries = 0;
  setInterval(function () {
    var o = document.getElementById("o");
    var said = o ? o.textContent.trim() : "";
    if (said && said !== "no verdict" && said !== "?" && said !== last) {
      last = said;
      new Image().src = "/verdict?s=" + encodeURIComponent(said);
    }
    if (++tries > 400) return;
  }, 300);
})();
</script>
"""


def a_phone() -> "tuple[str, str] | None":
    """An available iPhone, preferring one already booted."""
    out = subprocess.run(["xcrun", "simctl", "list", "devices", "available", "--json"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        return None
    devices = json.loads(out.stdout).get("devices", {})
    found = []
    for runtime, kit in devices.items():
        if "iOS" not in runtime:
            continue
        for d in kit:
            if "iPhone" in d.get("name", ""):
                found.append((d["udid"], d["name"], d.get("state") == "Booted"))
    if not found:
        return None
    found.sort(key=lambda d: (not d[2], d[1]))     # booted first
    return found[0][0], found[0][1]


def serve(folder: Path, said: "list[str]") -> socketserver.TCPServer:
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a: Any, **k: Any) -> None:
            super().__init__(*a, directory=str(folder), **k)

        def log_message(self, *a: Any) -> None:   # noqa: A003 - quiet
            pass

        def do_GET(self) -> None:           # noqa: N802 - the stdlib name
            if self.path.startswith("/verdict?"):
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                said.append(q.get("s", [""])[0])
                self.send_response(204)
                self.end_headers()
                return
            super().do_GET()

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    server = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def covers_is_sound(verdict: str) -> "list[str]":
    """The one probe whose verdict this tool reads rather than prints.

    `covers` has a shape simple enough to judge here — every state
    either owns the screen or does not — and it is the probe this tool
    exists for. Everything else is printed for a person to read, which
    is honest about what a tool can and cannot conclude.
    """
    bad = []
    seen = []
    for word in verdict.replace("COVERS ", "").split():
        label, _, rest = word.partition(":")
        seen.append(label)
        if ":whole" in rest or rest.endswith("whole"):
            continue
        bad.append(f"{label}: {rest}")
    for wanted in ("patchwork", "carousel", "document", "menu"):
        if wanted not in seen:
            bad.append(f"{wanted}: never reached, so nothing was measured for it")
    return bad


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if "--list" in sys.argv:
        for p in sorted(PROBES.glob("*.html")):
            print(f"  {p.stem}")
        return 0

    name = args[0] if args else "covers"
    probe = PROBES / f"{name}.html"
    if not probe.exists():
        print(f"\n  no probe called {name!r}. --list shows them.\n", file=sys.stderr)
        return 1

    phone = a_phone()
    if not phone:
        print("\n  no iPhone simulator on this machine — skipped.")
        print("  (This is a tool, not a check: CI has no simulator and is not")
        print("   expected to run it.)\n")
        return 0
    udid, model = phone

    out = Path(tempfile.mkdtemp(prefix="phone-"))
    url = f"http://localhost:{PORT}"
    built = subprocess.run(
        ["zola", "build", "--base-url", url, "-o", str(out), "-f"],
        cwd=ROOT, capture_output=True, text=True)
    if built.returncode != 0:
        print("\n  the site did not build\n")
        print(built.stderr[-600:])
        return 1

    (out / f"_{name}.html").write_text(probe.read_text(encoding="utf-8") + BEACON,
                                       encoding="utf-8")

    said: "list[str]" = []
    server = serve(out, said)
    try:
        was_booted = subprocess.run(
            ["xcrun", "simctl", "list", "devices"], capture_output=True, text=True
        ).stdout
        already = f"{udid}) (Booted" in was_booted.replace("(", "(")
        subprocess.run(["xcrun", "simctl", "boot", udid], capture_output=True)
        subprocess.run(["open", "-a", "Simulator"], capture_output=True)
        for _ in range(40):
            state = subprocess.run(["xcrun", "simctl", "list", "devices"],
                                   capture_output=True, text=True).stdout
            if re.search(rf"{udid}\)\s*\(Booted\)", state):
                break
            time.sleep(2)

        print(f"\n  {model} — running the {name} probe in Mobile Safari")
        subprocess.run(["xcrun", "simctl", "openurl", udid, f"{url}/_{name}.html"],
                       capture_output=True)

        for _ in range(WAIT):
            if said:
                break
            time.sleep(1)
    finally:
        server.shutdown()
        if not already:
            subprocess.run(["xcrun", "simctl", "shutdown", udid], capture_output=True)

    if not said:
        print(f"\n  the {name} probe returned no verdict in {WAIT}s. That is not a")
        print("  pass: the page may not have loaded, or the probe may have thrown")
        print("  before it could say anything.\n")
        return 1

    verdict = said[-1]
    print(f"\n  {verdict}\n")

    if name != "covers":
        print("  (Printed, not judged. Only `covers` is read by this tool —")
        print("   the rest are for a person to look at.)\n")
        return 0

    wrong = covers_is_sound(verdict)
    if wrong:
        print("  WEBKIT DISAGREES\n")
        for w in wrong:
            print(f"    - {w}")
        print()
        return 1
    print("  every covering surface owns the screen in WebKit too.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
