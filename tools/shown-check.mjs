/* Which photographs are on the page, and which are waiting inside
 * something shut.
 *
 *     node tools/shown-check.mjs
 *
 * `src/shown.ts` decides what the warming queue is allowed to ask for
 * before anyone has opened anything. Getting it wrong is expensive in
 * both directions: too generous and a cold landing pulls 7.9MB when the
 * page shows 1.1MB, with the photographs a reader is looking at queued
 * behind a hundred they cannot see; too strict and a photograph that IS
 * on the page never gets warmed at all.
 *
 * The subtlety is the `<summary>`. A reference card is a closed
 * `<details>` and its photograph lives in the summary, which is on the
 * page the whole time. "Inside a closed details" is the wrong test and
 * would have skipped every card on the page.
 */
import assert from "node:assert/strict";
import { shownNow, shutAbove } from "../static/js/shown.js";

let checks = 0;
const is = (got, want, what) => { assert.equal(got, want, what); checks++; };

const shut = { kind: "details", open: false };
const open = { kind: "details", open: true };
const summary = { kind: "summary" };
const other = { kind: "other" };

/* ---- the plain cases -------------------------------------------------- */
is(shownNow([]), true, "a photograph with no ancestors at all is on the page");
is(shownNow([other, other]), true, "ordinary boxes hide nothing");
is(shownNow([shut]), false, "inside a closed details, it is waiting");
is(shownNow([open]), true, "inside an open one, it is on the page");

/* ---- THE SUMMARY, which is the whole subtlety ------------------------- */
is(shownNow([summary, shut]), true,
   "a photograph in the SUMMARY of a closed details is on the page — this is "
   + "every reference card, and the wrong answer here skips all of them");
is(shownNow([other, summary, shut]), true,
   "and it is still in the summary with a box or two in between");
is(shownNow([shut, summary, shut]), false,
   "but something shut INSIDE that summary is still shut");

/* ---- nesting, which is how the real page is built --------------------- */
is(shownNow([shut, open]), false,
   "a carousel shut inside an open reference is still waiting");
is(shownNow([open, open]), true, "both open: on the page");
is(shownNow([summary, shut, shut]), false,
   "in the summary of a shut carousel, inside a shut reference: the outer one "
   + "still hides it — which is the real page before anything is touched");
is(shownNow([summary, shut, open]), true,
   "the same summary once the reference is open: now it is on the page, and "
   + "this is the moment its strip becomes worth fetching");
is(shownNow([summary, shut, summary, shut]), true,
   "a summary inside a summary: every details on the way out is accounted "
   + "for by the summary below it");

/* ---- the one that would have been easy to get wrong ------------------- */
is(shownNow([summary, other, shut, shut]), false,
   "a summary accounts for ONE details, not every details above it — the "
   + "outer one is still shut and still hiding this");

/* ---- HOW FAR AWAY, which is what picks the warming tier ------------- */
is(shutAbove([]), 0, "on the page");
is(shutAbove([open, open]), 0, "everything on the way out is open: on the page");
is(shutAbove([summary, shut]), 0,
   "a card's own photograph is on the page, however shut the card is");
is(shutAbove([shut]), 1,
   "one tap away — inside something the reader can open from here, which is "
   + "worth fetching quietly so the tap finds it already there");
is(shutAbove([shut, open]), 1,
   "a carousel inside an OPEN reference is one tap away");
is(shutAbove([shut, shut]), 2,
   "a carousel inside a shut reference is two, and not worth the bytes yet — "
   + "this is 108 of the page's photographs and 6.8MB of them");
is(shutAbove([summary, shut, shut]), 1,
   "but a print's own thumbnail inside that carousel is only one away: the "
   + "summary accounts for the carousel, the reference is still shut");

console.log(`\n  shown: what is on the page, what is one tap away, and what can `
  + `wait — at ${checks} points\n`);
