import { CurrencyPipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { ChartData, ChartOptions } from 'chart.js';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { ChartModule } from 'primeng/chart';
import { ProgressSpinnerModule } from 'primeng/progressspinner';

import {
  OccurrenceBudgetResponse,
  OccurrenceResponse,
  ReportingClient,
} from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { LayoutService } from '../../../core/layout.service';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadFile } from '../../../core/utils/files';

function cssColor(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name);
}

@Component({
  selector: 'app-budget-widget',
  imports: [ButtonModule, CardModule, ChartModule, ProgressSpinnerModule],
  template: `
    @if (authService.isAccountant()) {
      <div class="flex justify-content-end mb-2">
        <p-button
          label="Exporter (.csv)"
          icon="pi pi-download"
          size="small"
          severity="secondary"
          (onClick)="exportCsv()"
        />
      </div>
    }
    @if (!budget()) {
      <div class="flex justify-content-center"><p-progress-spinner /></div>
    } @else {
      <div class="grid">
        <div class="col-12 md:col-6">
          <p-card header="Budget global">
            <div style="height: 30rem">
              <p-chart type="bar" [data]="globalData()" [options]="barOptions" height="30rem" />
            </div>
          </p-card>
        </div>
        <div class="col-12 md:col-6">
          <p-card header="Alloué par pôle">
            <div style="height: 30rem">
              <p-chart
                type="doughnut"
                [data]="allocatedData()"
                [options]="doughnutOptions"
                height="30rem"
              />
            </div>
          </p-card>
        </div>
        <div class="col-12 md:col-6">
          <p-card header="Balance par pôle">
            <div style="height: 30rem">
              <p-chart
                type="doughnut"
                [data]="balanceData()"
                [options]="doughnutOptions"
                height="30rem"
              />
            </div>
          </p-card>
        </div>
        <div class="col-12 md:col-6">
          <p-card header="Budget par pôle">
            <div style="height: 50rem">
              <p-chart
                type="bar"
                [data]="perDepartmentData()"
                [options]="departmentOptions()"
                height="50rem"
              />
            </div>
          </p-card>
        </div>
      </div>
    }
  `,
})
export class BudgetWidgetComponent {
  readonly authService = inject(AuthService);
  private readonly layout = inject(LayoutService);
  private readonly client = inject(ReportingClient);
  private readonly messageService = inject(MessageService);
  private readonly currency = new CurrencyPipe('fr-FR');

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly budget = signal<OccurrenceBudgetResponse | null>(null);

  readonly barOptions: ChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: true, labels: { color: cssColor('--p-text-color') } } },
  };
  readonly doughnutOptions: ChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { labels: { color: cssColor('--p-text-color') } } },
  };
  readonly departmentOptions = computed<ChartOptions>(() => ({
    ...this.barOptions,
    indexAxis: this.layout.isMobile() ? 'y' : 'x',
  }));

  readonly globalData = computed<ChartData>(() => {
    const budget = this.budget()!;
    const bar = (label: string, value: number, color: string) => ({
      label: `${label} ${this.currency.transform(value, 'EUR')}`,
      backgroundColor: cssColor(color),
      borderWidth: 0,
      data: [value],
    });
    return {
      labels: [''],
      datasets: [
        bar('Alloué', budget.allocated, '--p-stone-400'),
        bar('Récolté', budget.earned, '--p-lime-400'),
        bar('Dépensé', budget.spent, '--p-rose-400'),
        bar('Balance', budget.balance, '--p-sky-400'),
      ],
    };
  });
  readonly allocatedData = computed<ChartData>(() => ({
    labels: this.budget()!.departments.map((item) => item.name),
    datasets: [{ data: this.budget()!.departments.map((item) => item.allocated) }],
  }));
  readonly balanceData = computed<ChartData>(() => ({
    labels: this.budget()!.departments.map((item) => item.name),
    datasets: [{ data: this.budget()!.departments.map((item) => item.balance) }],
  }));
  readonly perDepartmentData = computed<ChartData>(() => {
    const departments = this.budget()!.departments;
    return {
      labels: departments.map((item) => item.name),
      datasets: [
        {
          label: 'Alloué',
          backgroundColor: cssColor('--p-stone-400'),
          borderWidth: 0,
          data: departments.map((item) => item.allocated),
        },
        {
          label: 'Balance',
          backgroundColor: cssColor('--p-sky-400'),
          borderWidth: 0,
          data: departments.map((item) => item.balance),
        },
        {
          label: 'Balance /Alloué',
          backgroundColor: cssColor('--p-lime-400'),
          borderWidth: 0,
          data: departments.map((item) => item.allocated_balance),
        },
      ],
    };
  });

  constructor() {
    effect(() => {
      const occurrenceId = this.occurrence().id;
      this.budget.set(null);
      this.client.get_occurrence_budget(occurrenceId).subscribe({
        next: (budget) => this.budget.set(budget),
        error: (error) =>
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
      });
    });
  }

  exportCsv(): void {
    this.client
      .export_occurrence_budget_csv(this.occurrence().id)
      .subscribe((file) => downloadFile(file, `budget-${this.occurrence().name}.csv`));
  }
}
