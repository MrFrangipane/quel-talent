import { DatePipe } from '@angular/common';
import { Component, computed, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { ChartModule } from 'primeng/chart';
import { MessageModule } from 'primeng/message';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { SkeletonModule } from 'primeng/skeleton';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin, map, Observable, of, Subscription } from 'rxjs';

import {
  OccurrenceBalanceResponse,
  ReportingClient,
  SeasonResponse,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import {
  balanceBarChart,
  barValueLabels,
  cumulativeChart,
  dayMs,
  formatEuro,
  formatSignedEuro,
  todayMs,
} from './statistics-charts';
import { restoreScrollWhenReady } from '../../core/scroll-restoration';

/** Values kept as they were: they live in bookmarked URLs (?aggregate_mode=…). */
type Mode = 'Par occurrence' | 'Par projet' | 'Par saison';
type Sort = 'balance' | 'date';

/** One line of the comparison: an occurrence, a project or a season. */
interface StatItem {
  key: string;
  label: string;
  /** Occurrence date, first occurrence of a project, or season start: the chronological order. */
  date: string;
  earned: number;
  spent: number;
  balance: number;
  occurrenceId: number | null;
}

interface Totals {
  earned: number;
  spent: number;
  balance: number;
  /** Share of the income left after spending; null without income. */
  margin: number | null;
}

interface Kpi {
  label: string;
  hint: string;
  value: string;
  tone: 'positive' | 'negative' | null;
  delta: { direction: 'up' | 'down' | 'flat'; text: string } | null;
}

const percent = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 0 });
const signedPercent = new Intl.NumberFormat('fr-FR', {
  style: 'percent',
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});
const signedPoints = new Intl.NumberFormat('fr-FR', {
  maximumFractionDigits: 0,
  signDisplay: 'exceptZero',
});

function totalsOf(items: { earned: number; spent: number }[]): Totals {
  const earned = items.reduce((sum, item) => sum + item.earned, 0);
  const spent = items.reduce((sum, item) => sum + item.spent, 0);
  const balance = earned - spent;
  return { earned, spent, balance, margin: earned > 0 ? balance / earned : null };
}

function direction(delta: number): 'up' | 'down' | 'flat' {
  return delta > 0 ? 'up' : delta < 0 ? 'down' : 'flat';
}

@Component({
  selector: 'app-statistics',
  imports: [
    NoTouchAutofocusDirective,
    DatePipe,
    FormsModule,
    ButtonModule,
    ChartModule,
    MessageModule,
    SelectModule,
    SelectButtonModule,
    SkeletonModule,
    TableModule,
    TooltipModule,
    PageFrameComponent,
    RouterLink,
  ],
  templateUrl: './statistics.component.html',
  styleUrl: './statistics.component.scss',
})
export class StatisticsComponent implements OnInit {
  private readonly client = inject(ReportingClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private request?: Subscription;

  protected readonly formatEuro = formatEuro;
  protected readonly formatSignedEuro = formatSignedEuro;
  protected readonly barValueLabels = [barValueLabels];

  readonly modes: { label: string; value: Mode }[] = [
    { label: 'Occurrences', value: 'Par occurrence' },
    { label: 'Projets', value: 'Par projet' },
    { label: 'Saisons', value: 'Par saison' },
  ];
  readonly sorts: { label: string; value: Sort }[] = [
    { label: 'Balance', value: 'balance' },
    { label: 'Chronologique', value: 'date' },
  ];

  readonly mode = signal<Mode>('Par occurrence');
  readonly sort = signal<Sort>('balance');
  readonly seasons = signal<SeasonResponse[]>([]);
  readonly season = signal<SeasonResponse | null>(null);
  readonly loading = signal(true);
  readonly error = signal<string | null>(null);

  /** Occurrences of the selected season, and of the season before it (for the comparisons). */
  private readonly rows = signal<OccurrenceBalanceResponse[]>([]);
  private readonly previousRows = signal<OccurrenceBalanceResponse[] | null>(null);
  /** One item per season, in the "Saisons" mode. */
  private readonly seasonItems = signal<StatItem[]>([]);

  readonly previousSeason = computed(() => {
    const seasons = this.seasons();
    const index = seasons.findIndex((item) => item === this.season());
    // Seasons come newest first: the previous one is the next in the list.
    return index >= 0 ? (seasons[index + 1] ?? null) : null;
  });

  readonly seasonInProgress = computed(() => {
    const season = this.season();
    return !!season && this.inProgress(season);
  });

  readonly items = computed<StatItem[]>(() => {
    switch (this.mode()) {
      case 'Par occurrence':
        return this.rows().map((row) => ({
          key: `o${row.occurrence_id}`,
          label: row.label,
          date: row.date,
          earned: row.earned,
          spent: row.spent,
          balance: row.balance,
          occurrenceId: row.occurrence_id,
        }));
      case 'Par projet':
        return this.byProject(this.rows());
      default:
        return this.seasonItems();
    }
  });

  readonly sortedItems = computed(() => {
    const items = [...this.items()];
    return this.sort() === 'balance'
      ? items.sort((a, b) => b.balance - a.balance)
      : items.sort((a, b) => a.date.localeCompare(b.date));
  });

  readonly totals = computed(() => totalsOf(this.items()));

  /** Null in the "Saisons" mode, where the chart already compares the seasons. */
  readonly previousTotals = computed(() => {
    const rows = this.previousRows();
    return this.mode() !== 'Par saison' && rows?.length ? totalsOf(rows) : null;
  });

  readonly kpis = computed<Kpi[]>(() => {
    const totals = this.totals();
    const previous = this.previousTotals();
    const change = (now: number, before: number): Kpi['delta'] =>
      previous && before !== 0
        ? {
            direction: direction(now - before),
            text: signedPercent.format((now - before) / before),
          }
        : null;
    const margins = previous && totals.margin !== null && previous.margin !== null;
    const marginDelta = margins ? Math.round((totals.margin! - previous.margin!) * 100) : 0;
    const tone = (value: number) => (value > 0 ? 'positive' : value < 0 ? 'negative' : null);
    return [
      {
        label: 'Récolté',
        hint: 'Total des recettes',
        value: formatEuro(totals.earned),
        tone: null,
        delta: change(totals.earned, previous?.earned ?? 0),
      },
      {
        label: 'Dépensé',
        hint: 'Total des dépenses',
        value: formatEuro(totals.spent),
        tone: null,
        delta: change(totals.spent, previous?.spent ?? 0),
      },
      {
        label: 'Balance',
        hint: 'Récolté moins dépensé',
        value: formatSignedEuro(totals.balance),
        tone: tone(totals.balance),
        delta: previous
          ? {
              direction: direction(totals.balance - previous.balance),
              text: formatSignedEuro(totals.balance - previous.balance),
            }
          : null,
      },
      {
        label: 'Marge',
        hint: 'Part du récolté qui reste une fois les dépenses payées',
        value: totals.margin === null ? '—' : percent.format(totals.margin),
        tone: totals.margin === null ? null : tone(totals.margin),
        delta: margins
          ? { direction: direction(marginDelta), text: `${signedPoints.format(marginDelta)} pt` }
          : null,
      },
    ];
  });

  readonly barChart = computed(() => {
    const items = this.sortedItems();
    return balanceBarChart(
      items.map((item) => ({ ...item, openable: item.occurrenceId !== null })),
      (index, newTab) => this.openOccurrence(items[index].occurrenceId!, newTab),
    );
  });

  /** Running balance through the season; not in the "Saisons" mode. */
  readonly timeChart = computed(() => {
    const season = this.season();
    if (this.mode() === 'Par saison' || !season || !this.rows().length) return null;
    const previousSeason = this.previousSeason();
    const previousRows = this.previousRows();
    return cumulativeChart(
      { label: this.seasonLabel(season), rows: this.rows(), start: season.start_date },
      season.end_date,
      previousSeason && previousRows?.length
        ? { label: previousSeason.label, rows: previousRows, start: previousSeason.start_date }
        : null,
    );
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.request?.unsubscribe());
    // Back from an occurrence: the charts and the table arrive after the page opens.
    restoreScrollWhenReady(computed(() => !this.loading()));
  }

  ngOnInit(): void {
    this.store.load();
    const params = this.route.snapshot.queryParamMap;
    const mode = params.get('aggregate_mode') as Mode | null;
    if (mode && this.modes.some((item) => item.value === mode)) this.mode.set(mode);
    if (params.get('sort') === 'date') this.sort.set('date');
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
      error: (error) => {
        this.loading.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }

  setMode(mode: Mode): void {
    this.mode.set(mode);
    this.refresh();
  }

  setSeason(season: SeasonResponse): void {
    this.season.set(season);
    this.refresh();
  }

  setSort(sort: Sort): void {
    this.sort.set(sort);
    this.updateUrl();
  }

  refresh(): void {
    this.updateUrl();
    this.request?.unsubscribe();
    this.error.set(null);
    const season = this.season();
    if (!season) {
      this.rows.set([]);
      this.previousRows.set(null);
      this.seasonItems.set([]);
      this.loading.set(false);
      return;
    }

    this.loading.set(true);
    let request: Observable<unknown>;
    if (this.mode() === 'Par saison') {
      request = forkJoin(
        this.seasons().map((item) =>
          this.balances(item).pipe(
            map((rows): StatItem => {
              const totals = totalsOf(rows);
              return {
                key: item.start_date,
                label: this.seasonLabel(item),
                date: item.start_date,
                earned: totals.earned,
                spent: totals.spent,
                balance: totals.balance,
                occurrenceId: null,
              };
            }),
          ),
        ),
      ).pipe(map((items) => this.seasonItems.set(items)));
    } else {
      const previous = this.previousSeason();
      request = forkJoin({
        rows: this.balances(season),
        previousRows: previous ? this.balances(previous) : of(null),
      }).pipe(
        map(({ rows, previousRows }) => {
          this.rows.set(rows);
          this.previousRows.set(previousRows);
        }),
      );
    }
    this.request = request.subscribe({
      next: () => this.loading.set(false),
      error: (error) => {
        this.loading.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }

  /** A bar of the chart: in place like a link, in a new tab on Ctrl/Cmd-click. */
  openOccurrence(occurrenceId: number, newTab: boolean): void {
    const tree = this.router.createUrlTree(['/event-dashboard'], {
      queryParams: { occurrence_id: occurrenceId },
    });
    if (newTab) window.open(this.router.serializeUrl(tree), '_blank');
    else this.router.navigateByUrl(tree);
  }

  private updateUrl(): void {
    this.router.navigate([], {
      queryParams: {
        aggregate_mode: this.mode(),
        season: this.season()?.start_date.slice(0, 4),
        sort: this.sort() === 'date' ? 'date' : null,
      },
      replaceUrl: true,
    });
  }

  private inProgress(season: SeasonResponse): boolean {
    const today = todayMs();
    return dayMs(season.start_date) <= today && today <= dayMs(season.end_date);
  }

  private seasonLabel(season: SeasonResponse): string {
    return this.inProgress(season) ? `${season.label} (en cours)` : season.label;
  }

  private balances(season: SeasonResponse): Observable<OccurrenceBalanceResponse[]> {
    return this.client.get_occurrence_balances(season.start_date, season.end_date);
  }

  private byProject(rows: OccurrenceBalanceResponse[]): StatItem[] {
    const groups = new Map<number, OccurrenceBalanceResponse[]>();
    for (const row of rows) groups.set(row.event_id, [...(groups.get(row.event_id) ?? []), row]);
    return [...groups.entries()].map(([eventId, items]) => {
      const event = this.store.eventsById().get(eventId);
      const totals = totalsOf(items);
      return {
        key: `e${eventId}`,
        label: event ? `${event.emoji} ${event.name}` : `#${eventId}`,
        date: items.map((item) => item.date).sort()[0],
        earned: totals.earned,
        spent: totals.spent,
        balance: totals.balance,
        occurrenceId: null,
      };
    });
  }
}
