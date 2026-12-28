import {
  AudienceKind,
  ContactState,
  DeliveryStatus,
  MailContactResponse,
  RecipientFilterDto,
  StaffFilter,
} from '../../../core/api/api-client';

/** In the teams filter: the people without a team. */
export const NO_TEAM = -1;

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

/**
 * The status filter. The first five split everyone (each person is in exactly one);
 * "unsubscribed" is a flag on top of them.
 */
export type StatusFilter =
  'ticket' | 'no_ticket' | 'waitlist' | 'declined' | 'uninvited' | 'unsubscribed';

const STATUS_BUCKET: Record<ContactState, StatusFilter> = {
  [ContactState.Ticket]: 'ticket',
  [ContactState.Invited]: 'no_ticket',
  [ContactState.Waitlisted]: 'waitlist',
  [ContactState.Offered]: 'waitlist',
  [ContactState.Declined]: 'declined',
  [ContactState.Ticket_declined]: 'declined',
  [ContactState.Uninvited]: 'uninvited',
};

/** How a campaign sent to one status filter is described ("Liste d'attente"…). */
export const STATUS_FILTER_LABEL: Record<StatusFilter, string> = {
  ticket: 'Invités avec billet',
  no_ticket: 'Invités sans billet',
  waitlist: "Liste d'attente",
  declined: 'Ne viennent pas',
  uninvited: 'Billets non invités',
  unsubscribed: 'Désinscrits',
};

/** The server states a status filter stands for (none for "unsubscribed", a flag, not a state). */
export function statesOf(filter: StatusFilter): ContactState[] {
  return (Object.keys(STATUS_BUCKET) as ContactState[]).filter(
    (state) => STATUS_BUCKET[state] === filter,
  );
}

/** The status filter some states stand for, if they are exactly one filter's. */
export function statusFilterOf(states: readonly ContactState[]): StatusFilter | null {
  const filters = new Set(states.map((state) => STATUS_BUCKET[state]));
  if (filters.size !== 1) return null;
  const [filter] = filters;
  return statesOf(filter).length === states.length ? filter : null;
}

export function isWaiting(contact: MailContactResponse): boolean {
  return STATUS_BUCKET[contact.state] === 'waitlist';
}

export function isDeclined(contact: MailContactResponse): boolean {
  return STATUS_BUCKET[contact.state] === 'declined';
}

export function matchesStatus(contact: MailContactResponse, filter: StatusFilter): boolean {
  return filter === 'unsubscribed' ? contact.unsubscribed : STATUS_BUCKET[contact.state] === filter;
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
  const counts: ContactCounts = {
    ticket: 0,
    no_ticket: 0,
    waitlist: 0,
    declined: 0,
    uninvited: 0,
    unsubscribed: 0,
  };
  for (const contact of contacts) {
    counts[STATUS_BUCKET[contact.state]]++;
    if (contact.unsubscribed) counts.unsubscribed++;
  }
  return counts;
}

/** What one contact received, as the "Reçu" column shows it. */
export interface ReceivedSummary {
  received: number;
  failed: number;
  tooltip: string;
}

export function receivedSummary(
  contact: MailContactResponse,
  series: { id: number; template_name: string }[],
): ReceivedSummary {
  let received = 0;
  let failed = 0;
  const lines: string[] = [];
  for (const s of series) {
    const status = seriesStatus(contact, s.id);
    if (hasReceived(contact, s.id)) received++;
    if (status === DeliveryStatus.Failed) failed++;
    lines.push(`${s.template_name} : ${status ? SERIES_ICON[status].label : 'non envoyé'}`);
  }
  return { received, failed, tooltip: lines.join(' · ') };
}

export interface ContactFilter {
  status: StatusFilter | null;
  groups: string[];
  notReceivedSeriesId: number | null;
  search: string;
  /** Team ids, `NO_TEAM` for no team. Teams, staff and options keep only ticket holders. */
  teamIds: number[];
  staff: StaffFilter;
  options: string[];
}

export const EMPTY_CONTACT_FILTER: ContactFilter = {
  status: null,
  groups: [],
  notReceivedSeriesId: null,
  search: '',
  teamIds: [],
  staff: StaffFilter.All,
  options: [],
};

/** As the server's recipient filter: team, staff and option criteria keep only ticket holders. */
function matchesTicketCriteria(contact: MailContactResponse, filter: ContactFilter): boolean {
  const { teamIds, staff, options } = filter;
  if (!teamIds.length && staff === StaffFilter.All && !options.length) return true;
  if (!contact.attendee_id) return false;
  if (teamIds.length && !teamIds.includes(contact.team_id ?? NO_TEAM)) return false;
  if (staff === StaffFilter.Only && !contact.is_staff) return false;
  if (staff === StaffFilter.Exclude && contact.is_staff) return false;
  return !options.length || contact.options.some((option) => options.includes(option));
}

/**
 * The campaign filter for what the list shows, so that a later "send to the new ones" applies it
 * again. Null when the list cannot be said as a filter (a search, or the unsubscribed): then the
 * people shown are sent to by name.
 */
export function toContactsRecipientFilter(
  occurrenceId: number,
  filter: ContactFilter,
): RecipientFilterDto | null {
  if (filter.search.trim() || filter.status === 'unsubscribed') return null;
  return new RecipientFilterDto({
    occurrence_id: occurrenceId,
    audience: AudienceKind.Everyone,
    states: filter.status ? statesOf(filter.status) : [],
    groups: filter.groups,
    not_received_series: filter.notReceivedSeriesId === null ? [] : [filter.notReceivedSeriesId],
    team_ids: filter.teamIds.filter((id) => id !== NO_TEAM),
    include_no_team: filter.teamIds.includes(NO_TEAM),
    staff: filter.staff,
    option_titles: filter.options,
    contact_keys: [],
  });
}

/** Who a campaign can reach among these: not those who cannot come, nor the unsubscribed. */
export function reachable(contacts: MailContactResponse[]): MailContactResponse[] {
  return contacts.filter((contact) => !isDeclined(contact) && !contact.unsubscribed);
}

/** Lower case without accents: "helene" finds "Hélène". */
function searchable(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();
}

export function filterContacts(
  contacts: MailContactResponse[],
  filter: ContactFilter,
): MailContactResponse[] {
  const words = searchable(filter.search).split(/\s+/).filter(Boolean);
  const rows = contacts.filter(
    (contact) =>
      (!filter.status || matchesStatus(contact, filter.status)) &&
      (!filter.groups.length || filter.groups.includes(contact.group)) &&
      (filter.notReceivedSeriesId === null || !hasReceived(contact, filter.notReceivedSeriesId)) &&
      matchesTicketCriteria(contact, filter) &&
      words.every((word) => searchable(`${contact.full_name} ${contact.email}`).includes(word)),
  );
  // The waiting list reads in order: by place in line, then whoever was offered a place directly.
  if (filter.status === 'waitlist') {
    rows.sort((a, b) => (a.waitlist_position ?? 1e9) - (b.waitlist_position ?? 1e9));
  }
  return rows;
}

/** A file or pasted text as the import expects it: CSV with `;` or `,` works as is. */
export async function readImportFile(file: File): Promise<string> {
  const text = await file.text();
  return text.replace(/^\uFEFF/, '');
}
