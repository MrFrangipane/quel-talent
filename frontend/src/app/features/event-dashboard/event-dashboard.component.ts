import {
  afterRenderEffect,
  DestroyRef,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  input,
  OnInit,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import { AuthService } from '../../core/auth/auth.service';
import { CurrentEditionStore } from '../../core/current-edition.store';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { WIDGETS } from './dashboard-widgets';
import { ContentWidgetComponent } from '../content/content-widget.component';
import { DepartmentsWidgetComponent } from './departments/departments-widget.component';
import { MailingWidgetComponent } from '../mailing/mailing-widget.component';
import { MoodboardWidgetComponent } from '../moodboard/moodboard-widget.component';
import { PeopleWidgetComponent } from '../people/people-widget.component';
import { PlanningWidgetComponent } from '../planning/planning-widget.component';
import { TasksWidgetComponent } from '../tasks/tasks-widget.component';
import { HelloAssoWidgetComponent } from './helloasso/helloasso-widget.component';
import { SalesWidgetComponent } from './sales/sales-widget.component';
import { SurveysWidgetComponent } from './surveys/surveys-widget.component';

@Component({
  selector: 'app-event-dashboard',
  imports: [
    TooltipModule,
    ButtonModule,
    LoadStateComponent,
    PageFrameComponent,
    ContentWidgetComponent,
    DepartmentsWidgetComponent,
    HelloAssoWidgetComponent,
    MailingWidgetComponent,
    MoodboardWidgetComponent,
    PeopleWidgetComponent,
    PlanningWidgetComponent,
    SalesWidgetComponent,
    SurveysWidgetComponent,
    TasksWidgetComponent,
  ],
  templateUrl: './event-dashboard.component.html',
  styles: `
    .widget-nav {
      display: flex;
      gap: 0.5rem;
      overflow-x: auto;
      scrollbar-width: none;
      flex-shrink: 0;
    }
    @media (min-width: 1024px) {
      .widget-nav {
        flex-direction: column;
        overflow-x: visible;
      }
    }
  `,
})
export class EventDashboardComponent implements OnInit {
  readonly layout = inject(LayoutService);
  readonly current = inject(CurrentEditionStore);
  readonly store = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly widgetNav = viewChild<ElementRef<HTMLElement>>('widgetNav');

  /** Query parameter: the template of the email being prepared in Personnes. */
  readonly template = input<string>();
  readonly templateId = computed(() => Number(this.template()) || null);

  readonly edition = this.current.edition;
  readonly sidebarOpen = signal(true);
  readonly widgets = computed(() =>
    WIDGETS.filter((widget) => this.authService.can(widget.permission)),
  );
  readonly widgetId = signal('departments');

  constructor() {
    // Keep the URL in sync so the page can be shared / reopened. The raw id is used so a
    // link's edition survives until the reference data has loaded. Another edition is no new entry
    // in the history: Back changes the tab and keeps the edition.
    effect(() => {
      const editionId = this.current.editionId();
      const widget = this.widgetId();
      this.router.navigate([], {
        queryParams: {
          edition_id: editionId,
          dashboard_widget: widget,
          template: widget === 'people' ? untracked(this.templateId) : null,
        },
        replaceUrl: true,
      });
    });
    // Phones and tablets: keep the active tab visible in the scrolling row.
    afterRenderEffect(() => {
      const id = this.widgetId();
      this.widgetNav()
        ?.nativeElement.querySelector(`[data-widget-id="${id}"]`)
        ?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    });
  }

  ngOnInit(): void {
    this.store.load();
    const params = this.route.snapshot.queryParamMap;
    // A link to a given edition (statistics, shared URL) becomes the current one.
    const editionId = Number(params.get('edition_id'));
    if (editionId) this.current.selectEditionById(editionId);
    if (!this.showWidget(params.get('dashboard_widget')) && this.widgets().length) {
      this.widgetId.set(this.widgets()[0].id);
    }
    // The address says which widget is shown: a tab, a link from inside the page (Envois › Nouvel
    // envoi opens Personnes) and Back all go through it.
    this.route.queryParamMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((query) => this.showWidget(query.get('dashboard_widget')));
  }

  /** Shows the widget a `dashboard_widget` value names, if it is one this user has. */
  private showWidget(param: string | null): boolean {
    if (!param || !this.widgets().some((item) => item.id === param)) return false;
    this.widgetId.set(param);
    return true;
  }

  chooseTemplate(template: number | null): void {
    this.router.navigate([], {
      queryParams: { template },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  /** A new entry in the history, so that Back returns to the previous tab. */
  selectWidget(id: string): void {
    if (id === this.widgetId()) return;
    this.router.navigate([], {
      queryParams: { edition_id: this.current.editionId(), dashboard_widget: id },
    });
  }
}
