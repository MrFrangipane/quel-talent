import { ChartData, ChartOptions } from 'chart.js';

import { cssColor, formatEuro } from '../../shared/charts';
import { dayMs, formatSignedEuro, zeroGrid } from './chart-format';
import { LOCALE } from '../../core/utils/locale';

// Cumulative balance over a season: one step per edition, the previous season dashed behind.

const monthShort = new Intl.DateTimeFormat(LOCALE, { month: 'short', timeZone: 'UTC' });
const dayLong = new Intl.DateTimeFormat(LOCALE, { dateStyle: 'medium', timeZone: 'UTC' });

function withAlpha(color: string, alpha: number): string {
  if (!/^#[0-9a-f]{6}$/i.test(color)) return color;
  return (
    color +
    Math.round(alpha * 255)
      .toString(16)
      .padStart(2, '0')
  );
}

export interface TimeRow {
  date: string;
  label: string;
  balance: number;
}

interface TimePoint {
  x: number;
  y: number;
  date: string;
  label: string;
  balance: number;
}

export interface TimeSeries {
  label: string;
  rows: TimeRow[];
  /** First day of the series' season. */
  start: string;
}

/** Running total from the season start; editions on one day add up in a single step. */
function cumulate(series: TimeSeries, shiftMs: number): TimePoint[] {
  const rows = [...series.rows].sort((a, b) => a.date.localeCompare(b.date));
  const points: TimePoint[] = [
    { x: dayMs(series.start) + shiftMs, y: 0, date: series.start, label: '', balance: 0 },
  ];
  let total = 0;
  for (const row of rows) {
    total += row.balance;
    const x = dayMs(row.date) + shiftMs;
    const last = points[points.length - 1];
    if (last.x === x && last.label) {
      points[points.length - 1] = {
        ...last,
        y: total,
        label: `${last.label}, ${row.label}`,
        balance: last.balance + row.balance,
      };
    } else {
      points.push({ x, y: total, date: row.date, label: row.label, balance: row.balance });
    }
  }
  return points;
}

/** The first of each month inside the season, for the time axis ticks. */
function monthStarts(startMs: number, endMs: number): number[] {
  const start = new Date(startMs);
  const ticks: number[] = [];
  let year = start.getUTCFullYear();
  let month = start.getUTCMonth() + (start.getUTCDate() === 1 ? 0 : 1);
  for (let tick = Date.UTC(year, month, 1); tick <= endMs; tick = Date.UTC(year, month, 1)) {
    ticks.push(tick);
    month += 1;
    if (month === 12) {
      month = 0;
      year += 1;
    }
  }
  return ticks;
}

export function cumulativeChart(
  current: TimeSeries,
  end: string,
  previous: TimeSeries | null,
): { data: ChartData<'line'>; options: ChartOptions<'line'> } {
  const startMs = dayMs(current.start);
  const endMs = dayMs(end);
  const primary = cssColor('--p-primary-color');
  const muted = cssColor('--p-text-muted-color');

  const datasets: ChartData<'line', TimePoint[]>['datasets'] = [
    {
      label: current.label,
      data: cumulate(current, 0),
      stepped: true,
      borderColor: primary,
      backgroundColor: primary,
      borderWidth: 2,
      pointRadius: (context) => (context.dataIndex === 0 ? 0 : 4),
      pointHoverRadius: 6,
      fill: {
        target: 'origin',
        above: withAlpha(cssColor('--p-green-400'), 0.15),
        below: withAlpha(cssColor('--p-red-400'), 0.15),
      },
    },
  ];
  if (previous) {
    // Laid over the current season: the same day of the season lines up on the x axis.
    datasets.push({
      label: previous.label,
      data: cumulate(previous, startMs - dayMs(previous.start)),
      stepped: true,
      borderColor: muted,
      backgroundColor: muted,
      borderWidth: 2,
      borderDash: [4, 4],
      pointRadius: 0,
      pointHoverRadius: 5,
      fill: false,
    });
  }

  const options: ChartOptions<'line'> = {
    responsive: true,
    maintainAspectRatio: false,
    parsing: false,
    interaction: { mode: 'nearest', axis: 'x', intersect: false },
    plugins: {
      legend: {
        display: datasets.length > 1,
        position: 'bottom',
        labels: { color: cssColor('--p-text-color'), boxWidth: 12, boxHeight: 2 },
      },
      tooltip: {
        callbacks: {
          title: (contexts) => {
            const point = contexts[0].raw as TimePoint;
            return `${contexts[0].dataset.label} · ${dayLong.format(new Date(dayMs(point.date)))}`;
          },
          label: (context) => {
            const point = context.raw as TimePoint;
            if (!point.label) return 'Début de saison';
            return [
              `${point.label} : ${formatSignedEuro(point.balance)}`,
              `Cumul : ${formatSignedEuro(point.y)}`,
            ];
          },
        },
      },
    },
    scales: {
      x: {
        type: 'linear',
        min: startMs,
        max: endMs,
        afterBuildTicks: (axis) => {
          axis.ticks = monthStarts(startMs, endMs).map((value) => ({ value }));
        },
        grid: { color: cssColor('--p-content-border-color') },
        ticks: {
          color: muted,
          autoSkip: true,
          maxRotation: 0,
          callback: (value) => monthShort.format(new Date(Number(value))),
        },
      },
      y: {
        grace: '10%',
        grid: zeroGrid(),
        ticks: { color: muted, callback: (value) => formatEuro(Number(value)) },
      },
    },
  };
  return { data: { datasets } as unknown as ChartData<'line'>, options };
}
