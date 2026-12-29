import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { MenuItem, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { Menu, MenuModule } from 'primeng/menu';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { Observable } from 'rxjs';

import {
  AssignmentNoteRequest,
  AssignmentResponse,
  AssignRequest,
  MissionResponse,
  OccurrenceResponse,
  PlanningClient,
  PlanningResponse,
  VolunteerPoolResponse,
  VolunteersClient,
} from '../../core/api/api-client';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { IconSelectComponent } from '../../shared/components/icon-select.component';
import { AssignmentNoteDialogComponent } from './assignment-note-dialog.component';
import { MissionDialogComponent } from './mission-dialog.component';
import { MissionRowComponent } from './mission-row.component';
import {
  canEdit,
  isUnderstaffed,
  PersonOption,
  planningConflicts,
  planningDays,
} from './planning-model';
import { AddMissionTemplateDialogComponent } from './templates/add-mission-template-dialog.component';
import { VolunteersDialogComponent } from './volunteers-dialog.component';

/** Who does what, when and where in an edition. Every member reads it; organizers and chiefs edit it. */
@Component({
  selector: 'app-planning-widget',
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    MenuModule,
    ProgressSpinnerModule,
    IconSelectComponent,
    AddMissionTemplateDialogComponent,
    AssignmentNoteDialogComponent,
    MissionDialogComponent,
    MissionRowComponent,
    VolunteersDialogComponent,
  ],
  templateUrl: './planning-widget.component.html',
})
export class PlanningWidgetComponent {
  readonly store = inject(ReferenceDataStore);
  readonly layout = inject(LayoutService);
  private readonly client = inject(PlanningClient);
  private readonly volunteersClient = inject(VolunteersClient);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);

  readonly planning = signal<PlanningResponse | null>(null);
  readonly loading = signal(false);
  readonly pool = signal<VolunteerPoolResponse | null>(null);

  readonly departmentFilter = signal<number | null>(null);
  readonly onlyGaps = signal(false);
  /** The mission whose search field is open. */
  readonly assigningId = signal<number | null>(null);
  readonly personMenu = signal<MenuItem[]>([]);
  readonly noted = signal<{ mission: MissionResponse; assignment: AssignmentResponse } | null>(
    null,
  );
  readonly dialogVisible = signal(false);
  readonly editedMission = signal<MissionResponse | null>(null);
  readonly volunteersVisible = signal(false);
  readonly addingTemplate = signal(false);

  readonly missions = computed(() => this.planning()?.missions ?? []);
  /** Only the departments that have missions are worth filtering by. */
  readonly filterChoices = computed(() => {
    const used = new Set(this.missions().map((mission) => mission.department_id));
    return this.store.departments().filter((department) => used.has(department.id));
  });
  private readonly departmentMissions = computed(() => {
    const department = this.departmentFilter();
    return this.missions().filter((item) => !department || item.department_id === department);
  });
  readonly missionCount = computed(() => this.departmentMissions().length);
  readonly gapCount = computed(() => this.departmentMissions().filter(isUnderstaffed).length);
  readonly shownMissions = computed(() => {
    if (!this.onlyGaps()) return this.departmentMissions();
    // The one being staffed stays until its field is closed, even once it has enough people.
    const assigningId = this.assigningId();
    return this.departmentMissions().filter(
      (item) => isUnderstaffed(item) || item.id === assigningId,
    );
  });
  /** Over the whole edition: the other mission may be filtered out. */
  readonly conflicts = computed(() => planningConflicts(this.missions()));
  readonly days = computed(() => planningDays(this.shownMissions(), this.occurrence().date));
  readonly editableDepartments = computed(() =>
    this.store.departments().filter((item) => canEdit(this.planning(), item.id)),
  );
  readonly canCreate = computed(
    () => canEdit(this.planning()) || this.editableDepartments().length > 0,
  );

  constructor() {
    effect(() => {
      this.occurrenceId();
      untracked(() => {
        this.planning.set(null);
        this.departmentFilter.set(null);
        this.onlyGaps.set(false);
        this.assigningId.set(null);
        this.load();
      });
    });
  }

  load(): void {
    const occurrenceId = this.occurrenceId();
    this.loading.set(true);
    this.client.get_planning(occurrenceId).subscribe({
      next: (planning) => {
        if (occurrenceId !== this.occurrenceId()) return; // another edition was chosen since
        this.loading.set(false);
        this.planning.set(planning);
        // A mission that moved out of the filter would seem lost.
        const filter = this.departmentFilter();
        if (filter && !planning.missions.some((item) => item.department_id === filter)) {
          this.departmentFilter.set(null);
        }
        if (this.canCreate() && !this.pool()) this.loadPool();
      },
      error: (error) => {
        if (occurrenceId !== this.occurrenceId()) return;
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private loadPool(): void {
    this.volunteersClient.get_volunteers().subscribe({
      next: (pool) => this.pool.set(pool),
      error: (error) => this.error(error),
    });
  }

  isEditable(mission: MissionResponse): boolean {
    return canEdit(this.planning(), mission.department_id);
  }

  openMission(mission: MissionResponse | null): void {
    this.editedMission.set(mission);
    this.dialogVisible.set(true);
  }

  missionSaved(): void {
    // A new mission that the filter hides would seem lost.
    if (!this.editedMission()) this.onlyGaps.set(false);
    this.load();
  }

  /** From a prepared list: all are shown, whatever was filtered. */
  onTemplateAdded(added: MissionResponse[]): void {
    const summary = added.length > 1 ? `${added.length} missions ajoutées` : '1 mission ajoutée';
    this.messageService.add({ severity: 'success', summary, life: 3000 });
    this.departmentFilter.set(null);
    this.onlyGaps.set(false);
    this.load();
  }

  setAssigning(mission: MissionResponse, open: boolean): void {
    if (open) this.assigningId.set(mission.id);
    // Opening another one blurs this one: only its own field closes.
    else if (this.assigningId() === mission.id) this.assigningId.set(null);
  }

  assign(mission: MissionResponse, person: PersonOption): void {
    const body = new AssignRequest({
      volunteer_id: person.volunteerId,
      user_id: person.userId,
      new_name: person.kind === 'new' ? person.name : undefined,
    });
    this.run(this.client.assign_volunteer(mission.id, body), () => {
      if (person.kind !== 'volunteer') this.loadPool();
    });
  }

  openPerson(
    menu: Menu,
    mission: MissionResponse,
    click: { event: Event; assignment: AssignmentResponse },
  ): void {
    const { event, assignment } = click;
    this.personMenu.set([
      {
        label: assignment.note ? 'Modifier la note' : 'Ajouter une note',
        icon: 'pi pi-pencil',
        command: () => this.noted.set({ mission, assignment }),
      },
      {
        label: 'Retirer de la mission',
        icon: 'pi pi-times',
        styleClass: 'menu-item-danger',
        command: () =>
          this.run(this.client.unassign_volunteer(mission.id, assignment.volunteer_id)),
      },
    ]);
    menu.toggle(event);
  }

  saveNote(note: string): void {
    const noted = this.noted();
    if (!noted) return;
    this.run(
      this.client.set_assignment_note(
        noted.mission.id,
        noted.assignment.volunteer_id,
        new AssignmentNoteRequest({ note }),
      ),
      () => this.noted.set(null),
    );
  }

  volunteersChanged(): void {
    this.loadPool();
    this.load();
  }

  /** Each change is saved at once, and answers with the mission as it is now. */
  private run(request: Observable<MissionResponse>, done?: () => void): void {
    request.subscribe({
      next: (updated) => {
        this.planning.update(
          (planning) =>
            planning &&
            new PlanningResponse({
              ...planning,
              missions: planning.missions.map((item) => (item.id === updated.id ? updated : item)),
            }),
        );
        done?.();
      },
      error: (error) => {
        this.error(error);
        this.load(); // someone else may have changed it
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
