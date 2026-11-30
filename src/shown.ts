/* Is this photograph on the page, or waiting inside something shut?
 *
 * MEASURED, BEFORE ANY OF THIS WAS WRITTEN. Of the page's 167
 * photographs, 59 are on it from the start — 1.1MB — and 108 are inside
 * a `<details>` that is closed: the carousels, 6.8MB, which nobody sees
 * until they open a reference AND then a project inside it.
 *
 * The warming queue did not know the difference. It asked for all 150
 * lazy photographs on every landing, so a cold cache pulled 7.9MB —
 * seven times what the page shows — and the handful a reader was
 * actually looking at queued behind a hundred they could not see. That
 * is the "waiting, and not fluid" this is for.
 *
 * WHY IT IS NOT JUST `getBoundingClientRect().width === 0`. A box of
 * zero width means two different things: inside something shut, or not
 * laid out yet. `nearby.ts` deliberately keeps the second kind, because
 * an image that has not been measured is usually the one about to
 * matter. Confusing them would either fetch everything again or skip
 * the next thing on screen.
 *
 * So the question is asked structurally, and the walk is the whole
 * subtlety: a `<summary>` is visible even when its `<details>` is shut,
 * and the reference cards put their photograph there. "Inside a closed
 * details" is not the test. "Inside the closed part of one" is.
 */

export type Step =
  | { readonly kind: "details"; readonly open: boolean }
  | { readonly kind: "summary" }
  | { readonly kind: "other" };

/** How many shut `<details>` stand between this and the page.
 *
 *  0  on the page now — worth fetching before anyone asks.
 *  1  one tap away: inside something the reader can open from where
 *     they are. Worth fetching quietly, so the tap finds it there.
 *  2+ further in. Not worth the bytes until they come closer.
 *
 *  That ladder is the warming tiers, and it is why this counts rather
 *  than answering yes or no: a cold landing that fetches everything is
 *  7.9MB to show 1.1MB, and one that fetches only what is visible
 *  makes the reader wait at every tap.
 */
export function shutAbove(ancestors: readonly Step[]): number {
  let shut = 0;
  let inSummaryOf = false;

  for (const step of ancestors) {
    if (step.kind === "summary") {
      inSummaryOf = true;
      continue;
    }
    if (step.kind !== "details") continue;

    if (inSummaryOf) {
      inSummaryOf = false;
      continue;
    }
    if (!step.open) shut += 1;
  }
  return shut;
}

/** `ancestors` runs outward from the image: parent first, root last. */
export function shownNow(ancestors: readonly Step[]): boolean {
  return shutAbove(ancestors) === 0;
}

/** The ancestor chain of a real element, in the shape above. */
export function chainOf(el: Element): Step[] {
  const steps: Step[] = [];
  let node: Element | null = el.parentElement;
  while (node) {
    const tag = node.tagName.toLowerCase();
    if (tag === "details") {
      steps.push({ kind: "details", open: (node as HTMLDetailsElement).open });
    } else if (tag === "summary") {
      steps.push({ kind: "summary" });
    }
    node = node.parentElement;
  }
  return steps;
}
