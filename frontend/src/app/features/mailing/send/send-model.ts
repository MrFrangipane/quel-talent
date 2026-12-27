import {
  AttendeeResponse,
  AudienceKind,
  RecipientFilterDto,
  StaffFilter,
} from '../../../core/api/api-client';

/** In the teams picker: the attendees without a team. */
export const NO_TEAM = -1;

export interface FilterValues {
  audience: AudienceKind;
  groups: string[];
  teamIds: number[];
  staff: StaffFilter;
  optionTitles: string[];
  notReceivedSeries: number[];
}

export const AUDIENCE_OPTIONS = [
  { label: 'Participants (billet)', value: AudienceKind.Ticket_holders },
  { label: 'Invités sans billet', value: AudienceKind.Invited_without_ticket },
  { label: 'Tous les invités', value: AudienceKind.Invited },
  { label: "Liste d'attente", value: AudienceKind.Waitlisted },
  { label: 'Tout le monde', value: AudienceKind.Everyone },
];

/** The invitee groups only narrow audiences that include invitees. */
export function audienceHasInvitees(audience: AudienceKind): boolean {
  return audience !== AudienceKind.Ticket_holders;
}

/** People picked in the invite list: everyone of them, minus who cannot come or unsubscribed. */
export function toSelectionFilter(occurrenceId: number, contactKeys: string[]): RecipientFilterDto {
  return new RecipientFilterDto({
    occurrence_id: occurrenceId,
    audience: AudienceKind.Everyone,
    contact_keys: contactKeys,
    groups: [],
    not_received_series: [],
    team_ids: [],
    include_no_team: false,
    staff: StaffFilter.All,
    option_titles: [],
  });
}

export function toRecipientFilter(occurrenceId: number, values: FilterValues): RecipientFilterDto {
  return new RecipientFilterDto({
    occurrence_id: occurrenceId,
    audience: values.audience,
    groups: audienceHasInvitees(values.audience) ? values.groups : [],
    not_received_series: values.notReceivedSeries,
    team_ids: values.teamIds.filter((id) => id !== NO_TEAM),
    include_no_team: values.teamIds.includes(NO_TEAM),
    staff: values.staff,
    option_titles: values.optionTitles,
    contact_keys: [],
  });
}

/** Every option someone paid for, sorted. */
export function paidOptions(attendees: AttendeeResponse[]): string[] {
  const titles = new Set(attendees.flatMap((attendee) => attendee.paid_options));
  return [...titles].sort((a, b) => a.localeCompare(b, 'fr'));
}
