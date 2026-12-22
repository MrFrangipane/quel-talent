import { Component, computed, input, signal } from '@angular/core';
import { ChartModule } from 'primeng/chart';

import { DepartmentRow } from './department-rows';
import { remainingChart, remainingOptions, shareCharts, shareOptions } from './departments-charts';

/** Two collapsible charts: each pôle's share of the budget, then what each has left. */
@Component({
  selector: 'app-departments-charts',
  imports: [ChartModule],
  templateUrl: './departments-charts.component.html',
  styleUrl: './departments-charts.component.scss',
})
export class DepartmentsChartsComponent {
  /** The pôles with a budget or a movement; the charts leave the idle ones out. */
  readonly rows = input.required<DepartmentRow[]>();

  /** Most over budget first. */
  private readonly sortedRows = computed(() =>
    [...this.rows()].sort((a, b) => a.remaining - b.remaining),
  );

  readonly shareOpen = signal(false);
  readonly shareCharts = computed(() => shareCharts(this.sortedRows()));
  readonly shareOptions = shareOptions();

  readonly overviewOpen = signal(false);
  readonly overBudgetCount = computed(() => this.rows().filter((row) => row.remaining < 0).length);
  readonly barData = computed(() => remainingChart(this.sortedRows()));
  readonly barOptions = remainingOptions();
  readonly barHeight = computed(() => `${Math.max(this.rows().length, 1) * 1.6 + 2}rem`);
}
