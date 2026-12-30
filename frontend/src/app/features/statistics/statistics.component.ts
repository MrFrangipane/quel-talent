import { LocationStrategy } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ChartModule } from 'primeng/chart';
import { SelectModule } from 'primeng/select';
import { SelectButtonModule } from 'primeng/selectbutton';
import { forkJoin, map, Observable, of } from 'rxjs';

import { EditionBalanceResponse, ReportingClient, SeasonResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';
import { balanceBarChart, barValueLabels } from './balance-bar-chart';
import { cumulativeChart } from './cumulative-chart';
import { KpiTilesComponent } from './kpi-tiles.component';
import {
  isInProgress,
  Mode,
  editionItems,
  projectItems,
  seasonItem,
  seasonLabel,
  StatItem,
  totalsOf,
} from './statistics-model';
import { StatisticsTableComponent } from './statistics-table.component';
import { restoreScrollWhenReady } from '../../core/scroll-restoration';

type Sort = 'balance' | 'date';

@Component({
  selector: 'app-statistics',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ChartModule,
    SelectModule,
    SelectButtonModule,
    LoadStateComponent,
    PageFrameComponent,
    KpiTilesComponent,
    StatisticsTableComponent,
  ],
  templateUrl: './statistics.component.html',
  styleUrl: './statistics.component.scss',
})
export class StatisticsComponent implements OnInit {
  private readonly client = inject(ReportingClient);
  private readonly store = inject(ReferenceDataStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(LocationStrategy);

  protected readonly barValueLabels = [barValueLabels];

  readonly modes: { label: string; value: Mode }[] = [
    { label: 'Éditions', value: 'Par édition' },
    { label: 'Projets', value: 'Par projet' },
    { label: 'Saisons', value: 'Par saison' },
  ];
  readonly sorts: { label: string; value: Sort }[] = [
    { label: 'Balance', value: 'balance' },
    { label: 'Chronologique', value: 'date' },
  ];

  readonly mode = signal<Mode>('Par édition');
  readonly sort = signal<Sort>('balance');
  readonly seasons = signal<SeasonResponse[]>([]);
  readonly season = signal<SeasonResponse | null>(null);
  readonly seasonsState = new LoadState();
  readonly state = new LoadState();

  /** Editions of the selected season, and of the season before it (for the comparisons). */
  private readonly rows = signal<EditionBalanceResponse[]>([]);
  private readonly previousRows = signal<EditionBalanceResponse[] | null>(null);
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
    return !!season && isInProgress(season);
  });

  readonly items = computed<StatItem[]>(() => {
    switch (this.mode()) {
      case 'Par édition':
        return editionItems(this.rows());
      case 'Par projet':
        return projectItems(this.rows(), this.store.eventsById());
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

  readonly barChart = computed(() => {
    const items = this.sortedItems();
    return balanceBarChart(
      items.map((item) => ({ ...item, openable: item.editionId !== null })),
      (index, newTab) => this.openEdition(items[index].editionId!, newTab),
    );
  });

  /** Running balance through the season; not in the "Saisons" mode. */
  readonly timeChart = computed(() => {
    const season = this.season();
    if (this.mode() === 'Par saison' || !season || !this.rows().length) return null;
    const previousSeason = this.previousSeason();
    const previousRows = this.previousRows();
    return cumulativeChart(
      { label: seasonLabel(season), rows: this.rows(), start: season.start_date },
      season.end_date,
      previousSeason && previousRows?.length
        ? { label: previousSeason.label, rows: previousRows, start: previousSeason.start_date }
        : null,
    );
  });

  constructor() {
    // Back from an edition: the charts and the table arrive after the page opens.
    restoreScrollWhenReady(this.state.loaded);
  }

  ngOnInit(): void {
    this.store.load();
    const params = this.route.snapshot.queryParamMap;
    const mode = params.get('aggregate_mode') as Mode | null;
    if (mode && this.modes.some((item) => item.value === mode)) this.mode.set(mode);
    if (params.get('sort') === 'date') this.sort.set('date');
    this.load();
  }

  /** Also what « Réessayer » does. */
  load(): void {
    if (this.seasonsState.loaded()) return this.refresh();
    this.seasonsState.run(this.client.get_seasons(), (seasons) => {
      this.seasons.set(seasons);
      const wanted = this.route.snapshot.queryParamMap.get('season');
      this.season.set(
        seasons.find((season) => season.start_date.startsWith(wanted ?? '-')) ?? seasons[0] ?? null,
      );
      this.refresh();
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
    // The figures of another season or grouping would be under the wrong title.
    this.state.reset();
    this.state.run(this.figures(), () => {});
  }

  private figures(): Observable<unknown> {
    const season = this.season();
    if (!season) return of(null);
    if (this.mode() === 'Par saison') {
      return forkJoin(
        this.seasons().map((item) =>
          this.balances(item).pipe(map((rows) => seasonItem(item, rows))),
        ),
      ).pipe(map((items) => this.seasonItems.set(items)));
    }
    const previous = this.previousSeason();
    return forkJoin({
      rows: this.balances(season),
      previousRows: previous ? this.balances(previous) : of(null),
    }).pipe(
      map(({ rows, previousRows }) => {
        this.rows.set(rows);
        this.previousRows.set(previousRows);
      }),
    );
  }

  /** A bar of the chart: in place like a link, in a new tab on Ctrl/Cmd-click. */
  openEdition(editionId: number, newTab: boolean): void {
    const tree = this.router.createUrlTree(['/event-dashboard'], {
      queryParams: { edition_id: editionId },
    });
    if (newTab) {
      const url = this.location.prepareExternalUrl(this.router.serializeUrl(tree));
      window.open(url, '_blank');
    } else this.router.navigateByUrl(tree);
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

  private balances(season: SeasonResponse): Observable<EditionBalanceResponse[]> {
    return this.client.get_edition_balances(season.start_date, season.end_date);
  }
}
