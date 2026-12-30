import { AudienceKind, RecipientFilterDto, StaffFilter } from '../../../core/api/api-client';
import { plural } from '../../../core/utils/plural';
import { STATUS_FILTER_LABEL, statusFilterOf } from '../contacts/contacts-model';

/** Audiences of campaigns sent before the invite list chose recipients (still shown on them). */
const AUDIENCE_LABEL: Record<AudienceKind, string> = {
  [AudienceKind.Ticket_holders]: 'Participants (billet)',
  [AudienceKind.Invited_without_ticket]: 'Invités sans billet',
  [AudienceKind.Invited]: 'Tous les invités',
  [AudienceKind.Waitlisted]: "Liste d'attente",
  [AudienceKind.Everyone]: 'Tout le monde',
};

/** People picked in the invite list: everyone of them, minus who cannot come or unsubscribed. */
export function toSelectionFilter(editionId: number, contactKeys: string[]): RecipientFilterDto {
  return new RecipientFilterDto({
    edition_id: editionId,
    audience: AudienceKind.Everyone,
    contact_keys: contactKeys,
    states: [],
    groups: [],
    not_received_series: [],
    team_ids: [],
    include_no_team: false,
    staff: StaffFilter.All,
    option_titles: [],
  });
}

/**
 * Who a campaign was for, in a few words: "Liste d'attente · Vague 2", "3 personnes choisies",
 * "Tout le monde · équipe Rouge · sans le staff". Follow-up exclusions are left out (the
 * "Passage N" tag says it).
 */
export function describeAudience(
  filter: RecipientFilterDto,
  teamNames: ReadonlyMap<number, string>,
): string {
  if (filter.contact_keys?.length) {
    return plural(filter.contact_keys.length, 'personne choisie', 'personnes choisies');
  }
  const status = filter.states?.length ? statusFilterOf(filter.states) : null;
  const parts = [
    status
      ? STATUS_FILTER_LABEL[status]
      : AUDIENCE_LABEL[filter.audience ?? AudienceKind.Ticket_holders],
  ];
  if (filter.groups?.length && filter.audience !== AudienceKind.Ticket_holders) {
    parts.push(filter.groups.join(', '));
  }
  const teams = (filter.team_ids ?? []).map((id) => teamNames.get(id) ?? `#${id}`);
  if (filter.include_no_team) teams.push('sans équipe');
  if (teams.length) parts.push(`${teams.length > 1 ? 'équipes' : 'équipe'} ${teams.join(', ')}`);
  if (filter.staff === StaffFilter.Only) parts.push('staff seulement');
  if (filter.staff === StaffFilter.Exclude) parts.push('sans le staff');
  if (filter.option_titles?.length) {
    parts.push(
      `${filter.option_titles.length > 1 ? 'options' : 'option'} ${filter.option_titles.join(', ')}`,
    );
  }
  return parts.join(' · ');
}
