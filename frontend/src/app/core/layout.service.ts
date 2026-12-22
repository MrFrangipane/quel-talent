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
   * Too narrow for the top-bar links: the shell switches to the hamburger drawer.
   * An admin's six links plus the user name need about 1600px (cut off at 1440px).
   */
  readonly isCompact = toSignal(
    this.breakpointObserver.observe('(max-width: 1599px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  readonly isTablet = toSignal(
    this.breakpointObserver.observe('(max-width: 1023px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Room for a form and a document side by side (keep in sync with `phone-fullscreen--proof`). */
  readonly isWide = toSignal(
    this.breakpointObserver.observe('(min-width: 1200px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Room for a list beside a review panel (the list, the document and a form, side by side). */
  readonly isSplit = toSignal(
    this.breakpointObserver.observe('(min-width: 1400px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  /** Too narrow for the top-bar links plus the current-event chip (pages with an event context). */
  readonly isBelowFullHd = toSignal(
    this.breakpointObserver.observe('(max-width: 1919px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
}
