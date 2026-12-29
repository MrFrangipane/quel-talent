import { CurrencyPipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { ChartData } from 'chart.js';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ChartModule } from 'primeng/chart';
import { DialogModule } from 'primeng/dialog';
import { FieldsetModule } from 'primeng/fieldset';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { TableModule } from 'primeng/table';
import { forkJoin } from 'rxjs';

import {
  HelloAssoClient,
  OccurrenceResponse,
  OptionSalesResponse,
  TicketSalesResponse,
} from '../../../core/api/api-client';
import { LayoutService } from '../../../core/layout.service';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { NoTouchAutofocusDirective } from '../../../shared/directives/no-touch-autofocus.directive';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';

@Component({
  selector: 'app-sales-widget',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    CurrencyPipe,
    ButtonModule,
    ChartModule,
    DialogModule,
    FieldsetModule,
    ProgressSpinnerModule,
    TableModule,
  ],
  templateUrl: './sales-widget.component.html',
})
export class SalesWidgetComponent {
  readonly layout = inject(LayoutService);
  private readonly client = inject(HelloAssoClient);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly sales = signal<TicketSalesResponse | null>(null);
  readonly options = signal<OptionSalesResponse[]>([]);
  readonly loading = signal(false);
  readonly optionsVisible = signal(false);

  readonly chartData = computed<ChartData>(() => {
    const sales = this.sales();
    const color = getComputedStyle(document.documentElement).getPropertyValue('--p-primary-color');
    return {
      labels: sales?.labels ?? [],
      datasets: [
        {
          label: 'Places vendues',
          data: sales?.values ?? [],
          fill: false,
          borderColor: color,
          tension: 0.2,
        },
      ],
    };
  });

  constructor() {
    effect(() => {
      const occurrenceId = this.occurrence().id;
      this.loading.set(true);
      forkJoin({
        sales: this.client.get_ticket_sales(occurrenceId),
        options: this.client.get_option_sales(occurrenceId),
      }).subscribe({
        next: ({ sales, options }) => {
          this.sales.set(sales);
          this.options.set(options);
          this.loading.set(false);
        },
        error: (error) => {
          this.loading.set(false);
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        },
      });
    });
  }
}
