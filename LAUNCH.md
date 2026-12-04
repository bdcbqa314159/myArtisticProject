# LAUNCH — the checklist

Read under pressure. Steps, not prose. Each line says **who** it belongs to and
**what proves it done** — a command where a machine can answer, a person where
it cannot.

Nothing here is advice. If a line has a command, run the command; the build
refuses to go live while the gate is red, and that refusal is the point.

---

## A — once, to make this engine a template

Owner: the author. Done once, not per site.

| | step | proves it |
|---|---|---|
| A1 | Mark the repository as a template on GitHub | `gh api repos/OWNER/REPO --jq .is_template` → `true` |
| A2 | Create a throwaway repo from it and take it through section B | the throwaway builds and its gate lists only client items |
| A3 | Delete the throwaway | — |

A2 is the only honest proof that the template works. A template nobody has
started a site from is a template that does not work yet.

---

## B — each new site

Owner: whoever sets the site up. Roughly an hour, most of it waiting for
material.

| | step | command | if it goes wrong |
|---|---|---|---|
| B1 | Create the repo from the template | — | — |
| B2 | Point the copy at its own address | `python3 tools/newsite.py` then `--write` | refuses inside the template itself — run it in the copy |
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

Found by doing A2 rather than by reading: a fresh copy went through all of
section B and the protected-terms check never ran once.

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
request aimed straight at the endpoint, which is why D2 ends by porting
`injection-probe.sh`.

---

## D — what no machine here can answer

These do not appear in any check, and three of them have never been done. Say
so out loud rather than assuming.

| | what | why no machine | done when |
|---|---|---|---|
| D1 | The phone pass | the simulator has no toolbar that appears on a drag, and that strip is where a week went | land, scroll, open a reference, open a project, drag the bar in and out. Nothing shrinks, nothing shows behind |
| D2 | The contact form actually delivering | there has never been a key, so **submission is unverified** — not "probably fine". The page's own policy also blocked the request for three weeks and no check noticed; that one is fixed and now checked, this one still needs a person | a real message arrives. Then port `tools/injection-probe.sh` from myBureau, which tests the backend rather than the form |
| D3 | A screen-reader pass | needs a person using one | a person has done it |
| D4 | The client's own eyes | it is their site | they say so |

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
