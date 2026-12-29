import { MissionTemplateLineDto } from '../../../core/api/api-client';
import { daysBeforeLabel, daysBeforeOptions } from '../../templates/day-offset';
import { EditableLine, nextLineKey } from '../../templates/editable-lines';
import { MAX_SERIES, missionTime, parseTime, seriesShifts } from '../planning-model';

export const DAY_OPTIONS = daysBeforeOptions('Sans jour', [7, 6, 5, 4, 3, 2, 1, 0, -1, -2, -3, -7]);

/** « 1 h 30 », « 45 min » */
export function durationLabel(minutes: number): string {
  const [hours, rest] = [Math.floor(minutes / 60), minutes % 60];
  if (!hours) return `${rest} min`;
  return rest ? `${hours} h ${`${rest}`.padStart(2, '0')}` : `${hours} h`;
}

export const SHIFT_OPTIONS = [
  { value: null, label: 'Sans créneaux' },
  ...[15, 30, 45, 60, 90, 120, 150, 180, 240, 300, 360].map((value) => ({
    value,
    label: `Par ${durationLabel(value)}`,
  })),
];

/** A line being edited. The times are as typed: see `parseTime`. */
export interface MissionLineForm extends EditableLine {
  departmentId: number | null;
  daysBefore: number | null;
  start: string;
  end: string;
  everyMinutes: number | null;
  place: string;
  peopleNeeded: number | null;
}

export function newMissionLine(line: Partial<MissionLineForm> = {}): MissionLineForm {
  return {
    title: '',
    departmentId: null,
    daysBefore: null,
    start: '',
    end: '',
    everyMinutes: null,
    place: '',
    peopleNeeded: null,
    note: '',
    ...line,
    key: nextLineKey(),
  };
}

export function toMissionLine(line: MissionTemplateLineDto): MissionLineForm {
  return newMissionLine({
    title: line.title,
    departmentId: line.department_id ?? null,
    daysBefore: line.days_before ?? null,
    start: line.start ?? '',
    end: line.end ?? '',
    everyMinutes: line.every_minutes ?? null,
    place: line.place,
    peopleNeeded: line.people_needed ?? null,
    note: line.note,
  });
}

type Shifts = ReturnType<typeof seriesShifts>;

/** How a period is cut into shifts; null when it stays in one piece. */
export function shiftsOf(
  start?: string | null,
  end?: string | null,
  everyMinutes?: number | null,
): Shifts | null {
  if (!start || !end || !everyMinutes) return null;
  const shifts = seriesShifts(start, end, everyMinutes);
  return shifts.count > 1 ? shifts : null;
}

/** « 6 créneaux de 1 h, le dernier de 30 min » */
export function shiftsLabel({ count, lastMinutes }: Shifts, everyMinutes: number): string {
  const last = lastMinutes < everyMinutes ? `, le dernier de ${durationLabel(lastMinutes)}` : '';
  return `${count} créneaux de ${durationLabel(everyMinutes)}${last}`;
}

/** What is worth reading besides the title, the pôle and the time. */
export function missionDetails(line: MissionTemplateLineDto): string[] {
  const people = line.people_needed;
  const shifts = shiftsOf(line.start, line.end, line.every_minutes);
  return [
    shifts ? shiftsLabel(shifts, line.every_minutes!) : '',
    people ? `${people} personne${people > 1 ? 's' : ''}${shifts ? ' par créneau' : ''}` : '',
    line.place ?? '',
  ].filter(Boolean);
}

/** The line in words, as it will be saved: « Jour J, 14:00 – 18:00 », « 2 personnes »… */
export function lineSummary(line: MissionLineForm): string[] {
  const request = toMissionLineRequest(line);
  const day = line.daysBefore === null ? '' : daysBeforeLabel(line.daysBefore);
  const when = [day, missionTime(request)].filter(Boolean).join(', ');
  return [when || 'Sans horaire', ...missionDetails(request)];
}

/** Nothing was written in it: a pôle or a day may come from the line above. */
export function isBlankLine(line: MissionLineForm): boolean {
  return !(
    line.title.trim() ||
    line.start.trim() ||
    line.place.trim() ||
    line.note.trim() ||
    line.peopleNeeded
  );
}

/** The times as understood: an end needs a start, and shifts need both. */
export function timesOf(line: MissionLineForm) {
  const start = parseTime(line.start);
  const end = start === '' ? '' : parseTime(line.end);
  return { start, end, shifts: shiftsOf(start, end, line.everyMinutes) };
}

export type TimeField = 'start' | 'end';

/** What keeps the line from being saved, or empty. Nothing is said of the time that is being typed. */
export function missionLineError(line: MissionLineForm, typing?: TimeField): string {
  const { start, end, shifts } = timesOf(line);
  if (!line.title.trim()) return isBlankLine(line) ? '' : 'Donnez un titre à cette mission.';
  if ((start === null && typing !== 'start') || (end === null && typing !== 'end')) {
    return 'Heure non reconnue. Exemples : 9h, 14h30, 23:45.';
  }
  if (start && line.daysBefore === null) return 'Choisissez le jour de cette heure de début.';
  if (shifts && shifts.count > MAX_SERIES) return `Pas plus de ${MAX_SERIES} créneaux.`;
  return '';
}

function toMissionLineRequest(line: MissionLineForm): MissionTemplateLineDto {
  const { start, end, shifts } = timesOf(line);
  return new MissionTemplateLineDto({
    title: line.title,
    department_id: line.departmentId ?? undefined,
    days_before: line.daysBefore ?? undefined,
    start: start || undefined,
    end: end || undefined,
    every_minutes: (shifts && line.everyMinutes) || undefined,
    place: line.place,
    people_needed: line.peopleNeeded ?? undefined,
    note: line.note,
  });
}

/** Lines left empty are not kept. */
export function toMissionLineRequests(lines: MissionLineForm[]): MissionTemplateLineDto[] {
  return lines.filter((line) => line.title.trim()).map(toMissionLineRequest);
}
