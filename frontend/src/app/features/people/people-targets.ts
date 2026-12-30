import { MailContactResponse } from '../../core/api/api-client';
import { isDeclined, isWaiting } from '../mailing/contacts/contacts-model';

/** Some people (the selection, or one row) and the ids each action would apply to among them. */
export interface ActionTargets {
  contacts: MailContactResponse[];
  /** Those on the invite list. */
  inviteeIds: number[];
  /** Attendee ids of the ticket holders who can join it. */
  addable: string[];
  toWaitlist: number[];
  offWaitlist: number[];
  toDecline: number[];
  undecline: number[];
  offerable: number[];
  /** Attendee ids of those with a ticket: only they can have a team or be staff. */
  holders: string[];
  toStaff: string[];
  offStaff: string[];
}

/** `invitedEmails`: one email is on the invite list once, so whoever has one of them cannot join it. */
export function targetsOf(
  contacts: MailContactResponse[],
  invitedEmails: ReadonlySet<string>,
): ActionTargets {
  const invitees = contacts.filter((contact) => !!contact.invitee_id);
  const holders = contacts.filter((contact) => !!contact.attendee_id);
  const attendeeIds = (rows: MailContactResponse[]) => rows.map((contact) => contact.attendee_id!);
  const ids = (rows: MailContactResponse[]) => rows.map((contact) => contact.invitee_id!);
  return {
    contacts,
    inviteeIds: ids(invitees),
    addable: contacts
      .filter((c) => !c.invitee_id && !!c.attendee_id && !invitedEmails.has(c.email))
      .map((c) => c.attendee_id!),
    toWaitlist: ids(invitees.filter((c) => !c.has_ticket && !isWaiting(c))),
    offWaitlist: ids(invitees.filter((c) => isWaiting(c))),
    toDecline: ids(invitees.filter((c) => !isDeclined(c))),
    undecline: ids(invitees.filter((c) => isDeclined(c))),
    offerable: ids(invitees.filter((c) => !c.has_ticket && !isDeclined(c))),
    holders: attendeeIds(holders),
    toStaff: attendeeIds(holders.filter((c) => !c.is_staff)),
    offStaff: attendeeIds(holders.filter((c) => c.is_staff)),
  };
}
