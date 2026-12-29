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

import { AuthService } from '../../core/auth/auth.service';
import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { WIDGET_ALIASES, WIDGETS } from './dashboard-widgets';
import { ContentWidgetComponent } from '../content/content-widget.component';
import { DepartmentsWidgetComponent } from './departments/departments-widget.component';
import { MailingWidgetComponent } from '../mailing/mailing-widget.component';
import { PeopleWidgetComponent } from '../people/people-widget.component';
import { HelloAssoWidgetComponent } from './helloasso/helloasso-widget.component';
import { SalesWidgetComponent } from './sales/sales-widget.component';
import { SurveysWidgetComponent } from './surveys/surveys-widget.component';

@Component({
  selector: 'app-event-dashboard',
  imports: [
    ButtonModule,
    PageFrameComponent,
    ContentWidgetComponent,
    DepartmentsWidgetComponent,
    HelloAssoWidgetComponent,
    MailingWidgetComponent,
    PeopleWidgetComponent,
    SalesWidgetComponent,
    SurveysWidgetComponent,
  ],
  template: `
    <!-- The event is picked in the shell's context bar; on phones the bar and the active tab
         say where you are, so the page title is only shown from tablet up. -->
    <app-page-frame title="Gérer un évènement">
      <div class="flex flex-column gap-3 lg:flex-row">
        <!-- Phones and tablets: a row of labelled tabs that scrolls sideways.
             Desktop (lg): a sidebar that can be collapsed to icons. -->
        <nav
          #widgetNav
          class="widget-nav"
          [style.min-width]="sidebarOpen() && !layout.isTablet() ? '10rem' : null"
        >
          @for (widget of widgets(); track widget.id) {
            <p-button
              [attr.data-widget-id]="widget.id"
              [icon]="widget.icon"
              [label]="sidebarOpen() || layout.isTablet() ? widget.name : ''"
              [ariaLabel]="widget.name"
              [severity]="widget.id === widgetId() ? 'primary' : 'secondary'"
              size="small"
              [fluid]="!layout.isTablet()"
              styleClass="white-space-nowrap"
              (onClick)="selectWidget(widget.id)"
            />
          }
          <p-button
            [icon]="sidebarOpen() ? 'pi pi-angle-double-left' : 'pi pi-angle-double-right'"
            [label]="sidebarOpen() ? 'réduire' : ''"
            [outlined]="true"
            severity="secondary"
            size="small"
            [fluid]="true"
            class="hidden lg:block mt-3"
            (onClick)="sidebarOpen.set(!sidebarOpen())"
          />
        </nav>
        <div class="flex-grow-1" style="min-width: 0">
          @if (!occurrence()) {
            <div class="flex flex-column align-items-start gap-2">
              <p class="font-italic m-0">Choisissez l'évènement et l'occurrence à gérer.</p>
              <p-button
                label="Choisir un évènement"
                icon="pi pi-calendar"
                (onClick)="current.openPicker()"
              />
            </div>
          } @else {
            @switch (widgetId()) {
              @case ('tickets-sold') {
                <app-sales-widget [occurrence]="occurrence()!" />
              }
              @case ('departments') {
                <app-departments-widget [occurrence]="occurrence()!" />
              }
              @case ('content') {
                <app-content-widget [occurrence]="occurrence()!" />
              }
              @case ('hello-asso') {
                <app-helloasso-widget
                  [occurrence]="occurrence()!"
                  (occurrenceChange)="store.upsertOccurrence($event)"
                />
              }
              @case ('people') {
                <app-people-widget
                  [occurrence]="occurrence()!"
                  [templateId]="templateId()"
                  (templateIdChange)="chooseTemplate($event)"
                />
              }
              @case ('mailing') {
                <app-mailing-widget [occurrence]="occurrence()!" />
              }
              @case ('surveys') {
                <app-surveys-widget [occurrence]="occurrence()!" />
              }
            }
          }
        </div>
      </div>
    </app-page-frame>
  `,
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
  readonly current = inject(CurrentOccurrenceStore);
  readonly store = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly widgetNav = viewChild<ElementRef<HTMLElement>>('widgetNav');

  /** Query parameter: the template of the email being prepared in Personnes. */
  readonly template = input<string>();
  readonly templateId = computed(() => Number(this.template()) || null);

  readonly occurrence = this.current.occurrence;
  readonly sidebarOpen = signal(true);
  readonly widgets = computed(() =>
    WIDGETS.filter((widget) => this.authService.can(widget.permission)),
  );
  readonly widgetId = signal('departments');

  constructor() {
    // Keep the URL in sync so the page can be shared / reopened. The raw id is used so a
    // link's occurrence survives until the reference data has loaded.
    effect(() => {
      const occurrenceId = this.current.occurrenceId();
      const widget = this.widgetId();
      this.router.navigate([], {
        queryParams: {
          occurrence_id: occurrenceId,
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
    // A link to a given occurrence (statistics, shared URL) becomes the current one.
    const occurrenceId = Number(params.get('occurrence_id'));
    if (occurrenceId) this.current.selectOccurrenceById(occurrenceId);
    if (!this.showWidget(params.get('dashboard_widget')) && this.widgets().length) {
      this.widgetId.set(this.widgets()[0].id);
    }
    // A link from inside the page (Envois › Nouvel envoi opens Personnes) switches the widget too.
    this.route.queryParamMap
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((query) => this.showWidget(query.get('dashboard_widget')));
  }

  /** Shows the widget a `dashboard_widget` value names, if it is one this user has. */
  private showWidget(param: string | null): boolean {
    const widget = param ? (WIDGET_ALIASES[param] ?? param) : null;
    if (!widget || !this.widgets().some((item) => item.id === widget)) return false;
    this.widgetId.set(widget);
    return true;
  }

  chooseTemplate(template: number | null): void {
    this.router.navigate([], {
      queryParams: { template },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  selectWidget(id: string): void {
    this.widgetId.set(id);
  }
}
