import { Directive, inject, input, OnDestroy } from '@angular/core';
import { ConfirmationService } from 'primeng/api';
import { Dialog } from 'primeng/dialog';

import { LayoutService } from '../../core/layout.service';

/** History state key: how many back-closable dialogs are open at that history entry. */
const DEPTH_KEY = 'backClosesDepth';

function currentDepth(): number {
  return (history.state?.[DEPTH_KEY] as number | undefined) ?? 0;
}

/**
 * For the dialogs that fill the screen on phones (`phone-fullscreen`): they look like a page, so
 * the back gesture must close them, not leave the page behind them (and lose what was typed).
 *
 * - Phones: opening the dialog adds a history entry (same URL, the router ignores it); back
 *   removes it and closes the dialog; closing it otherwise (X, Escape, save) removes the entry.
 *   Nested dialogs (a viewer over an editor) close one per back.
 * - Every screen: with `[unsavedChanges]="true"`, closing (back, X, Escape, mask) asks first.
 */
@Directive({ selector: 'p-dialog[appBackCloses]' })
export class BackClosesDialogDirective implements OnDestroy {
  private readonly dialog = inject(Dialog);
  private readonly layout = inject(LayoutService);
  private readonly confirmation = inject(ConfirmationService);

  /** The dialog holds edits that closing would drop. */
  readonly unsavedChanges = input(false);

  /** Depth of the history entry this dialog added; 0 when it has none. */
  private depth = 0;
  private readonly closeDialog: (event: Event) => void;
  private readonly onPopState = () => this.popped();

  constructor() {
    // The X button, Escape and a click on the mask all go through close(): asking there covers
    // them all. The host's (visibleChange) still closes it, so a save closes it without asking.
    this.closeDialog = this.dialog.close.bind(this.dialog);
    this.dialog.close = (event: Event) => {
      event.preventDefault();
      this.confirmDiscard(() => this.closeDialog(event));
    };
    this.dialog.onShow.subscribe(() => this.opened());
    this.dialog.onHide.subscribe(() => this.closed());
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
    if (this.unsavedChanges()) {
      // The entry is already gone: put it back while asking, so "keep editing" stays consistent.
      this.pushEntry();
      this.confirmDiscard(() => this.closeDialog(new Event('popstate')));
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

  private confirmDiscard(proceed: () => void): void {
    if (!this.unsavedChanges()) {
      proceed();
      return;
    }
    this.confirmation.confirm({
      header: 'Modifications non enregistrées',
      message: 'Abandonner les modifications ?',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Abandonner',
      rejectLabel: 'Continuer la modification',
      acceptButtonProps: { severity: 'danger' },
      rejectButtonProps: { severity: 'secondary', outlined: true },
      accept: proceed,
    });
  }
}
