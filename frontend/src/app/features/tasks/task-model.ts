import { TaskResponse } from '../../core/api/api-client';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { DayShortcut, longDate } from '../planning/planning-model';

export interface TaskGroup<T extends TaskResponse = TaskResponse> {
  id: 'late' | 'soon' | 'later' | 'undated';
  name: string;
  tasks: T[];
}

const GROUP_NAMES: Record<TaskGroup['id'], string> = {
  late: 'En retard',
  soon: 'Dans les 7 jours',
  later: 'Plus tard',
  undated: 'Sans échéance',
};

function plusDays(date: Date, days: number): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

/** The API dates (`YYYY-MM-DD`) sort like the days they name. */
export function groupOf(task: TaskResponse, today: Date): TaskGroup['id'] {
  if (!task.due) return 'undated';
  if (task.due < toApiDate(today)) return 'late';
  return task.due <= toApiDate(plusDays(today, 7)) ? 'soon' : 'later';
}

export function groupName(task: TaskResponse, today: Date): string {
  return GROUP_NAMES[groupOf(task, today)];
}

/** What is left to do, the most urgent first, those without a due date last. */
export function openTasks<T extends TaskResponse>(tasks: T[]): T[] {
  return tasks
    .filter((task) => !task.done_at)
    .sort((a, b) => (a.due ?? '9').localeCompare(b.due ?? '9') || a.id - b.id);
}

/** What is left to do, by urgency. Empty groups are left out. */
export function taskGroups<T extends TaskResponse>(tasks: T[], today: Date): TaskGroup<T>[] {
  const open = openTasks(tasks);
  return (Object.keys(GROUP_NAMES) as TaskGroup['id'][])
    .map((id) => ({
      id,
      name: GROUP_NAMES[id],
      tasks: open.filter((task) => groupOf(task, today) === id),
    }))
    .filter((group) => group.tasks.length);
}

/** The last one ticked first. */
export function doneTasks<T extends TaskResponse>(tasks: T[]): T[] {
  return tasks
    .filter((task) => task.done_at)
    .sort((a, b) => (b.done_at ?? '').localeCompare(a.done_at ?? ''));
}

export function dueLabel(due: string, today: Date): string {
  if (due === toApiDate(today)) return "aujourd'hui";
  if (due === toApiDate(plusDays(today, 1))) return 'demain';
  return longDate(due);
}

/** Deadlines are thought of from the day of the event. */
export function dueShortcuts(occurrenceDate: string): DayShortcut[] {
  const day = fromApiDate(occurrenceDate);
  return [
    { label: 'J-30', date: plusDays(day, -30) },
    { label: 'J-14', date: plusDays(day, -14) },
    { label: 'J-7', date: plusDays(day, -7) },
    { label: 'Veille', date: plusDays(day, -1) },
  ];
}
