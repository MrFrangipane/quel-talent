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
  /** Too narrow for the top-bar links: the shell switches to the hamburger drawer. */
  readonly isCompact = toSignal(
    this.breakpointObserver.observe('(max-width: 1439px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
  readonly isTablet = toSignal(
    this.breakpointObserver.observe('(max-width: 1023px)').pipe(map((state) => state.matches)),
    { initialValue: false },
  );
}
