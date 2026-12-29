import {
  MyMissionResponse,
  MyMissionsResponse,
  MyTaskResponse,
  MyTasksResponse,
  OccurrenceResponse,
} from '../../core/api/api-client';
import { toApiDate } from '../../core/utils/dates';
import { missionSpan } from '../planning/planning-model';
import { DayGroup, GROUP_NAMES, groupOfDay, openTasks } from '../tasks/task-model';

/** Something the user has to do: a task to finish by a day, or a mission to be at. */
export interface TodoItem {
  key: string;
  /** Empty for a task without a due date. */
  day: string;
  task?: MyTaskResponse;
  mission?: MyMissionResponse;
}

export interface TodoGroup {
  id: DayGroup;
  name: string;
  items: TodoItem[];
}

export const NOTHING = "Rien à faire pour l'instant.";
export const NOT_LINKED =
  "Rien à faire pour l'instant. Si c'est une erreur, demandez à un organisateur de relier votre compte.";

type Occurrences = Map<number, OccurrenceResponse>;

function missionsWithSpan(missions: MyMissionResponse[], occurrences: Occurrences) {
  return missions.flatMap((mission) => {
    const occurrence = occurrences.get(mission.occurrence_id);
    if (!occurrence) return [];
    // Without a day, it is somewhere around that of its edition.
    const day = mission.day ?? occurrence.date;
    return [{ mission, day, span: missionSpan(mission, occurrence.date) }];
  });
}

/** What is left to do in every edition, the soonest first. On the same day, the tasks come before the missions. */
export function todoItems(
  tasks: MyTasksResponse | null,
  missions: MyMissionsResponse | null,
  occurrences: Occurrences,
  now: Date,
): TodoItem[] {
  const coming = missionsWithSpan(missions?.missions ?? [], occurrences)
    .filter(({ span }) => span.end > now)
    .sort((a, b) => a.span.start.getTime() - b.span.start.getTime());
  const items: TodoItem[] = [
    ...openTasks(tasks?.tasks ?? []).map((task) => ({
      key: `task-${task.id}`,
      day: task.due ?? '',
      task,
    })),
    ...coming.map(({ mission, day }) => ({ key: `mission-${mission.id}`, day, mission })),
  ];
  // The sort is stable: each kind stays in its order.
  return items.sort((a, b) => (a.day || '9').localeCompare(b.day || '9'));
}

/** By urgency. Empty groups are left out. */
export function todoGroups(items: TodoItem[], now: Date): TodoGroup[] {
  const today = toApiDate(now);
  const groupOf = (item: TodoItem) =>
    // The night of yesterday may not be over: that is now, not late.
    groupOfDay(item.mission && item.day < today ? today : item.day, now);
  return (Object.keys(GROUP_NAMES) as DayGroup[])
    .map((id) => ({
      id,
      name: GROUP_NAMES[id],
      items: items.filter((item) => groupOf(item) === id),
    }))
    .filter((group) => group.items.length);
}

/** The latest first. */
export function pastMissions(
  missions: MyMissionResponse[],
  occurrences: Occurrences,
  now: Date,
): MyMissionResponse[] {
  return missionsWithSpan(missions, occurrences)
    .filter(({ span }) => span.end <= now)
    .sort((a, b) => b.span.start.getTime() - a.span.start.getTime())
    .map(({ mission }) => mission);
}
