# LAUNCH — the checklist

Read under pressure. Steps, not prose. Each line says **who** it belongs to and
**what proves it done** — a command where a machine can answer, a person where
it cannot.

Nothing here is advice. If a line has a command, run the command; the build
refuses to go live while the gate is red, and that refusal is the point.

---

## A — how a client's site starts, and where it ends up

**Not** by marking this a GitHub template. That was the earlier plan and it
solved a problem nobody had: the template button creates a repo with no
history and no link back, so an engine fix can never be merged down — there
is no common ancestor, and git refuses the merge outright. Measured: the same
fix that merges cleanly with shared history conflicts on a file the client
never touched.

Two repositories, in two phases.

| | phase | repo | visible | served from |
|---|---|---|---|---|
| A1 | **prototype** | the client **forks** this one | public | GitHub Pages |
| A2 | **production** | a new repo, **mirrored from their fork** | private | their own host |

### A1 — the prototype, on a fork

A fork because the client clicks one button, and because the shared history
is what lets an engine fix arrive as an ordinary three-way merge.

Public because GitHub Pages from a private repo needs a paid plan, and the
client has to be able to see the page. What that costs is bounded: the
photographs go in at 1600–2000px — the band `MAX_EDGE` enforces — and the
site already serves a 2000px crop, so the repo publishes nothing the page
does not.

**Engine fixes flow down, never up.** Fix here, then merge into their fork —
`git fetch upstream && git merge upstream/main`, which needs `Write` on their
repo and nothing more. Do it for them rather than asking them to press "Sync
fork": that button refuses on a conflict, and `config.toml` is the one file
both sides edit.

Never fix something only in their repo. The moment that happens the engine
stops being the source of truth and the next merge fights you.

### A2 — production, mirrored into a private repo

When the site is right, their fork's `main` holds the engine **and** their
material. That — not this repo — is what the production repo is made from:

```sh
git clone <their fork>
cd <clone> && git remote set-url origin <their new empty private repo>
git push --all origin
```

The history travels, so the new repo still descends from this one and
`upstream` merges keep working. It carries no fork-network relationship, no
"forked from" banner, and can be private from its first commit.

**Why not simply make the fork private?** Because GitHub will not let you:
*"You cannot change the visibility of a fork by itself."* The alternative is
`Leave fork network`, which is self-service but **requires the fork to still
be public** and is irreversible. Mirroring avoids that ordering trap
entirely.

What changes on a private repo, and both are worth saying out loud before
somebody is surprised:

- **Branch protection becomes a paid feature.** GitHub lists "Protected
  branches" under Pro, Team and Enterprise only.
- **Actions stop being free.** Unlimited on public repositories; on Free with
  a private repository it is $12 of included compute per month. This build is
  about 90 seconds, so the ceiling is far away — but it is a ceiling now.

---

## B — each new site

Owner: whoever sets the site up. Roughly an hour, most of it waiting for
material.

| | step | command | if it goes wrong |
|---|---|---|---|
| B1 | The client forks this repo and enables Actions on it | — | a fork has its workflows disabled on creation; nothing builds until that banner is cleared |
| B2 | Point the copy at its own address | `python3 tools/newsite.py` then `--write` | refuses inside the engine itself — run it in the fork. `--domain exemple.fr` for a real address rather than a Pages one |
| B3 | Install and build once | `npm ci && npm test` | a red check here is a broken copy, not a content problem |
| B4 | Put the real material in | `python3 tools/dropin.py --init` then `python3 tools/dropin.py` | nothing from `_dropin/` is ever committed; that is deliberate |
| B5 | Their mark | `python3 tools/logo.py` | it refuses a file that is not what it claims to be — read the message |
| B6 | The French page | `python3 tools/fr-check.py --scaffold`, then translate | `tools/translate.py` drafts it; a draft is not a translation |
| B7 | The contact card | `python3 tools/vcard.py` | needs the address from C2 |
| B8 | **Arm the brand tripwire** | write their protected terms into `_ref/identifiers.txt`, one per line | `python3 tools/content-check.py` stops saying "not armed here" |

B8 is the step a copy cannot inherit, and the reason is the point: `_ref/` is
gitignored, because a file listing the names it guards would be the leak it
exists to prevent. So it does not travel, and the check stands down wherever
it is absent — correctly in CI, and silently on the one machine where a real
name is about to be pasted in.

Found by running section B on a throwaway copy rather than by reading it: a
fresh copy went through every step and the protected-terms check never ran
once.

---

## C — the gate

**`live = true` is refused while any of these is open.** Check them all with:

```sh
python3 tools/content-check.py
```

| | what | owner | done when |
|---|---|---|---|
| C1 | Six professional roles verified | client | each has `verified`, `verified_on` and `evidence`. These are **not** writable from the studio panel, on purpose: a claim about someone's role is not a thing to be able to type |
| C2 | A contact address | client | `[extra.contact]` filled |
| C3 | Web3Forms key | client | `[extra.contact_form.real] access_key` set |
| C4 | Legal notice — entity, status, registration, address, publisher | client | five fields in `config.toml` |
| C5 | Real photography, 1600px+ on the long edge | client | the gate stops naming files |
| C6 | Their logo, touch icon and share image | client/designer | `logo.svg`, `logo.png`, `share.png` dropped |
| C7 | Stand-in photographs removed | whoever drops the real ones | `python3 tools/placeholders.py --purge` |

C5 is not a preference. A photograph under 1600px cannot fill a phone screen
when it is opened, and it is the opening that the whole page is built around.

### C3 — the key, and whose inbox it points at

The key is public by design. Web3Forms: *"You do not need to hide the access
key. Access key is public."* It is an address, not a secret — it cannot read
past submissions and cannot reach the account. The exposure is unsolicited
mail to the address it is registered to, and that is the whole of it.

Which makes the decision a question of whose inbox, not of security: **the
only key that ever ships is the client's.**

| | step | who |
|---|---|---|
| 1 | Register a key at web3forms.com against **their** address | client |
| 2 | Put it in `[extra.contact_form.real]` | whoever sets the site up |
| 3 | `python3 tools/content-check.py` — C3 closes | — |
| 4 | Send a real message from the live page and watch it arrive | a person — this is D2 |

`[extra.contact_form.demo]` **stays empty.** An empty key shows the visitor
that the form is offline, which is the truth for a page built on stand-in
photographs. Filling it publishes a key pointing at the studio's own inbox to
carry test traffic for a page nobody is meant to write from yet.

To prove the plumbing without publishing anything: put a key in `demo`
locally, `zola serve`, submit from a phone on the same network, then
`git checkout config.toml`. Submit slower than 2500ms — under that the form
treats you as a bot and does nothing, silently and on purpose.

Domain restriction, the one mitigation that would make a published key dull to
abuse, is a Web3Forms Pro feature. What the free plan does refuse is a
server-side POST — `403`, measured — so abuse needs a real browser. The
honeypot and the timing trap stop bots driving the form; nothing stops a
request aimed straight at the endpoint. See D2 for the one test that reaches
them.

---

## D — what no machine here can answer

These do not appear in any check, and three of them have never been done. Say
so out loud rather than assuming.

| | what | why no machine | done when |
|---|---|---|---|
| D1 | The phone pass | the simulator has no toolbar that appears on a drag, and that strip is where a week went | land, scroll, open a reference, open a project, drag the bar in and out. Nothing shrinks, nothing shows behind |
| D2 | The contact form actually delivering | there has never been a key, so **submission is unverified** — not "probably fine". The page's own policy also blocked the request for three weeks and no check noticed; that one is fixed and now checked, this one still needs a person | a real message arrives, and the header-injection probe below comes back clean |
| D3 | A screen-reader pass | needs a person using one | a person has done it |
| D4 | The client's own eyes | it is their site | they say so |

### D2 — the header-injection probe, and why it is not a script

This used to say "port `tools/injection-probe.sh` from myBureau". **That
instruction was wrong, and it was quoted three times before anyone opened the
file.** The script exists there, and its own header says why it is useless
here:

> WEB3FORMS REFUSES THIS. Every request from curl comes back 403 … Tested
> with a browser User-Agent, with a matching Origin, with a Referer, and
> with all three. All 403. That is a real defence against the cheap attack —
> and it also means THIS SCRIPT CANNOT TEST THEM.

Which is the same `403` measured from this repository. The refusal is good
news — the cheap attack does not work — and it is exactly why a shell script
cannot perform this test. **Only the page's own origin can reach them.**

So: open the live site, open the contact window, open the browser console,
and run this. It bypasses every check this project makes, which is the point
— it tests *their* handling, not ours.

```js
fetch("https://api.web3forms.com/submit", {
  method: "POST",
  body: new URLSearchParams({
    access_key: document.querySelector('[name="access_key"]').value,
    email: "probe@example.com\nBcc: should-not-exist@example.net",
    subject: "PROBE header injection",
    message: "If the received headers carry a Bcc, this backend is unsafe.",
  }),
}).then((r) => r.json()).then(console.log);
```

Then read the raw source of what arrives — in Gmail, ⋯ → *Show original*. **A
`Bcc:` header nobody wrote means the backend does not escape newlines, and is
unsafe.** No such header means it does.

Every address above is under `example.com` / `example.net`, which RFC 2606
reserves for documentation: nothing can be delivered to them.

And the honest limit, worth keeping in view: all of our own validation runs in
the visitor's browser. An attacker never touches the form. That validation is
the sign on the door; the lock is whatever validates on the receiving side.

---

## E — after it is live

| | step | command |
|---|---|---|
| E1 | What is deployed is what was merged | `npm run deployed` |
| E2 | WebKit agrees about the covering surfaces | `npm run phone` |
| E3 | Look at it on a real phone, not a simulator | — |

Pages caches the page itself for ten minutes. Stylesheets and scripts carry a
hash, so they can never be stale — but the HTML can. To be certain you are
looking at the new deploy, add anything to the URL: `…/?fresh=1`.

---

## What is already machine-checked, and does not belong on this list

Do not re-verify these by hand. The ones that matter have been put through
mutation testing — the check is broken on purpose and must fail.

- Every covering surface owns the whole screen, point by point (`check_covers`)
- None of them is `position: fixed` — it cannot paint into the strip a phone
  browser keeps below the viewport it reports
- A failed photograph is asked for again, twice, then goes quiet instead of
  showing a torn page
- The warming queue fetches what is on the page, then what is one tap away:
  0.8MB on a cold landing rather than 7.4MB
- No protected term, and no licensed typeface, in any tracked file
- No original photograph reaches the published output — the page serves crops,
  and an original is derivable from a crop's filename (`publish-check.py`)
- The privacy notice does not contradict the site: a form exists or it does
  not, the policy permits a destination or it does not, and whoever receives
  what a visitor types is named (`legal-check.py`)
- The form can reach the address it posts to — the page's own policy used to
  forbid it (`csp-check.py`)
- No contact-form key is committed to the demo slot
- The studio panel refuses anything that would produce a page that cannot build
- The committed JavaScript matches `src/`
- The French page has the same shape as the English one
