/** `Date` (local) → `YYYY-MM-DD`, the API date format. */
export function toApiDate(date: Date): string {
  const month = `${date.getMonth() + 1}`.padStart(2, '0');
  const day = `${date.getDate()}`.padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
}

/** `YYYY-MM-DD` (or ISO datetime) → local `Date` at midnight for date-only values. */
export function fromApiDate(value: string): Date {
  const [year, month, day] = value.slice(0, 10).split('-').map(Number);
  return new Date(year, month - 1, day);
}

/** The API's datetimes are UTC without an offset: read them as UTC, not as local time. */
export function fromApiDateTime(value: string | null | undefined): Date | null {
  if (!value) return null;
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`);
}
