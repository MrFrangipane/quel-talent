import { EditionBalanceResponse, SeasonResponse } from '../../core/api/api-client';
import { dayMs, todayMs } from './chart-format';

/** Values kept as they were: they live in bookmarked URLs (?aggregate_mode=…). */
export type Mode = 'Par édition' | 'Par projet' | 'Par saison';

/** One line of the comparison: an edition, a project or a season. */
export interface StatItem {
  key: string;
  label: string;
  /** Edition date, first edition of a project, or season start: the chronological order. */
  date: string;
  earned: number;
  spent: number;
  balance: number;
  editionId: number | null;
}

export interface Totals {
  earned: number;
  spent: number;
  balance: number;
  /** Share of the income left after spending; null without income. */
  margin: number | null;
}

export function totalsOf(items: { earned: number; spent: number }[]): Totals {
  const earned = items.reduce((sum, item) => sum + item.earned, 0);
  const spent = items.reduce((sum, item) => sum + item.spent, 0);
  const balance = earned - spent;
  return { earned, spent, balance, margin: earned > 0 ? balance / earned : null };
}

export function editionItems(rows: EditionBalanceResponse[]): StatItem[] {
  return rows.map((row) => ({
    key: `o${row.edition_id}`,
    label: row.label,
    date: row.date,
    earned: row.earned,
    spent: row.spent,
    balance: row.balance,
    editionId: row.edition_id,
  }));
}

export function projectItems(
  rows: EditionBalanceResponse[],
  events: ReadonlyMap<number, { emoji: string; name: string }>,
): StatItem[] {
  const groups = new Map<number, EditionBalanceResponse[]>();
  for (const row of rows) groups.set(row.event_id, [...(groups.get(row.event_id) ?? []), row]);
  return [...groups.entries()].map(([eventId, items]) => {
    const event = events.get(eventId);
    const totals = totalsOf(items);
    return {
      key: `e${eventId}`,
      label: event ? `${event.emoji} ${event.name}` : `#${eventId}`,
      date: items.map((item) => item.date).sort()[0],
      earned: totals.earned,
      spent: totals.spent,
      balance: totals.balance,
      editionId: null,
    };
  });
}

export function seasonItem(season: SeasonResponse, rows: EditionBalanceResponse[]): StatItem {
  const { earned, spent, balance } = totalsOf(rows);
  return {
    key: season.start_date,
    label: seasonLabel(season),
    date: season.start_date,
    earned,
    spent,
    balance,
    editionId: null,
  };
}

export function isInProgress(season: SeasonResponse): boolean {
  const today = todayMs();
  return dayMs(season.start_date) <= today && today <= dayMs(season.end_date);
}

export function seasonLabel(season: SeasonResponse): string {
  return isInProgress(season) ? `${season.label} (en cours)` : season.label;
}
