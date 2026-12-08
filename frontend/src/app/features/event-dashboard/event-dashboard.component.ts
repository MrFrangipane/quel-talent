import { Component, computed, effect, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { ButtonModule } from 'primeng/button';

import { Role } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { OccurrenceSelectorComponent } from '../../shared/components/occurrence-selector.component';
import { PageFrameComponent } from '../../shared/components/page-frame.component';
import { BudgetWidgetComponent } from './budget/budget-widget.component';
import { DepartmentsWidgetComponent } from './departments/departments-widget.component';
import { HelloAssoWidgetComponent } from './helloasso/helloasso-widget.component';
import { SalesWidgetComponent } from './sales/sales-widget.component';
import { SurveysWidgetComponent } from './surveys/surveys-widget.component';
import { TeamsWidgetComponent } from './teams/teams-widget.component';
import { EventResponse, OccurrenceResponse } from '../../core/api/api-client';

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
    OccurrenceSelectorComponent,
    PageFrameComponent,
    BudgetWidgetComponent,
    DepartmentsWidgetComponent,
    HelloAssoWidgetComponent,
    SalesWidgetComponent,
    SurveysWidgetComponent,
    TeamsWidgetComponent,
  ],
  template: `
    <app-page-frame title="Gérer un évènement" maxWidth="100%">
      <div class="mb-3">
        <app-occurrence-selector [(event)]="event" [(occurrence)]="occurrence" />
      </div>
      <div class="flex gap-2" [class.flex-column]="layout.isMobile()">
        <div
          class="flex gap-2"
          [class.flex-column]="!layout.isMobile()"
          [style.min-width]="sidebarOpen() && !layout.isMobile() ? '10rem' : null"
        >
          @for (widget of widgets(); track widget.id) {
            <p-button
              [icon]="widget.icon"
              [label]="layout.isMobile() || !sidebarOpen() ? '' : widget.name"
              [ariaLabel]="widget.name"
              [severity]="widget.id === widgetId() ? 'primary' : 'secondary'"
              size="small"
              [fluid]="true"
              (onClick)="selectWidget(widget.id)"
            />
          }
          @if (!layout.isMobile()) {
            <p-button
              [icon]="sidebarOpen() ? 'pi pi-angle-double-left' : 'pi pi-angle-double-right'"
              [label]="sidebarOpen() ? 'réduire' : ''"
              [outlined]="true"
              severity="secondary"
              size="small"
              [fluid]="true"
              styleClass="mt-3"
              (onClick)="sidebarOpen.set(!sidebarOpen())"
            />
          }
        </div>
        <div class="flex-grow-1" style="min-width: 0">
          @if (!occurrence()) {
            <p class="font-italic">Veuillez sélectionner une occurrence d'évènement.</p>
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
                  (occurrenceChange)="occurrence.set($event)"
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
})
export class EventDashboardComponent implements OnInit {
  readonly layout = inject(LayoutService);
  private readonly authService = inject(AuthService);
  private readonly store = inject(ReferenceDataStore);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly event = signal<EventResponse | null>(null);
  readonly occurrence = signal<OccurrenceResponse | null>(null);
  readonly sidebarOpen = signal(true);
  readonly widgets = computed(() =>
    WIDGETS.filter((widget) => this.authService.hasAnyRole(widget.roles)),
  );
  readonly widgetId = signal('budget');

  private pendingOccurrenceId: number | null = null;

  constructor() {
    // Restore the occurrence from the URL once the reference data is there.
    effect(() => {
      const occurrences = this.store.occurrencesById();
      if (this.pendingOccurrenceId === null) return;
      const occurrence = occurrences.get(this.pendingOccurrenceId);
      if (!occurrence) return;
      this.pendingOccurrenceId = null;
      this.event.set(this.store.eventsById().get(occurrence.event_id) ?? null);
      this.occurrence.set(occurrence);
    });
    // Keep the URL in sync so the page can be shared / reopened.
    effect(() => {
      const occurrenceId = this.occurrence()?.id;
      const widget = this.widgetId();
      if (this.pendingOccurrenceId !== null) return;
      this.router.navigate([], {
        queryParams: { occurrence_id: occurrenceId ?? null, dashboard_widget: widget },
        replaceUrl: true,
      });
    });
  }

  ngOnInit(): void {
    this.store.load();
    const params = this.route.snapshot.queryParamMap;
    const occurrenceId = Number(params.get('occurrence_id'));
    if (occurrenceId) this.pendingOccurrenceId = occurrenceId;
    const widget = params.get('dashboard_widget');
    if (widget && this.widgets().some((item) => item.id === widget)) this.widgetId.set(widget);
    else if (this.widgets().length) this.widgetId.set(this.widgets()[0].id);
  }

  selectWidget(id: string): void {
    this.widgetId.set(id);
  }
}
