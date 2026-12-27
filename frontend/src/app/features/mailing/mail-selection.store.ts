import { Injectable, signal } from '@angular/core';

/** People picked in the invite list, to email from the new-campaign page. */
export interface MailSelection {
  occurrenceId: number;
  contactKeys: string[];
  /** Invitees among them who have no ticket: those a place can be offered to. */
  offerableInviteeIds: number[];
}

/** Hands a selection from the invite list to the new-campaign page, which takes it once. */
@Injectable({ providedIn: 'root' })
export class MailSelectionStore {
  private readonly selection = signal<MailSelection | null>(null);

  set(selection: MailSelection): void {
    this.selection.set(selection);
  }

  /** The selection for this edition, if any; it is then forgotten (a later visit starts afresh). */
  take(occurrenceId: number): MailSelection | null {
    const selection = this.selection();
    this.selection.set(null);
    return selection?.occurrenceId === occurrenceId ? selection : null;
  }
}
