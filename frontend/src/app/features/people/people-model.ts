import {
  AttendeeResponse,
  ContactState,
  MailContactResponse,
  TeamResponse,
} from '../../core/api/api-client';

/** A ticket holder as a row, for those who may not see the invite list. */
export function toPerson(attendee: AttendeeResponse, teams: TeamResponse[]): MailContactResponse {
  return new MailContactResponse({
    contact_key: `attendee:${attendee.id}`,
    invitee_id: undefined,
    attendee_id: attendee.id,
    full_name: `${attendee.name} ${attendee.surname}`.trim(),
    email: attendee.email,
    group: '',
    is_invited: false,
    has_ticket: true,
    team_id: attendee.team_id,
    team_name: teamName(attendee.team_id, teams),
    is_staff: attendee.is_staff,
    options: attendee.paid_options,
    order_id: attendee.order_id,
    ticket_email: attendee.email,
    unsubscribed: false,
    series: [],
    state: ContactState.Uninvited,
    waitlist_position: undefined,
    waitlisted_at: undefined,
    offered_at: undefined,
    declined_at: undefined,
  });
}

/** The rows with the teams and staff flags just saved. */
export function withAssignments(
  people: MailContactResponse[],
  attendees: AttendeeResponse[],
  teams: TeamResponse[],
): MailContactResponse[] {
  const byId = new Map(attendees.map((attendee) => [attendee.id, attendee]));
  return people.map((person) => {
    const attendee = person.attendee_id ? byId.get(person.attendee_id) : undefined;
    if (!attendee) return person;
    const { team_id, is_staff } = attendee;
    return new MailContactResponse({
      ...person,
      team_id,
      is_staff,
      team_name: teamName(team_id, teams),
    });
  });
}

function teamName(id: number | undefined, teams: TeamResponse[]): string | undefined {
  return teams.find((team) => team.id === id)?.name;
}

/** Tickets bought together one after the other; those without a ticket of their own come last. */
export function sortByOrder(people: MailContactResponse[]): MailContactResponse[] {
  const order = (person: MailContactResponse) => person.order_id ?? Number.MAX_SAFE_INTEGER;
  return [...people].sort((a, b) => order(a) - order(b));
}

/** "Limitør 93 (12, dont 2 staff)", for the team filter. */
export function headcountLabel(name: string, people: MailContactResponse[]): string {
  const staff = people.filter((person) => person.is_staff).length;
  return `${name} (${people.length}${staff ? `, dont ${staff} staff` : ''})`;
}
