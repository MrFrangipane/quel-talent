import { BreakpointObserver } from '@angular/cdk/layout';
import { inject, Injectable } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class LayoutService {
  private readonly breakpointObserver = inject(BreakpointObserver);

  readonly isMobile = toSignal(
    this.breakpointObserver.observe('(max-width: 767px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /**
   * Too narrow for the top bar's links: the shell switches to the hamburger drawer, on every page
   * alike. An admin's seven links and the event chip fit from there on (`shortLabel` in nav-items.ts).
   */
  readonly isCompact = toSignal(
    this.breakpointObserver.observe('(max-width: 1279px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Below PrimeFlex's `lg:` classes (992px): the styles that go with it use the same width. */
  readonly isTablet = toSignal(
    this.breakpointObserver.observe('(max-width: 991px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Room for a form and a document side by side (keep in sync with `app-dialog--proof`). */
  readonly isWide = toSignal(
    this.breakpointObserver.observe('(min-width: 1200px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Room for a list beside a review panel (the list, the document and a form, side by side). */
  readonly isSplit = toSignal(
    this.breakpointObserver.observe('(min-width: 1400px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
}
