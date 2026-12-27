import { AttendeeResponse, RecipientFilterDto, StaffFilter } from '../../../core/api/api-client';

/** In the teams picker: the attendees without a team. */
export const NO_TEAM = -1;

export interface FilterValues {
  teamIds: number[];
  staff: StaffFilter;
  optionTitles: string[];
}

export function toRecipientFilter(occurrenceId: number, values: FilterValues): RecipientFilterDto {
  return new RecipientFilterDto({
    occurrence_id: occurrenceId,
    team_ids: values.teamIds.filter((id) => id !== NO_TEAM),
    include_no_team: values.teamIds.includes(NO_TEAM),
    staff: values.staff,
    option_titles: values.optionTitles,
  });
}

/** Every option someone paid for, sorted. */
export function paidOptions(attendees: AttendeeResponse[]): string[] {
  const titles = new Set(attendees.flatMap((attendee) => attendee.paid_options));
  return [...titles].sort((a, b) => a.localeCompare(b, 'fr'));
}
