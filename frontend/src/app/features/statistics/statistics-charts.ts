import { ChartData, ChartOptions, Plugin } from 'chart.js';

const DAY_MS = 24 * 60 * 60 * 1000;

const euro = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
});
const signedEuro = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});
const monthShort = new Intl.DateTimeFormat('fr-FR', { month: 'short', timeZone: 'UTC' });
const dayLong = new Intl.DateTimeFormat('fr-FR', { dateStyle: 'medium', timeZone: 'UTC' });

export function formatEuro(value: number): string {
  return euro.format(value);
}

/** "+1 200 €" / "−340 €": the sign reads without relying on colour. */
export function formatSignedEuro(value: number): string {
  return signedEuro.format(value);
}

export function cssColor(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** "2026-09-01" → UTC midnight in ms, so dates never shift with the time zone. */
export function dayMs(isoDate: string): number {
  const [year, month, day] = isoDate.slice(0, 10).split('-').map(Number);
  return Date.UTC(year, month - 1, day);
}

function withAlpha(color: string, alpha: number): string {
  if (!/^#[0-9a-f]{6}$/i.test(color)) return color;
  return (
    color +
    Math.round(alpha * 255)
      .toString(16)
      .padStart(2, '0')
  );
}

/** Zero is the reference line of every balance chart: drawn darker than the other grid lines. */
function zeroGrid(): { color: (context: { tick?: { value: number } }) => string } {
  const zero = cssColor('--p-text-muted-color');
  const line = cssColor('--p-content-border-color');
  return { color: (context) => (context.tick?.value === 0 ? zero : line) };
}

function truncate(text: string, max = 28): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

// ---------------------------------------------------------------------------------------------
// Balance per item: one diverging bar chart on a shared axis, so every item compares to the others.

export interface BarItem {
  label: string;
  earned: number;
  spent: number;
  balance: number;
  /** Set when a click on the bar opens something (an occurrence's dashboard). */
  openable: boolean;
}

/** Writes each bar's signed value just past its end (no extra chart.js plugin needed). */
export const barValueLabels: Plugin<'bar'> = {
  id: 'barValueLabels',
  afterDatasetsDraw(chart) {
    const { ctx } = chart;
    const values = chart.data.datasets[0]?.data as number[] | undefined;
    if (!values) return;
    ctx.save();
    ctx.font = `600 12px ${getComputedStyle(chart.canvas).fontFamily}`;
    ctx.fillStyle = cssColor('--p-text-color');
    ctx.textBaseline = 'middle';
    chart.getDatasetMeta(0).data.forEach((bar, index) => {
      const value = values[index];
      const { x, y } = bar.getProps(['x', 'y'], true);
      ctx.textAlign = value < 0 ? 'right' : 'left';
      ctx.fillText(formatSignedEuro(value), x + (value < 0 ? -6 : 6), y);
    });
    ctx.restore();
  },
};

export function balanceBarChart(
  items: BarItem[],
  /** newTab: Ctrl/Cmd-click, as on a link. */
  onOpen: (index: number, newTab: boolean) => void,
): { data: ChartData<'bar'>; options: ChartOptions<'bar'>; height: string } {
  const positive = cssColor('--p-green-400');
  const negative = cssColor('--p-red-400');
  const data: ChartData<'bar'> = {
    labels: items.map((item) => item.label),
    datasets: [
      {
        label: 'Balance',
        data: items.map((item) => item.balance),
        backgroundColor: items.map((item) => (item.balance < 0 ? negative : positive)),
        borderWidth: 0,
        borderRadius: 4,
        barThickness: 14,
      },
    ],
  };
  const options: ChartOptions<'bar'> = {
    indexAxis: 'y',
    responsive: true,
    maintainAspectRatio: false,
    onClick: (event, elements) => {
      const index = elements[0]?.index;
      const native = event.native as MouseEvent | null;
      if (index !== undefined && items[index]?.openable) {
        onOpen(index, !!native && (native.ctrlKey || native.metaKey));
      }
    },
    onHover: (event, elements) => {
      const target = event.native?.target as HTMLElement | undefined;
      if (target) {
        target.style.cursor = items[elements[0]?.index ?? -1]?.openable ? 'pointer' : 'default';
      }
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          title: (contexts) => items[contexts[0].dataIndex]?.label ?? '',
          label: (context) => {
            const item = items[context.dataIndex];
            return [
              `Récolté : ${formatEuro(item.earned)}`,
              `Dépensé : ${formatEuro(item.spent)}`,
              `Balance : ${formatSignedEuro(item.balance)}`,
            ];
          },
          footer: (contexts) =>
            items[contexts[0].dataIndex]?.openable
              ? 'Cliquer pour ouvrir (Ctrl+clic : nouvel onglet)'
              : '',
        },
      },
    },
    scales: {
      x: {
        // Room for the value labels written past the bar ends, on both sides.
        grace: '20%',
        grid: zeroGrid(),
        ticks: {
          color: cssColor('--p-text-muted-color'),
          callback: (value) => formatEuro(Number(value)),
        },
      },
      y: {
        grid: { display: false },
        ticks: {
          color: cssColor('--p-text-color'),
          callback: (value) => truncate(items[Number(value)]?.label ?? ''),
        },
      },
    },
  };
  return { data, options, height: `${Math.max(items.length, 1) * 1.75 + 3}rem` };
}

// ---------------------------------------------------------------------------------------------
// Cumulative balance over a season: one step per occurrence, the previous season dashed behind.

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

/** Running total from the season start; occurrences on one day add up in a single step. */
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

/** Today at UTC midnight, comparable with dayMs(). */
export function todayMs(): number {
  return Math.floor(Date.now() / DAY_MS) * DAY_MS;
}
