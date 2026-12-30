import { Directive, inject, input, OnDestroy, OnInit } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';

import { LayoutService } from '../../core/layout.service';
import { BackEntry } from '../../core/utils/back-entry';
import { confirmDiscard } from '../../core/utils/confirm';
import { IS_TOUCH_DEVICE } from './no-touch-autofocus.directive';

/**
 * `window`: a short form, a window on phones too. The others fill the screen there; from tablet
 * up, `sm` is 26rem wide, `md` 40, `lg` 60 and `xl` 80. `proof`: a form, with its document beside
 * it when there is room.
 */
export type DialogSize = 'window' | 'sm' | 'md' | 'lg' | 'xl' | 'proof';

/**
 * What every dialog shares: its size, and how it closes. On phones most fill the screen and look
 * like a page, so the back gesture must close them, not leave the page behind them (and lose what
 * was typed).
 *
 * - Phones: opening the dialog adds a history entry (same URL, the router ignores it); back
 *   removes it and closes the dialog; closing it otherwise (X, Escape, save) removes the entry.
 *   Nested dialogs (a viewer over an editor) close one per back.
 * - Every screen: with `[unsavedChanges]="true"`, closing (back, X, Escape, « Annuler ») asks first.
 */
@Directive({ selector: 'p-dialog[appDialog]' })
export class DialogDirective implements OnInit, OnDestroy {
  private readonly dialog = inject(Dialog);
  private readonly layout = inject(LayoutService);
  private readonly confirmation = inject(ConfirmationService);

  readonly size = input.required<DialogSize>({ alias: 'appDialog' });
  /** The dialog holds edits that closing would drop. */
  readonly unsavedChanges = input(false);

  private readonly closeDialog: (event: Event) => void;
  private readonly backEntry = new BackEntry(() => this.popped());

  constructor() {
    this.dialog.modal = true;
    this.dialog.draggable = false;
    this.dialog.resizable = false;
    if (IS_TOUCH_DEVICE) this.dialog.focusOnShow = false;
    // The X button, Escape and a click on the mask all go through close(): asking there covers
    // them all. The host's (visibleChange) still closes it, so a save closes it without asking.
    this.closeDialog = this.dialog.close.bind(this.dialog);
    this.dialog.close = (event: Event) => {
      event.preventDefault();
      this.discard(() => this.closeDialog(event));
    };
    this.dialog.onShow.subscribe(() => this.opened());
    this.dialog.onHide.subscribe(() => this.closed());
  }

  ngOnInit(): void {
    this.dialog.styleClass = `app-dialog app-dialog--${this.size()}`;
  }

  ngOnDestroy(): void {
    this.backEntry.forget();
  }

  private opened(): void {
    if (this.layout.isMobile()) this.backEntry.add();
  }

  /** The back gesture left this dialog's entry. */
  private popped(): void {
    // Not closable while it works: back does nothing.
    if (!this.dialog.closable) return this.backEntry.restore();
    if (this.unsavedChanges()) {
      // The entry is already gone: put it back while asking, so "keep editing" stays consistent.
      this.backEntry.restore();
      this.discard(() => this.closeDialog(new Event('popstate')));
      return;
    }
    this.backEntry.forget();
    this.closeDialog(new Event('popstate'));
  }

  /** Closed by the X, Escape, a save…: remove the entry it added, if still the current one. */
  private closed(): void {
    this.backEntry.remove();
  }

  /** Drops the unsaved changes, after asking when there are some. */
  discard(proceed: () => void): void {
    if (!this.unsavedChanges()) {
      proceed();
      return;
    }
    confirmDiscard(this.confirmation, proceed);
  }
}
