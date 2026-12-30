import { formatEuro } from '../../shared/charts';
import { formatSignedEuro } from './chart-format';
import { Totals } from './statistics-model';
import { LOCALE } from '../../core/utils/locale';

export interface Kpi {
  label: string;
  hint: string;
  value: string;
  tone: 'positive' | 'negative' | null;
  delta: { direction: 'up' | 'down' | 'flat'; text: string } | null;
}

const percent = new Intl.NumberFormat(LOCALE, { style: 'percent', maximumFractionDigits: 0 });
const signedPercent = new Intl.NumberFormat(LOCALE, {
  style: 'percent',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});
const signedPoints = new Intl.NumberFormat(LOCALE, {
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});

function direction(delta: number): 'up' | 'down' | 'flat' {
  return delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat';
}

/** The four headline figures, compared with the season before when there is one. */
export function buildKpis(totals: Totals, previous: Totals | null): Kpi[] {
  const change = (now: number, before: number): Kpi['delta'] =>
    previous && before !== 0
      ? {
          direction: direction(now - before),
          text: signedPercent.format((now - before) / before),
        }
      : null;
  const margins = previous && totals.margin !== null && previous.margin !== null;
  const marginDelta = margins ? Math.round((totals.margin! - previous.margin!) * 100) : 0;
  const tone = (value: number) => (value > 0 ? 'positive' : value < 0 ? 'negative' : null);
  return [
    {
      label: 'Récolté',
      hint: 'Total des recettes',
      value: formatEuro(totals.earned),
      tone: null,
      delta: change(totals.earned, previous?.earned ?? 0),
    },
    {
      label: 'Dépensé',
      hint: 'Total des dépenses',
      value: formatEuro(totals.spent),
      tone: null,
      delta: change(totals.spent, previous?.spent ?? 0),
    },
    {
      label: 'Balance',
      hint: 'Récolté moins dépensé',
      value: formatSignedEuro(totals.balance),
      tone: tone(totals.balance),
      delta: previous
        ? {
            direction: direction(totals.balance - previous.balance),
            text: formatSignedEuro(totals.balance - previous.balance),
          }
        : null,
    },
    {
      label: 'Marge',
      hint: 'Part du récolté qui reste une fois les dépenses payées',
      value: totals.margin === null ? '—' : percent.format(totals.margin),
      tone: totals.margin === null ? null : tone(totals.margin),
      delta: margins
        ? { direction: direction(marginDelta), text: `${signedPoints.format(marginDelta)} pt` }
        : null,
    },
  ];
}
