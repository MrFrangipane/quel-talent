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
  template: `
    <p-fieldset
      [legend]="
        'Places vendues ' + (sales()?.tickets_sold ?? 0) + ' / ' + occurrence().attendance_limit
      "
    >
      @if (loading()) {
        <div class="flex justify-content-center"><p-progress-spinner /></div>
      } @else if (sales(); as sales) {
        @if (!occurrence().helloasso_slugs.length) {
          <p class="font-italic">Aucun évènement HelloAsso associé (onglet HelloAsso).</p>
        }
        <p class="my-1">Total {{ sales.total_amount | currency: 'EUR' }}</p>
        <p class="my-1">dont {{ sales.total_patron | currency: 'EUR' }} de mécénat</p>
        <div class="flex gap-2 align-items-center">
          <p class="my-1">
            dont {{ sales.total_options | currency: 'EUR' }} d'options supplémentaires
          </p>
          <p-button
            icon="pi pi-search"
            size="small"
            severity="secondary"
            (onClick)="optionsVisible.set(true)"
          />
        </div>
        <p-chart
          type="line"
          [data]="chartData()"
          [height]="layout.isMobile() ? '15rem' : '30rem'"
        />
      }
    </p-fieldset>

    <p-dialog
      header="Options supplémentaires"
      [modal]="true"
      [draggable]="false"
      [visible]="optionsVisible()"
      (visibleChange)="optionsVisible.set($event)"
      appBackCloses
      styleClass="phone-fullscreen"
    >
      <p-table [value]="options()">
        <ng-template #header>
          <tr>
            <th>Option</th>
            <th>Vendu</th>
            <th>Prix unitaire</th>
          </tr>
        </ng-template>
        <ng-template #body let-option>
          <tr>
            <td>{{ option.title }}</td>
            <td>{{ option.count }}</td>
            <td>{{ option.price | currency: 'EUR' }}</td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="3" class="font-italic">Aucune option</td>
          </tr>
        </ng-template>
      </p-table>
    </p-dialog>
  `,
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
