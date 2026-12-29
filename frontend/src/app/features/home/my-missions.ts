import { MyMissionResponse, OccurrenceResponse } from '../../core/api/api-client';
import { missionSpan } from '../planning/planning-model';

export const NO_MISSION = "Aucune mission pour l'instant.";
export const NOT_LINKED =
  "Aucune mission pour l'instant. Si c'est une erreur, demandez à un organisateur de relier votre compte.";

export interface MyEdition {
  occurrence: OccurrenceResponse;
  missions: MyMissionResponse[];
  /** Nothing left to do there. */
  isPast: boolean;
}

type Occurrences = Map<number, OccurrenceResponse>;

/** By edition: those to come, the nearest first, then the past ones, the latest first. */
export function myEditions(
  missions: MyMissionResponse[],
  occurrences: Occurrences,
  now: Date,
): MyEdition[] {
  const editions = new Map<number, MyEdition>();
  for (const mission of missions) {
    const occurrence = occurrences.get(mission.occurrence_id);
    if (!occurrence) continue;
    const edition = editions.get(occurrence.id) ?? { occurrence, missions: [], isPast: true };
    edition.missions.push(mission);
    if (missionSpan(mission, occurrence.date).end > now) edition.isPast = false;
    editions.set(occurrence.id, edition);
  }
  return [...editions.values()].sort((a, b) => {
    if (a.isPast !== b.isPast) return a.isPast ? 1 : -1;
    const order = a.occurrence.date.localeCompare(b.occurrence.date);
    return a.isPast ? -order : order;
  });
}

/** What is left to do, in every edition, the soonest first. */
export function upcomingMissions(
  missions: MyMissionResponse[],
  occurrences: Occurrences,
  now: Date,
): MyMissionResponse[] {
  return missions
    .flatMap((mission) => {
      const occurrence = occurrences.get(mission.occurrence_id);
      return occurrence ? [{ mission, span: missionSpan(mission, occurrence.date) }] : [];
    })
    .filter(({ span }) => span.end > now)
    .sort((a, b) => a.span.start.getTime() - b.span.start.getTime())
    .map(({ mission }) => mission);
}
