import { Directive, inject } from '@angular/core';
import { Select } from 'primeng/select';

/** True on touch-first devices, where focusing a field pops the on-screen keyboard. */
export const IS_TOUCH_DEVICE =
  typeof window !== 'undefined' && window.matchMedia('(hover: none) and (pointer: coarse)').matches;

/**
 * On touch devices, stops PrimeNG from focusing the filter box of a select when it opens: the
 * keyboard would pop up and shrink the view. Desktop keeps the default behaviour. Dialogs do the
 * same through `appDialog`.
 */
// eslint-disable-next-line @angular-eslint/directive-selector -- applies to every PrimeNG select
@Directive({ selector: 'p-select' })
export class NoTouchAutofocusDirective {
  constructor() {
    if (IS_TOUCH_DEVICE) inject(Select, { self: true }).autofocusFilter = false;
  }
}
