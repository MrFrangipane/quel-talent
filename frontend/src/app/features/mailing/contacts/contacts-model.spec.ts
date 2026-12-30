import { describe, expect, it } from 'vitest';
import {
  ContactState,
  DeliveryStatus,
  IMailContactResponse,
  MailContactResponse,
  MailContactSeriesResponse,
  StaffFilter,
} from '../../../core/api/api-client';
import {
  ContactFilter,
  EMPTY_CONTACT_FILTER,
  filterContacts,
  NO_TEAM,
  reachable,
  toContactsRecipientFilter,
} from './contacts-model';

const SERIES = 7;

/** An invited person without a ticket, unless told otherwise. */
function contact(name: string, data: Partial<IMailContactResponse> = {}): MailContactResponse {
  return new MailContactResponse({
    contact_key: name,
    invitee_id: undefined,
    attendee_id: undefined,
    full_name: name,
    email: 'someone@example.org',
    group: '',
    is_invited: true,
    has_ticket: false,
    team_id: undefined,
    team_name: undefined,
    is_staff: false,
    options: [],
    order_id: undefined,
    ticket_email: '',
    unsubscribed: false,
    series: [],
    state: ContactState.Invited,
    waitlist_position: undefined,
    waitlisted_at: undefined,
    offered_at: undefined,
    declined_at: undefined,
    ...data,
  });
}

function ticketHolder(name: string, data: Partial<IMailContactResponse> = {}) {
  return contact(name, { state: ContactState.Ticket, attendee_id: name, ...data });
}

function delivery(status: DeliveryStatus): Partial<IMailContactResponse> {
  return { series: [new MailContactSeriesResponse({ series_id: SERIES, status })] };
}

/** The names that a filter keeps. */
function kept(contacts: MailContactResponse[], filter: Partial<ContactFilter>): string[] {
  return filterContacts(contacts, { ...EMPTY_CONTACT_FILTER, ...filter }).map(
    (item) => item.full_name,
  );
}

describe('filterContacts', () => {
  it('leaves out those who received the series, but not those it failed for', () => {
    const contacts = [
      contact('New'),
      contact('Sent', delivery(DeliveryStatus.Sent)),
      contact('Sending', delivery(DeliveryStatus.Sending)),
      contact('Queued', delivery(DeliveryStatus.Queued)),
      contact('Failed', delivery(DeliveryStatus.Failed)),
      contact('Cancelled', delivery(DeliveryStatus.Cancelled)),
    ];
    expect(kept(contacts, { notReceivedSeriesId: SERIES })).toEqual(['New', 'Failed', 'Cancelled']);
  });

  it('keeps only ticket holders as soon as teams, staff or options are asked for', () => {
    const contacts = [
      contact('No ticket'),
      ticketHolder('No team'),
      ticketHolder('Team 1', { team_id: 1, options: ['Repas'] }),
      ticketHolder('Staff', { team_id: 2, is_staff: true }),
    ];
    expect(kept(contacts, {})).toHaveLength(4);
    expect(kept(contacts, { teamIds: [NO_TEAM] })).toEqual(['No team']);
    expect(kept(contacts, { teamIds: [1, 2] })).toEqual(['Team 1', 'Staff']);
    expect(kept(contacts, { staff: StaffFilter.Exclude })).toEqual(['No team', 'Team 1']);
    expect(kept(contacts, { options: ['Repas'] })).toEqual(['Team 1']);
  });

  it('finds each word typed, whatever the accents and capitals', () => {
    const contacts = [contact('Hélène Dupont'), contact('Hélène Martin')];
    expect(kept(contacts, { search: 'dupont HELENE' })).toEqual(['Hélène Dupont']);
  });

  it('shows the waiting list in order, then the places offered directly', () => {
    const contacts = [
      contact('Offered', { state: ContactState.Offered }),
      contact('Second', { state: ContactState.Waitlisted, waitlist_position: 2 }),
      contact('Invited'),
      contact('First', { state: ContactState.Waitlisted, waitlist_position: 1 }),
    ];
    expect(kept(contacts, { status: 'waitlist' })).toEqual(['First', 'Second', 'Offered']);
  });
});

describe('reachable', () => {
  it('never includes the unsubscribed nor those who cannot come', () => {
    const contacts = [
      contact('Invited'),
      contact('Unsubscribed', { unsubscribed: true }),
      contact('Declined', { state: ContactState.Declined }),
      ticketHolder('Ticket declined', { state: ContactState.Ticket_declined }),
    ];
    expect(reachable(contacts).map((item) => item.full_name)).toEqual(['Invited']);
  });
});

describe('toContactsRecipientFilter', () => {
  it('says every criterion of the list', () => {
    const filter = toContactsRecipientFilter(3, {
      status: 'waitlist',
      groups: ['Amis'],
      notReceivedSeriesId: SERIES,
      search: ' ',
      teamIds: [NO_TEAM, 1],
      staff: StaffFilter.Exclude,
      options: ['Repas'],
    });
    expect(filter).toMatchObject({
      edition_id: 3,
      groups: ['Amis'],
      not_received_series: [SERIES],
      team_ids: [1],
      include_no_team: true,
      staff: StaffFilter.Exclude,
      option_titles: ['Repas'],
    });
    expect(new Set(filter?.states)).toEqual(
      new Set([ContactState.Waitlisted, ContactState.Offered]),
    );
  });

  it.each<Partial<ContactFilter>>([{ search: 'dupont' }, { status: 'unsubscribed' }])(
    'is null for what the server cannot filter: %o',
    (filter) => {
      expect(toContactsRecipientFilter(3, { ...EMPTY_CONTACT_FILTER, ...filter })).toBeNull();
    },
  );
});
