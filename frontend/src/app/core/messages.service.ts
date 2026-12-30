import { inject, Injectable } from '@angular/core';
import { MessageService } from 'primeng/api';

import { apiErrorMessage } from './utils/api-error';

/** Key of the toast of every other message (the app shell's, and the public survey's). */
export const MAIN_TOAST = 'main';
/** Key of the toast that has « Annuler » (`<app-undo-toast>`, in the app shell). */
export const UNDO_TOAST = 'undo';
const UNDO_MS = 10_000;

interface Undoable {
  summary: string;
  detail?: string;
  /** Missing when it cannot be undone. */
  undo?: () => void;
  /** Stays until closed: for a change to many people at once. */
  sticky?: boolean;
}

/**
 * The one way to show a short message on top of the page.
 *
 * - `success`: only when the result does not show on screen (an email sent, something copied).
 * - `error`: an action that failed. It stays until closed, or until the
 *   next save, so it cannot be missed. A page that
 *   could not be loaded shows its error in place instead (`<app-load-state>`).
 * - `warn`: done, but not entirely; or something to fix first.
 */
@Injectable({ providedIn: 'root' })
export class Messages {
  private readonly service = inject(MessageService);
  private undoTimer?: ReturnType<typeof setTimeout>;

  success(summary: string, detail?: string): void {
    this.service.add({
      key: MAIN_TOAST,
      severity: 'success',
      summary,
      detail,
      life: detail ? 6000 : 3000,
    });
  }

  info(summary: string, detail?: string): void {
    this.service.add({
      key: MAIN_TOAST,
      severity: 'info',
      summary,
      detail,
      life: detail ? 6000 : 3000,
    });
  }

  warn(summary: string, detail?: string): void {
    this.service.add({ key: MAIN_TOAST, severity: 'warn', summary, detail, life: 8000 });
  }

  /** `error` is what the request failed with; or the message itself. */
  error(error: unknown, { fallback, detail }: { fallback?: string; detail?: string } = {}): void {
    const summary = typeof error === 'string' ? error : apiErrorMessage(error, fallback);
    this.service.add({ key: MAIN_TOAST, severity: 'error', summary, detail, sticky: true });
  }

  /** Before trying again: what went wrong last time no longer matters. Dialogs do it by themselves. */
  clear(): void {
    this.service.clear(MAIN_TOAST);
  }

  /** Something done, with « Annuler ». The page that shows it calls `clearUndo` when left. */
  undoable({ summary, detail, undo, sticky }: Undoable): void {
    this.clearUndo();
    // Closed from here rather than by its `life`: PrimeNG starts that again when the mouse leaves
    // the message, which brought it back after a click on « Annuler ».
    this.service.add({
      key: UNDO_TOAST,
      severity: 'success',
      summary,
      detail,
      data: undo,
      sticky: true,
    });
    if (!sticky) this.undoTimer = setTimeout(() => this.clearUndo(), UNDO_MS);
  }

  clearUndo(): void {
    clearTimeout(this.undoTimer);
    this.service.clear(UNDO_TOAST);
  }

  /** Copies, and says so: `summary` is e.g. « Lien copié ». */
  copy(text: string, summary: string): void {
    const failed = () => this.error('Impossible de copier');
    // Missing when the page is not served over https.
    if (!navigator.clipboard) return failed();
    navigator.clipboard.writeText(text).then(() => this.success(summary), failed);
  }
}
