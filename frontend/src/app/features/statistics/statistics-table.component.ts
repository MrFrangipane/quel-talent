import { DatePipe } from '@angular/common';
import { Component, computed, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TableModule } from 'primeng/table';

import { formatEuro } from '../../shared/charts';
import { formatSignedEuro } from './chart-format';
import { Mode, StatItem, totalsOf } from './statistics-model';

/** Exact figures behind the charts, one line per item, with their total. */
@Component({
  selector: 'app-statistics-table',
  imports: [DatePipe, RouterLink, TableModule],
  templateUrl: './statistics-table.component.html',
  styleUrl: './statistics-table.component.scss',
})
export class StatisticsTableComponent {
  readonly items = input.required<StatItem[]>();
  readonly mode = input.required<Mode>();
  readonly totals = computed(() => totalsOf(this.items()));

  protected readonly formatEuro = formatEuro;
  protected readonly formatSignedEuro = formatSignedEuro;
}
