import { ContactState, DeliveryStatus, MailContactResponse } from '../../../core/api/api-client';

type Severity = 'success' | 'info' | 'warn' | 'danger' | 'secondary' | 'contrast';

/** Where a contact stands, as the server computes it (ticket, waiting list, cannot come…). */
export const CONTACT_STATUS: Record<ContactState, { label: string; severity: Severity }> = {
  [ContactState.Ticket]: { label: 'Invité · Billet', severity: 'success' },
  [ContactState.Ticket_declined]: { label: 'Billet · Ne vient pas', severity: 'danger' },
  [ContactState.Invited]: { label: 'Invité · Sans billet', severity: 'info' },
  [ContactState.Waitlisted]: { label: 'En attente', severity: 'contrast' },
  [ContactState.Offered]: { label: 'Place proposée', severity: 'contrast' },
  [ContactState.Declined]: { label: 'Ne vient pas', severity: 'secondary' },
  [ContactState.Uninvited]: { label: 'Billet sans invitation', severity: 'warn' },
};

/** The status tag of a row: with the place in line, or how long ago a place was offered. */
export function statusLabel(contact: MailContactResponse, now = new Date()): string {
  const base = CONTACT_STATUS[contact.state].label;
  if (contact.state === ContactState.Offered && contact.offered_at) {
    const days = Math.floor((now.getTime() - new Date(contact.offered_at).getTime()) / 86_400_000);
    return `${base} · ${days < 1 ? "aujourd'hui" : `il y a ${days} j`}`;
  }
  if (contact.state === ContactState.Waitlisted && contact.waitlist_position) {
    return `${base} · n° ${contact.waitlist_position}`;
  }
  return base;
}

/** The status filter: groups of states, one state, or the unsubscribed. */
export type StatusFilter =
  | 'invited'
  | 'with_ticket'
  | 'without_ticket'
  | 'waitlist'
  | 'offered'
  | 'declined'
  | 'uninvited'
  | 'unsubscribed';

export const STATUS_FILTER_OPTIONS: { label: string; value: StatusFilter }[] = [
  { label: 'Invités (avec ou sans billet)', value: 'invited' },
  { label: 'Invités avec billet', value: 'with_ticket' },
  { label: 'Invités sans billet', value: 'without_ticket' },
  { label: "Liste d'attente", value: 'waitlist' },
  { label: 'Place proposée', value: 'offered' },
  { label: 'Ne viennent pas', value: 'declined' },
  { label: 'Billets sans invitation', value: 'uninvited' },
  { label: 'Désinscrits', value: 'unsubscribed' },
];

const WITH_TICKET = new Set([ContactState.Ticket, ContactState.Ticket_declined]);
const WAITING = new Set([ContactState.Waitlisted, ContactState.Offered]);
const DECLINED = new Set([ContactState.Declined, ContactState.Ticket_declined]);

export function isWaiting(contact: MailContactResponse): boolean {
  return WAITING.has(contact.state);
}

export function isDeclined(contact: MailContactResponse): boolean {
  return DECLINED.has(contact.state);
}

export function matchesStatus(contact: MailContactResponse, filter: StatusFilter): boolean {
  switch (filter) {
    case 'invited':
      return contact.is_invited;
    case 'with_ticket':
      return contact.is_invited && WITH_TICKET.has(contact.state);
    case 'without_ticket':
      return contact.is_invited && !contact.has_ticket && !isDeclined(contact);
    case 'waitlist':
      return isWaiting(contact);
    case 'offered':
      return contact.state === ContactState.Offered;
    case 'declined':
      return isDeclined(contact);
    case 'uninvited':
      return contact.state === ContactState.Uninvited;
    case 'unsubscribed':
      return contact.unsubscribed;
  }
}

/** How a series column shows one contact's best delivery. */
export const SERIES_ICON: Record<DeliveryStatus, { icon: string; color: string; label: string }> = {
  [DeliveryStatus.Sent]: { icon: 'pi pi-check-circle', color: 'text-green-500', label: 'Envoyé' },
  [DeliveryStatus.Sending]: { icon: 'pi pi-clock', color: 'text-blue-500', label: 'En cours' },
  [DeliveryStatus.Queued]: {
    icon: 'pi pi-clock',
    color: 'text-color-secondary',
    label: 'En attente',
  },
  [DeliveryStatus.Failed]: { icon: 'pi pi-times-circle', color: 'text-red-500', label: 'Échec' },
  [DeliveryStatus.Cancelled]: { icon: 'pi pi-ban', color: 'text-orange-500', label: 'Annulé' },
};

export function seriesStatus(
  contact: MailContactResponse,
  seriesId: number,
): DeliveryStatus | null {
  return contact.series.find((s) => s.series_id === seriesId)?.status ?? null;
}

/** Sent, being sent or waiting: a new pass of the series leaves them out. */
export function hasReceived(contact: MailContactResponse, seriesId: number): boolean {
  const status = seriesStatus(contact, seriesId);
  return (
    status === DeliveryStatus.Sent ||
    status === DeliveryStatus.Sending ||
    status === DeliveryStatus.Queued
  );
}

export type ContactCounts = Record<StatusFilter, number>;

export function contactCounts(contacts: MailContactResponse[]): ContactCounts {
  const counts = Object.fromEntries(
    STATUS_FILTER_OPTIONS.map((option) => [option.value, 0]),
  ) as ContactCounts;
  for (const contact of contacts) {
    for (const option of STATUS_FILTER_OPTIONS) {
      if (matchesStatus(contact, option.value)) counts[option.value]++;
    }
  }
  return counts;
}

export interface ContactFilter {
  status: StatusFilter | null;
  groups: string[];
  notReceivedSeriesId: number | null;
  search: string;
}

export const EMPTY_CONTACT_FILTER: ContactFilter = {
  status: null,
  groups: [],
  notReceivedSeriesId: null,
  search: '',
};

export function filterContacts(
  contacts: MailContactResponse[],
  filter: ContactFilter,
): MailContactResponse[] {
  const search = filter.search.trim().toLowerCase();
  const rows = contacts.filter(
    (contact) =>
      (!filter.status || matchesStatus(contact, filter.status)) &&
      (!filter.groups.length || filter.groups.includes(contact.group)) &&
      (filter.notReceivedSeriesId === null || !hasReceived(contact, filter.notReceivedSeriesId)) &&
      (!search ||
        contact.full_name.toLowerCase().includes(search) ||
        contact.email.toLowerCase().includes(search)),
  );
  // The waiting list reads in order: by place in line, then whoever was offered a place directly.
  if (filter.status === 'waitlist' || filter.status === 'offered') {
    rows.sort((a, b) => (a.waitlist_position ?? 1e9) - (b.waitlist_position ?? 1e9));
  }
  return rows;
}

/** A file or pasted text as the import expects it: CSV with `;` or `,` works as is. */
export async function readImportFile(file: File): Promise<string> {
  const text = await file.text();
  return text.replace(/^\uFEFF/, '');
}
