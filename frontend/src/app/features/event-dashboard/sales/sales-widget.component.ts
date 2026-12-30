import { CurrencyPipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { ChartData } from 'chart.js';
import { ButtonModule } from 'primeng/button';
import { ChartModule } from 'primeng/chart';
import { DialogModule } from 'primeng/dialog';
import { FieldsetModule } from 'primeng/fieldset';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin } from 'rxjs';

import {
  HelloAssoClient,
  EditionResponse,
  OptionSalesResponse,
  TicketSalesResponse,
} from '../../../core/api/api-client';
import { LayoutService } from '../../../core/layout.service';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';

@Component({
  selector: 'app-sales-widget',
  imports: [
    DialogDirective,
    CurrencyPipe,
    ButtonModule,
    ChartModule,
    DialogModule,
    FieldsetModule,
    TableModule,
    TooltipModule,
    LoadStateComponent,
  ],
  templateUrl: './sales-widget.component.html',
})
export class SalesWidgetComponent {
  readonly layout = inject(LayoutService);
  private readonly client = inject(HelloAssoClient);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  readonly sales = signal<TicketSalesResponse | null>(null);
  readonly options = signal<OptionSalesResponse[]>([]);
  readonly state = new LoadState();
  readonly optionsVisible = signal(false);

  readonly legend = computed(() => {
    const sales = this.sales();
    if (!sales || !this.state.loaded()) return 'Places vendues';
    return `Places vendues ${sales.tickets_sold} / ${this.edition().attendance_limit}`;
  });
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
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.editionId();
      untracked(() => {
        this.state.reset();
        this.load();
      });
    });
  }

  load(): void {
    const editionId = this.editionId();
    const request = forkJoin({
      sales: this.client.get_ticket_sales(editionId),
      options: this.client.get_option_sales(editionId),
    });
    this.state.run(request, ({ sales, options }) => {
      this.sales.set(sales);
      this.options.set(options);
    });
  }
}
