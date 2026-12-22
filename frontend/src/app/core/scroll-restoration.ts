import { ViewportScroller } from '@angular/common';
import {
  afterNextRender,
  DestroyRef,
  effect,
  EnvironmentProviders,
  inject,
  Injector,
  provideAppInitializer,
  Signal,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, Scroll } from '@angular/router';
import { filter, take } from 'rxjs';

/** "/statistics?season=2026" → "/statistics". */
function pathOf(url: string): string {
  return url.split(/[?#]/)[0];
}

/**
 * Browser-like scrolling across navigations (needs `withInMemoryScrolling` with
 * `scrollPositionRestoration: 'disabled'`, which records the positions and emits `Scroll`):
 * - back / forward: back to where the page was scrolled;
 * - a link to another page: its top;
 * - a change of the query string only (filters, tabs, the selected item): stays put. The
 *   router's own 'enabled' mode would jump to the top on every filter change.
 */
export function provideScrollRestoration(): EnvironmentProviders {
  return provideAppInitializer(() => {
    const router = inject(Router);
    const scroller = inject(ViewportScroller);
    scroller.setHistoryScrollRestoration('manual');
    let previousPath = '';
    router.events
      .pipe(filter((event): event is Scroll => event instanceof Scroll))
      .subscribe((event) => {
        // A skipped navigation (same URL) changed nothing: nothing to scroll.
        if (!(event.routerEvent instanceof NavigationEnd)) return;
        const path = pathOf(event.routerEvent.urlAfterRedirects);
        const samePage = path === previousPath;
        previousPath = path;
        if (event.position) scroller.scrollToPosition(event.position);
        else if (!samePage) scroller.scrollToPosition([0, 0]);
      });
  });
}

/**
 * For a page that loads its content after it opens: on back / forward the position is restored
 * while the page is still short, so the browser clamps it. This applies it again once `ready`
 * turns true. Call it from the page's injection context (constructor or field initialiser).
 */
export function restoreScrollWhenReady(ready: Signal<boolean>): void {
  const scroller = inject(ViewportScroller);
  const injector = inject(Injector);
  const position = signal<[number, number] | null>(null);
  // The first Scroll event after the page is created is the one of the navigation that opened it.
  inject(Router)
    .events.pipe(
      filter((event): event is Scroll => event instanceof Scroll),
      take(1),
      takeUntilDestroyed(inject(DestroyRef)),
    )
    .subscribe((event) => position.set(event.position));
  effect(() => {
    const target = position();
    if (!target || !ready()) return;
    position.set(null);
    afterNextRender(() => scroller.scrollToPosition(target), { injector });
  });
}
