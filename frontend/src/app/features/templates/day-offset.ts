import { fromApiDate } from '../../core/utils/dates';

/** « J-7 », the way deadlines are talked about. Negative: after the event. */
export function daysBeforeLabel(days: number): string {
  if (days === 1) return 'Veille';
  if (days === 0) return 'Jour J';
  if (days === -1) return 'Lendemain';
  return days > 0 ? `J-${days}` : `J+${-days}`;
}

/** `none` is what the field shows without a day, and the choice that takes it off. */
export function daysBeforeOptions(none: string, choices: number[]) {
  return [
    { value: null, label: none },
    ...choices.map((value) => ({ value, label: daysBeforeLabel(value) })),
  ];
}

/** The day it falls on for this edition. */
export function dayFor(occurrenceDate: string, daysBefore: number): Date {
  const day = fromApiDate(occurrenceDate);
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() - daysBefore);
}
