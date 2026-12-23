import { AttendeeResponse, TeamResponse } from '../../../core/api/api-client';

export interface AttendeeRow {
  attendee: AttendeeResponse;
  /** Undefined without a team. */
  team: TeamResponse | undefined;
  teamName: string;
  options: string;
  /** Everything the search box looks into, see `searchable`. */
  search: string;
}

/** A team, `none` for the attendees without a team, or null for everyone. */
export type TeamFilter = number | 'none' | null;

export interface AttendeeFilters {
  search: string;
  team: TeamFilter;
  isStaff: boolean | null;
  option: string | null;
}

export interface Headcount {
  total: number;
  staff: number;
}

/** Lower case without accents: "helene" finds "Hélène". */
function searchable(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();
}

export function toAttendeeRow(
  attendee: AttendeeResponse,
  teamsById: Map<number, TeamResponse>,
): AttendeeRow {
  const team = attendee.team_id ? teamsById.get(attendee.team_id) : undefined;
  return {
    attendee,
    team,
    teamName: team?.name ?? '',
    options: attendee.paid_options.join(', '),
    search: searchable(`${attendee.name} ${attendee.surname} ${attendee.email}`),
  };
}

export function filterRows(rows: AttendeeRow[], filters: AttendeeFilters): AttendeeRow[] {
  const words = searchable(filters.search).split(/\s+/).filter(Boolean);
  return rows.filter(
    ({ attendee, team, search }) =>
      (filters.team === null || filters.team === (team?.id ?? 'none')) &&
      (filters.isStaff === null || filters.isStaff === attendee.is_staff) &&
      (filters.option === null || attendee.paid_options.includes(filters.option)) &&
      words.every((word) => search.includes(word)),
  );
}

export function countRows(rows: AttendeeRow[]): Headcount {
  return { total: rows.length, staff: rows.filter((row) => row.attendee.is_staff).length };
}
