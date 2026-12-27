import { InviteesResponse } from '../../../core/api/api-client';

/** A person a template can be previewed for: an invitee, or a ticket holder nobody invited. */
export interface ContactOption {
  contactKey: string;
  label: string;
}

/** The contacts of an edition, as campaigns address them (`invitee:<id>` or `attendee:<id>`). */
export function contactOptions(response: InviteesResponse): ContactOption[] {
  const invitees = response.invitees.map((invitee) => {
    const name = `${invitee.first_name} ${invitee.last_name}`.trim() || invitee.email;
    return {
      contactKey: `invitee:${invitee.id}`,
      label: `${name} · ${invitee.email}${invitee.has_ticket ? '' : ' · sans billet'}`,
    };
  });
  const holders = response.uninvited_holders.map((holder) => ({
    contactKey: `attendee:${holder.attendee_id}`,
    label: `${holder.full_name} · ${holder.email}`,
  }));
  return [...invitees, ...holders];
}
