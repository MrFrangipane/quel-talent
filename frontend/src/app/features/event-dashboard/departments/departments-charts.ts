import { ChartData, ChartOptions } from 'chart.js';

import { cssColor, formatEuro, ICON_FONT, iconLabel } from '../../../shared/charts';
import { DepartmentRow } from './department-rows';

/** What is left to spend per pôle, red when over budget. */
export function remainingChart(rows: DepartmentRow[]): ChartData<'bar'> {
  const negative = cssColor('--p-red-400');
  const positive = cssColor('--p-green-400');
  return {
    labels: rows.map((row) => iconLabel(row.department.icon, row.name)),
    datasets: [
      {
        label: 'Reste',
        data: rows.map((row) => row.remaining),
        backgroundColor: rows.map((row) => (row.remaining < 0 ? negative : positive)),
        borderWidth: 0,
        borderRadius: 3,
        barThickness: 14,
      },
    ],
  };
}

export function remainingOptions(): ChartOptions<'bar'> {
  return {
    indexAxis: 'y',
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        titleFont: { family: ICON_FONT },
        callbacks: {
          label: (context) => `Reste : ${formatEuro(context.parsed.x ?? 0)}`,
        },
      },
    },
    scales: {
      x: {
        grid: {
          color: (context) =>
            context.tick?.value === 0
              ? cssColor('--p-text-muted-color')
              : cssColor('--p-content-border-color'),
        },
        ticks: {
          color: cssColor('--p-text-muted-color'),
          callback: (value) => formatEuro(Number(value)),
        },
      },
      y: {
        grid: { display: false },
        ticks: { color: cssColor('--p-text-color'), font: { family: ICON_FONT } },
      },
    },
  };
}

/**
 * Share of each pôle in the allocation and in the spending. Both are always positive, so a
 * doughnut reads right; the balance can be negative and stays in the bar chart.
 */
export function shareCharts(rows: DepartmentRow[]) {
  // Same pôles in the same order in both charts, so a pôle keeps its colour.
  const chart = (title: string, key: 'allocated' | 'spent') => ({
    title,
    data: {
      labels: rows.map((row) => iconLabel(row.department.icon, row.name)),
      datasets: [{ data: rows.map((row) => row[key]), borderWidth: 0 }],
    } as ChartData<'doughnut'>,
  });
  return [chart('Alloué', 'allocated'), chart('Dépensé', 'spent')];
}

export function shareOptions(): ChartOptions<'doughnut'> {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'bottom',
        labels: { color: cssColor('--p-text-color'), boxWidth: 12, font: { family: ICON_FONT } },
      },
      tooltip: {
        titleFont: { family: ICON_FONT },
        callbacks: {
          label: (context) => {
            const values = context.dataset.data as number[];
            const total = values.reduce((sum, value) => sum + value, 0);
            const share = total ? Math.round((context.parsed / total) * 100) : 0;
            return `${formatEuro(context.parsed)} (${share} %)`;
          },
        },
      },
    },
  };
}
