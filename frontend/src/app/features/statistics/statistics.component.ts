import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ChartData, ChartOptions } from 'chart.js';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { ChartModule } from 'primeng/chart';
import { DividerModule } from 'primeng/divider';
import { ProgressBarModule } from 'primeng/progressbar';
import { SelectModule } from 'primeng/select';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin, map, Observable } from 'rxjs';

import {
  OccurrenceBalanceResponse,
  ReportingClient,
  SeasonResponse,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

type Mode = 'Par occurrence' | 'Par projet' | 'Par saison';

interface BalanceCard {
  label: string;
  date: string | null;
  earned: number;
  spent: number;
  balance: number;
  occurrenceId: number | null;
  chart: ChartData<'bar'>;
}

@Component({
  selector: 'app-statistics',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CardModule,
    ChartModule,
    DividerModule,
    ProgressBarModule,
    SelectModule,
    TooltipModule,
    PageFrameComponent,
  ],
  template: `
    <app-page-frame title="Statistiques">
      <div class="flex flex-wrap gap-2 mb-2">
        <p-select
          [options]="modes"
          [ngModel]="mode()"
          (ngModelChange)="mode.set($event); refresh()"
          size="small"
        />
        <p-select
          [options]="seasons()"
          [ngModel]="season()"
          (ngModelChange)="season.set($event); refresh()"
          optionLabel="label"
          [disabled]="mode() === 'Par saison'"
          size="small"
        />
        <p-button icon="pi pi-refresh" size="small" (onClick)="refresh()" />
      </div>
      <!-- Phones: one total per line; tablet and up: one row with dividers. -->
      <div
        class="flex flex-column gap-1 mb-3 md:flex-row md:flex-wrap md:gap-3 md:align-items-center"
      >
        <span
          >Total récolté <b>{{ totalEarned() | currency: 'EUR' }}</b></span
        >
        <p-divider layout="vertical" styleClass="hidden md:flex" />
        <span
          >Total dépensé <b>{{ totalSpent() | currency: 'EUR' }}</b></span
        >
        <p-divider layout="vertical" styleClass="hidden md:flex" />
        <span [class]="totalEarned() - totalSpent() >= 0 ? 'text-green-600' : 'text-red-600'">
          Balance totale <b>{{ totalEarned() - totalSpent() | currency: 'EUR' }}</b>
        </span>
      </div>

      @if (loading()) {
        <p-progress-bar mode="indeterminate" [style]="{ height: '6px' }" />
      } @else {
        <div class="balance-grid">
          @for (card of cards(); track card.label) {
            <p-card styleClass="balance-card">
              <ng-template #header>
                <div class="flex align-items-center justify-content-between gap-2 px-3 pt-3">
                  <span class="font-semibold">{{ card.label }}</span>
                  @if (card.occurrenceId) {
                    <p-button
                      icon="pi pi-arrow-circle-right"
                      severity="secondary"
                      pTooltip="Ouvrir dans une nouvelle fenêtre"
                      ariaLabel="Ouvrir dans une nouvelle fenêtre"
                      (onClick)="openOccurrence(card.occurrenceId)"
                    />
                  }
                </div>
              </ng-template>
              @if (card.date) {
                <div class="text-sm font-italic">{{ card.date | date: 'yyyy-MM-dd' }}</div>
              }
              <div
                class="text-center"
                [class]="card.balance >= 0 ? 'text-green-600' : 'text-red-600'"
              >
                Balance <b>{{ card.balance | currency: 'EUR' }}</b>
              </div>
              <div class="flex justify-content-between gap-3">
                <p>Récolté {{ card.earned | currency: 'EUR' }}</p>
                <p>Dépensé {{ card.spent | currency: 'EUR' }}</p>
              </div>
              <p-chart type="bar" [data]="card.chart" [options]="chartOptions" />
            </p-card>
          } @empty {
            <p class="font-italic">Aucune donnée pour cette période</p>
          }
        </div>
      }
    </app-page-frame>
  `,
  styles: `
    /* Cards share the page width evenly: as many ~20rem columns as fit, one on phones. */
    .balance-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(min(100%, 20rem), 1fr));
      gap: 1rem;
    }
    :host ::ng-deep .balance-card {
      height: 100%;
    }
  `,
})
export class StatisticsComponent implements OnInit {
  private readonly client = inject(ReportingClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly messageService = inject(MessageService);
  private readonly currency = new CurrencyPipe('fr-FR');

  readonly modes: Mode[] = ['Par occurrence', 'Par projet', 'Par saison'];
  readonly mode = signal<Mode>('Par occurrence');
  readonly seasons = signal<SeasonResponse[]>([]);
  readonly season = signal<SeasonResponse | null>(null);
  readonly cards = signal<BalanceCard[]>([]);
  readonly loading = signal(false);
  readonly totalEarned = computed(() => this.cards().reduce((sum, card) => sum + card.earned, 0));
  readonly totalSpent = computed(() => this.cards().reduce((sum, card) => sum + card.spent, 0));

  readonly chartOptions: ChartOptions<'bar'> = {
    aspectRatio: 3,
    indexAxis: 'y',
    plugins: { legend: { display: false } },
  };

  ngOnInit(): void {
    this.store.load();
    const params = this.route.snapshot.queryParamMap;
    const mode = params.get('aggregate_mode') as Mode | null;
    if (mode && this.modes.includes(mode)) this.mode.set(mode);
    this.client.get_seasons().subscribe({
      next: (seasons) => {
        this.seasons.set(seasons);
        const wanted = params.get('season');
        this.season.set(
          seasons.find((season) => season.start_date.startsWith(wanted ?? '-')) ??
            seasons[0] ??
            null,
        );
        this.refresh();
      },
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }

  refresh(): void {
    const season = this.season();
    this.router.navigate([], {
      queryParams: { aggregate_mode: this.mode(), season: season?.start_date.slice(0, 4) },
      replaceUrl: true,
    });
    if (!season && this.mode() !== 'Par saison') {
      this.cards.set([]);
      return;
    }

    this.loading.set(true);
    let request: Observable<BalanceCard[]>;
    switch (this.mode()) {
      case 'Par occurrence':
        request = this.balances(season!).pipe(
          map((rows) =>
            rows.map((row) =>
              this.card(row.label, row.date, row.earned, row.spent, row.occurrence_id),
            ),
          ),
        );
        break;
      case 'Par projet':
        request = this.balances(season!).pipe(map((rows) => this.byEvent(rows)));
        break;
      default:
        request = forkJoin(
          this.seasons().map((item) =>
            this.balances(item).pipe(
              map((rows) =>
                this.card(
                  item.label,
                  null,
                  rows.reduce((sum, row) => sum + row.earned, 0),
                  rows.reduce((sum, row) => sum + row.spent, 0),
                ),
              ),
            ),
          ),
        );
    }
    request.subscribe({
      next: (cards) => {
        this.cards.set(cards);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  openOccurrence(occurrenceId: number): void {
    const url = this.router.serializeUrl(
      this.router.createUrlTree(['/event-dashboard'], {
        queryParams: { occurrence_id: occurrenceId },
      }),
    );
    window.open(url, '_blank');
  }

  private balances(season: SeasonResponse): Observable<OccurrenceBalanceResponse[]> {
    return this.client.get_occurrence_balances(season.start_date, season.end_date);
  }

  private byEvent(rows: OccurrenceBalanceResponse[]): BalanceCard[] {
    const groups = new Map<number, OccurrenceBalanceResponse[]>();
    for (const row of rows) groups.set(row.event_id, [...(groups.get(row.event_id) ?? []), row]);
    return [...groups.entries()].map(([eventId, items]) => {
      const event = this.store.eventsById().get(eventId);
      return this.card(
        event ? `${event.emoji} ${event.name}` : `#${eventId}`,
        null,
        items.reduce((sum, row) => sum + row.earned, 0),
        items.reduce((sum, row) => sum + row.spent, 0),
      );
    });
  }

  private card(
    label: string,
    date: string | null,
    earned: number,
    spent: number,
    occurrenceId: number | null = null,
  ): BalanceCard {
    const style = getComputedStyle(document.documentElement);
    return {
      label,
      date,
      earned,
      spent,
      balance: earned - spent,
      occurrenceId,
      chart: {
        labels: [''],
        datasets: [
          {
            label: `Récolté ${this.currency.transform(earned, 'EUR')}`,
            backgroundColor: style.getPropertyValue('--p-lime-400'),
            borderWidth: 0,
            data: [earned],
          },
          {
            label: `Dépensé ${this.currency.transform(spent, 'EUR')}`,
            backgroundColor: style.getPropertyValue('--p-rose-400'),
            borderWidth: 0,
            data: [spent],
          },
        ],
      },
    };
  }
}
