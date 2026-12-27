import { Injectable, signal } from '@angular/core';

import { RecipientFilterDto } from '../../core/api/api-client';

/** Who to email, as chosen in the invite list: what it shows, or the people ticked in it. */
export interface MailSelection {
  occurrenceId: number;
  filter: RecipientFilterDto;
  /** In a few words, for the new-campaign page ("Liste d'attente · Vague 2", "3 personnes choisies"). */
  description: string;
  /** Invitees among them who have no ticket: those a place can be offered to (or none to offer). */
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
