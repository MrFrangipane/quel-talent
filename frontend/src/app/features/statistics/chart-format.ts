import { cssColor } from '../../shared/charts';
import { LOCALE } from '../../core/utils/locale';

const DAY_MS = 24 * 60 * 60 * 1000;

const signedEuro = new Intl.NumberFormat(LOCALE, {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});

/** "+1 200 €" / "−340 €": the sign reads without relying on colour. */
export function formatSignedEuro(value: number): string {
  return signedEuro.format(value);
}

/** "2026-09-01" → UTC midnight in ms, so dates never shift with the time zone. */
export function dayMs(isoDate: string): number {
  const [year, month, day] = isoDate.slice(0, 10).split('-').map(Number);
  return Date.UTC(year, month - 1, day);
}

/** Today at UTC midnight, comparable with dayMs(). */
export function todayMs(): number {
  return Math.floor(Date.now() / DAY_MS) * DAY_MS;
}

/** Zero is the reference line of every balance chart: drawn darker than the other grid lines. */
export function zeroGrid(): { color: (context: { tick?: { value: number } }) => string } {
  const zero = cssColor('--p-text-muted-color');
  const line = cssColor('--p-content-border-color');
  return { color: (context) => (context.tick?.value === 0 ? zero : line) };
}
