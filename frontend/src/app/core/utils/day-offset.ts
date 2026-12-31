import { fromApiDate } from './dates';

/** « J-7 », the way deadlines are talked about. Negative: after the event. */
export function daysBeforeLabel(days: number): string {
  if (days === 1) return 'Veille';
  if (days === 0) return 'Jour J';
  if (days === -1) return 'Lendemain';
  return days > 0 ? `J-${days}` : `J+${-days}`;
}

/** The usual days to finish something by, then those a mission is on. Any other can be typed. */
export const DUE_SHORTCUTS = [60, 30, 14, 7, 3, 1, 0, -1, -7, -30];
export const MISSION_DAY_SHORTCUTS = [3, 2, 1, 0, -1, -2, -3];

/** The furthest day from the event that a prepared list takes. */
export const MAX_DAY_OFFSET = 365;

export type DayDirection = 'before' | 'after';

/** « 20 » before is 20, after is -20; null when it is not a number of days. */
export function parseDayOffset(
  typed: string,
  direction: DayDirection,
  max = MAX_DAY_OFFSET,
): number | null {
  const text = typed.trim();
  if (!/^\d+$/.test(text)) return null;
  const days = Number(text);
  if (days > max) return null;
  return direction === 'after' && days ? -days : days; // never -0
}

/** One row before the event, one around it, one after. Empty rows are left out. */
export function shortcutRows(shortcuts: number[]): { name: string; days: number[] }[] {
  return [
    { name: "Avant l'évènement", days: shortcuts.filter((days) => days > 1) },
    { name: "Autour de l'évènement", days: shortcuts.filter((days) => Math.abs(days) <= 1) },
    { name: "Après l'évènement", days: shortcuts.filter((days) => days < -1) },
  ].filter((row) => row.days.length);
}

/** The day it falls on for this edition. */
export function dayFor(editionDate: string, daysBefore: number): Date {
  return dayAt(fromApiDate(editionDate), daysBefore);
}

export function dayAt(eventDay: Date, daysBefore: number): Date {
  return new Date(eventDay.getFullYear(), eventDay.getMonth(), eventDay.getDate() - daysBefore);
}

/** The opposite of `dayAt`. */
export function daysBeforeOf(eventDay: Date, day: Date): number {
  // Rounded: a day is 23 or 25 hours long when the clocks change.
  return Math.round((eventDay.getTime() - day.getTime()) / 86_400_000) || 0; // never -0
}
