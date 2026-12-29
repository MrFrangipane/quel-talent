import {
  MissionResponse,
  PlanningMemberResponse,
  PlanningResponse,
  VolunteerResponse,
} from '../../core/api/api-client';
import { fromApiDate } from '../../core/utils/dates';

/** What starts before this hour belongs to the night of the chosen day (same rule as the API). */
const NIGHT_ENDS_AT = '05:00';

const longDay = new Intl.DateTimeFormat('fr-FR', {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
});
const dayAndMonth = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long' });

export interface PlanningMoment {
  label: string;
  missions: MissionResponse[];
}

export interface PlanningDay {
  /** The day, or empty for the missions without one. */
  key: string;
  /** « Jour J », « Veille »… or empty when the date says it all. */
  name: string;
  date: string;
  moments: PlanningMoment[];
}

function daysBetween(from: string, to: string): number {
  // Rounded: a day is 23 or 25 hours long when the clocks change.
  return Math.round((fromApiDate(to).getTime() - fromApiDate(from).getTime()) / 86_400_000);
}

const RELATIVE_DAYS: Record<number, string> = { [-1]: 'Veille', 0: 'Jour J', 1: 'Lendemain' };

export interface DayShortcut {
  label: string;
  date: Date;
}

/** The days around the edition, as the planning names them. */
export function dayShortcuts(occurrenceDate: Date): DayShortcut[] {
  return [-1, 0, 1].map((offset) => ({
    label: RELATIVE_DAYS[offset],
    date: new Date(
      occurrenceDate.getFullYear(),
      occurrenceDate.getMonth(),
      occurrenceDate.getDate() + offset,
    ),
  }));
}

function momentOf(mission: MissionResponse): string {
  const start = mission.start;
  if (!start) return mission.day ? 'Dans la journée' : '';
  if (start < NIGHT_ENDS_AT) return 'Soirée';
  if (start < '12:00') return 'Matin';
  return start < '18:00' ? 'Après-midi' : 'Soirée';
}

/** The missions by day, then by moment. The API gives them in order. */
export function planningDays(missions: MissionResponse[], occurrenceDate: string): PlanningDay[] {
  const days: PlanningDay[] = [];
  for (const mission of missions) {
    const key = mission.day ?? '';
    let day = days.at(-1);
    if (!day || day.key !== key) {
      day = {
        key,
        name: key ? (RELATIVE_DAYS[daysBetween(occurrenceDate, key)] ?? '') : 'Sans horaire',
        date: key ? longDay.format(fromApiDate(key)) : '',
        moments: [],
      };
      days.push(day);
    }
    const label = momentOf(mission);
    const moment = day.moments.at(-1);
    if (moment?.label === label) moment.missions.push(mission);
    else day.moments.push({ label, missions: [mission] });
  }
  return days;
}

/** « 14:00 – 18:00 », « À partir de 16:30 », or empty. */
export function missionTime(mission: MissionResponse): string {
  if (!mission.start) return '';
  return mission.end ? `${mission.start} – ${mission.end}` : `À partir de ${mission.start}`;
}

/**
 * A time as people type it (« 9 », « 9h30 », « 930 », « 21:30 », « minuit ») → `HH:MM`. Empty stays
 * empty; null when it is not a time.
 */
export function parseTime(text: string): string | null {
  const typed = text.trim().toLowerCase();
  if (!typed) return '';
  if (typed === 'midi') return '12:00';
  if (typed === 'minuit') return '00:00';
  const match =
    /^(\d{1,2})(?:\s*[h:.]\s*(\d{0,2}))?$/.exec(typed) ?? /^(\d{1,2})(\d{2})$/.exec(typed);
  if (!match) return null;
  const hours = Number(match[1]);
  const minutes = Number(match[2] || 0);
  if (hours > 23 || minutes > 59) return null;
  return `${match[1].padStart(2, '0')}:${`${minutes}`.padStart(2, '0')}`;
}

// ── Series ────────────────────────────────────────────────

/** Same limits as the API. */
export const MAX_SERIES = 50;
export const MIN_SHIFT_MINUTES = 5;
const DAY_MINUTES = 24 * 60;

function minutesOf(time: string): number {
  const [hours, minutes] = time.split(':').map(Number);
  return hours * 60 + minutes;
}

/** How a period is cut into shifts: how many, and how long the last one is. An end at or before the start is the next day. */
export function seriesShifts(
  start: string,
  end: string,
  everyMinutes: number,
): { count: number; lastMinutes: number } {
  const length = (minutesOf(end) - minutesOf(start) + DAY_MINUTES) % DAY_MINUTES || DAY_MINUTES;
  const count = Math.ceil(length / everyMinutes);
  return { count, lastMinutes: length - (count - 1) * everyMinutes };
}

// ── Gaps and conflicts ────────────────────────────────────

/** Fewer people than needed. Without a target, nobody is missing. */
export function isUnderstaffed(mission: MissionResponse): boolean {
  return !!mission.people_needed && mission.assignments.length < mission.people_needed;
}

/** Start and end in minutes, comparable from one day to another. Null when one of them is unknown. */
function period(mission: MissionResponse): [number, number] | null {
  if (!mission.day || !mission.start || !mission.end) return null;
  const [year, month, day] = mission.day.split('-').map(Number);
  const night = mission.start < NIGHT_ENDS_AT ? DAY_MINUTES : 0;
  const start = Date.UTC(year, month - 1, day) / 60_000 + night + minutesOf(mission.start);
  const { lastMinutes: length } = seriesShifts(mission.start, mission.end, DAY_MINUTES);
  return [start, start + length];
}

/** Someone who is on another mission at the same time. */
export interface Conflict {
  volunteerId: number;
  name: string;
  others: string;
}

/** The conflicts of each mission, by its id. Ending when the other starts is not one. */
export function planningConflicts(missions: MissionResponse[]): Map<number, Conflict[]> {
  const byVolunteer = new Map<
    number,
    { mission: MissionResponse; name: string; start: number; end: number }[]
  >();
  for (const mission of missions) {
    const times = period(mission);
    if (!times) continue;
    for (const person of mission.assignments) {
      const theirs = byVolunteer.get(person.volunteer_id) ?? [];
      theirs.push({ mission, name: person.name, start: times[0], end: times[1] });
      byVolunteer.set(person.volunteer_id, theirs);
    }
  }
  const conflicts = new Map<number, Conflict[]>();
  for (const [volunteerId, theirs] of byVolunteer) {
    for (const one of theirs) {
      const others = theirs.filter(
        (other) => other !== one && one.start < other.end && other.start < one.end,
      );
      if (!others.length) continue;
      const list = conflicts.get(one.mission.id) ?? [];
      list.push({
        volunteerId,
        name: one.name,
        others: others
          .map(({ mission }) => `${mission.title} (${missionTime(mission)})`)
          .join(', '),
      });
      conflicts.set(one.mission.id, list);
    }
  }
  return conflicts;
}

/** Spells out which night it is, when the times go past midnight. */
export function nightHint(day: Date | null, start: string, end: string): string {
  if (!day || !start) return '';
  const startsAtNight = start < NIGHT_ENDS_AT;
  if (!startsAtNight && !(end && end <= start)) return '';
  const next = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
  const night = `dans la nuit du ${dayAndMonth.format(day)} au ${dayAndMonth.format(next)}`;
  return startsAtNight ? `Commence ${night}.` : `Se termine ${night}.`;
}

export function canEdit(planning: PlanningResponse | null, departmentId?: number): boolean {
  if (!planning) return false;
  return (
    planning.can_edit_all ||
    (departmentId != null && planning.editable_department_ids.includes(departmentId))
  );
}

// ── Finding someone ───────────────────────────────────────

/** Someone the assignment field offers. */
export interface PersonOption {
  kind: 'volunteer' | 'member' | 'new';
  key: string;
  /** What the field shows and what is searched. */
  name: string;
  emoji: string;
  volunteerId?: number;
  userId?: string;
}

/** Without accents nor capitals, to compare names. */
export function searchKey(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .trim()
    .toLowerCase();
}

/** « phil » finds Philippe, and « philippe » finds Phil: both may be the same person. */
function isClose(name: string, search: string): boolean {
  const key = searchKey(name);
  return key.includes(search) || (key.length >= 3 && search.startsWith(key));
}

/**
 * The volunteers, then the members who are not one yet, then adding the name as typed. The new
 * name comes last, so Enter never creates « Phil » when Philippe may be the one meant.
 */
export function personOptions(
  query: string,
  volunteers: VolunteerResponse[],
  members: PlanningMemberResponse[],
  assignedIds: Set<number>,
): PersonOption[] {
  const search = searchKey(query);
  const known: PersonOption[] = [
    ...volunteers
      .filter((item) => !item.is_archived && !assignedIds.has(item.id))
      .map((item) => ({
        kind: 'volunteer' as const,
        key: `volunteer:${item.id}`,
        name: item.name,
        emoji: item.emoji,
        volunteerId: item.id,
      })),
    ...members.map((item) => ({
      kind: 'member' as const,
      key: `member:${item.user_id}`,
      name: item.name,
      emoji: '',
      userId: item.user_id,
    })),
  ].filter((option) => isClose(option.name, search));
  // The names that start with what was typed first, each group keeping its order.
  const starts = (option: PersonOption) => searchKey(option.name).startsWith(search);
  const options = [...known.filter(starts), ...known.filter((option) => !starts(option))];
  const name = query.trim();
  const taken = [...volunteers.filter((item) => !item.is_archived), ...members].some(
    (item) => searchKey(item.name) === search,
  );
  if (name && !taken) options.push({ kind: 'new', key: 'new', name, emoji: '' });
  return options;
}

/** One or two letters, for those without an emoji. */
export function initials(name: string): string {
  const words = name.split(/[\s-]+/).filter(Boolean);
  return words
    .slice(0, 2)
    .map((word) => [...word][0].toUpperCase())
    .join('');
}
