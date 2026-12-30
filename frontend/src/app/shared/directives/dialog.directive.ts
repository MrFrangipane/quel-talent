import { Directive, inject, input, OnDestroy, OnInit } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';

import { LayoutService } from '../../core/layout.service';
import { confirmDiscard } from '../../core/utils/confirm';
import { IS_TOUCH_DEVICE } from './no-touch-autofocus.directive';

/**
 * `window`: a short form, a window on phones too. The others fill the screen there; from tablet
 * up, `sm` is 26rem wide, `md` 40, `lg` 60 and `xl` 80. `proof`: a form, with its document beside
 * it when there is room.
 */
export type DialogSize = 'window' | 'sm' | 'md' | 'lg' | 'xl' | 'proof';

/** History state key: how many back-closable dialogs are open at that history entry. */
const DEPTH_KEY = 'backClosesDepth';

function currentDepth(): number {
  return (history.state?.[DEPTH_KEY] as number | undefined) ?? 0;
}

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

  /** Depth of the history entry this dialog added; 0 when it has none. */
  private depth = 0;
  private readonly closeDialog: (event: Event) => void;
  private readonly onPopState = () => this.popped();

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
    // Left open by a navigation away: its entry stays (going back to it shows the page, closed).
    // Removing it here would race the router, which is adding the new page's entry.
    window.removeEventListener('popstate', this.onPopState);
  }

  private opened(): void {
    if (!this.layout.isMobile() || this.depth) return;
    this.depth = currentDepth() + 1;
    this.pushEntry();
    window.addEventListener('popstate', this.onPopState);
  }

  /** Back (or forward) moved through the history: was this dialog's entry left? */
  private popped(): void {
    if (!this.depth || currentDepth() >= this.depth) return;
    // Not closable while it works: back does nothing.
    if (!this.dialog.closable) return this.pushEntry();
    if (this.unsavedChanges()) {
      // The entry is already gone: put it back while asking, so "keep editing" stays consistent.
      this.pushEntry();
      this.discard(() => this.closeDialog(new Event('popstate')));
      return;
    }
    this.release();
    this.closeDialog(new Event('popstate'));
  }

  /** Closed by the X, Escape, a save…: remove the entry it added, if still the current one. */
  private closed(): void {
    const ownsCurrentEntry = this.depth && currentDepth() === this.depth;
    this.release();
    if (ownsCurrentEntry) history.back();
  }

  private pushEntry(): void {
    // Keeps the router's own state (navigationId…), so it treats the entry as the same page.
    history.pushState({ ...history.state, [DEPTH_KEY]: this.depth }, '');
  }

  private release(): void {
    this.depth = 0;
    window.removeEventListener('popstate', this.onPopState);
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
