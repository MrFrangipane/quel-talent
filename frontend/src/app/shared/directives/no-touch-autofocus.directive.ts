import { Directive, inject } from '@angular/core';
import { Dialog } from 'primeng/dialog';
import { Select } from 'primeng/select';

/** True on touch-first devices, where focusing a field pops the on-screen keyboard. */
export const IS_TOUCH_DEVICE =
  typeof window !== 'undefined' && window.matchMedia('(hover: none) and (pointer: coarse)').matches;

/**
 * On touch devices, stops PrimeNG from focusing a field when an overlay opens: the select's
 * filter box and the dialog's first field. The keyboard would otherwise pop up and shrink the
 * view. Desktop keeps the default behaviour.
 */
@Directive({ selector: 'p-select, p-dialog' })
export class NoTouchAutofocusDirective {
  constructor() {
    if (!IS_TOUCH_DEVICE) return;
    const select = inject(Select, { self: true, optional: true });
    if (select) select.autofocusFilter = false;
    const dialog = inject(Dialog, { self: true, optional: true });
    if (dialog) dialog.focusOnShow = false;
  }
}
