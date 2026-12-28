import { Injectable } from '@angular/core';

import { RecipientFilterDto } from '../../core/api/api-client';
import { ContactFilter } from './contacts/contacts-model';

/** Who to email, as chosen in the invite list: what it shows, or the people ticked in it. */
export interface MailSelection {
  occurrenceId: number;
  filter: RecipientFilterDto;
  /** In a few words, for the new-campaign page ("Liste d'attente · Vague 2", "3 personnes choisies"). */
  description: string;
  /** Invitees among them who have no ticket: those a place can be offered to (or none to offer). */
  offerableInviteeIds: number[];
}

/** The invite list as it was left to write an email: its filters and the people ticked. */
export interface InviteListState {
  filter: ContactFilter;
  selected: ReadonlySet<string>;
}

/**
 * Carries a selection from the invite list to the new-campaign page, and the list's state back.
 * Kept until the email is sent, so that a detour (the template, the list) loses nothing.
 */
@Injectable({ providedIn: 'root' })
export class MailSelectionStore {
  private selection: MailSelection | null = null;
  private listState: InviteListState | null = null;
  /** The new-campaign page was opened since the list was last shown: going back restores it. */
  private returning = false;
  /** The template chosen on the new-campaign page. */
  private templateId: number | null = null;

  set(selection: MailSelection, listState: InviteListState): void {
    this.selection = selection;
    this.listState = listState;
    this.returning = false;
    this.templateId = null;
  }

  /** For the new-campaign page: the selection for this edition, if any. */
  open(occurrenceId: number): { selection: MailSelection; templateId: number | null } | null {
    if (this.selection?.occurrenceId !== occurrenceId) return null;
    this.returning = true;
    return { selection: this.selection, templateId: this.templateId };
  }

  keepTemplate(templateId: number | null): void {
    this.templateId = templateId;
  }

  /** For the invite list: how it was left. Once per visit to the new-campaign page. */
  takeListState(occurrenceId: number): InviteListState | null {
    if (!this.returning || this.selection?.occurrenceId !== occurrenceId) return null;
    this.returning = false;
    return this.listState;
  }

  /** The email is sent: the next visits start afresh. */
  clear(): void {
    this.selection = null;
    this.listState = null;
    this.returning = false;
    this.templateId = null;
  }
}
