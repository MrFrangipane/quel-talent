import {
  afterRenderEffect,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';

import { Role } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { CurrentOccurrenceStore } from '../../core/current-occurrence.store';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { BudgetWidgetComponent } from './budget/budget-widget.component';
import { DepartmentsWidgetComponent } from './departments/departments-widget.component';
import { HelloAssoWidgetComponent } from './helloasso/helloasso-widget.component';
import { SalesWidgetComponent } from './sales/sales-widget.component';
import { SurveysWidgetComponent } from './surveys/surveys-widget.component';
import { TeamsWidgetComponent } from './teams/teams-widget.component';

interface WidgetDefinition {
  id: string;
  name: string;
  icon: string;
  /** Hidden from users without these roles (the API would refuse anyway). */
  roles: Role[];
}

const WIDGETS: WidgetDefinition[] = [
  { id: 'budget', name: 'Budget', icon: 'pi pi-euro', roles: [Role.Staff, Role.Accountant] },
  { id: 'tickets-sold', name: 'Ventes', icon: 'pi pi-ticket', roles: [Role.Accountant] },
  { id: 'departments', name: 'Pôles', icon: 'pi pi-flag', roles: [Role.Staff, Role.Accountant] },
  {
    id: 'teams-assignation',
    name: 'Equipes',
    icon: 'pi pi-users',
    roles: [Role.Staff, Role.Accountant],
  },
  { id: 'hello-asso', name: 'HelloAsso', icon: 'pi pi-link', roles: [Role.Accountant] },
  {
    id: 'surveys',
    name: 'Questionnaires',
    icon: 'pi pi-question',
    roles: [Role.Staff, Role.Accountant],
  },
];

@Component({
  selector: 'app-event-dashboard',
  imports: [
    ButtonModule,
    PageFrameComponent,
    BudgetWidgetComponent,
    DepartmentsWidgetComponent,
    HelloAssoWidgetComponent,
    SalesWidgetComponent,
    SurveysWidgetComponent,
    TeamsWidgetComponent,
  ],
  template: `
    <!-- The event is picked in the shell's context bar; on phones the bar and the active tab
         say where you are, so the page title is only shown from tablet up. -->
    <app-page-frame title="Gérer un évènement" maxWidth="100%" [titleOnPhone]="false">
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
              @case ('budget') {
                <app-budget-widget [occurrence]="occurrence()!" />
              }
              @case ('tickets-sold') {
                <app-sales-widget [occurrence]="occurrence()!" />
              }
              @case ('departments') {
                <app-departments-widget [occurrence]="occurrence()!" />
              }
              @case ('teams-assignation') {
                <app-teams-widget [occurrence]="occurrence()!" />
              }
              @case ('hello-asso') {
                <app-helloasso-widget
                  [occurrence]="occurrence()!"
                  (occurrenceChange)="store.upsertOccurrence($event)"
                />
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
  private readonly widgetNav = viewChild<ElementRef<HTMLElement>>('widgetNav');

  readonly occurrence = this.current.occurrence;
  readonly sidebarOpen = signal(true);
  readonly widgets = computed(() =>
    WIDGETS.filter((widget) => this.authService.hasAnyRole(widget.roles)),
  );
  readonly widgetId = signal('budget');

  constructor() {
    // Keep the URL in sync so the page can be shared / reopened. The raw id is used so a
    // link's occurrence survives until the reference data has loaded.
    effect(() => {
      const occurrenceId = this.current.occurrenceId();
      const widget = this.widgetId();
      this.router.navigate([], {
        queryParams: { occurrence_id: occurrenceId, dashboard_widget: widget },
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
    const widget = params.get('dashboard_widget');
    if (widget && this.widgets().some((item) => item.id === widget)) this.widgetId.set(widget);
    else if (this.widgets().length) this.widgetId.set(this.widgets()[0].id);
  }

  selectWidget(id: string): void {
    this.widgetId.set(id);
  }
}
