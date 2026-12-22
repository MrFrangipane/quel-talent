import { ChartData, ChartOptions, Plugin } from 'chart.js';

import { cssColor, formatEuro } from '../../shared/charts';
import { formatSignedEuro, zeroGrid } from './chart-format';

// Balance per item: one diverging bar chart on a shared axis, so every item compares to
// the others.

function truncate(text: string, max = 28): string {
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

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
