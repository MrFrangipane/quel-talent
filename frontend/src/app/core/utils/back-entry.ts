/** History state key: how many views that « back » closes are open at that history entry. */
const DEPTH_KEY = 'backClosesDepth';

function currentDepth(): number {
  return (history.state?.[DEPTH_KEY] as number | undefined) ?? 0;
}

/**
 * For what fills the screen of a phone, and so looks like a page: a history entry of its own (same URL, the router
 * ignores it), so that the back gesture closes it instead of leaving the page behind it. Nested ones close one per
 * back.
 */
export class BackEntry {
  /** Depth of the entry added; 0 when there is none. */
  private depth = 0;
  private readonly onPopState = () => {
    if (this.depth && currentDepth() < this.depth) this.onBack();
  };

  /** `onBack`: the entry was left. It has to `forget()` it, or to `restore()` it to stay open. */
  constructor(private readonly onBack: () => void) {}

  add(): void {
    if (this.depth) return;
    this.depth = currentDepth() + 1;
    this.restore();
    window.addEventListener('popstate', this.onPopState);
  }

  restore(): void {
    // Keeps the router's own state (navigationId…), so it treats the entry as the same page.
    history.pushState({ ...history.state, [DEPTH_KEY]: this.depth }, '');
  }

  /** Closed otherwise than by going back: removes the entry, if still the current one. */
  remove(): void {
    const ownsCurrentEntry = this.depth && currentDepth() === this.depth;
    this.forget();
    if (ownsCurrentEntry) history.back();
  }

  /** Leaves the history as it is. When the page is left, removing the entry would race the router, which is adding
   * the new page's one; going back to it shows the page, closed. */
  forget(): void {
    this.depth = 0;
    window.removeEventListener('popstate', this.onPopState);
  }
}
