import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MenuItem, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { ColorPickerModule } from 'primeng/colorpicker';
import { DialogModule } from 'primeng/dialog';
import { FieldsetModule } from 'primeng/fieldset';
import { IconFieldModule } from 'primeng/iconfield';
import { InputIconModule } from 'primeng/inputicon';
import { InputTextModule } from 'primeng/inputtext';
import { MenuModule } from 'primeng/menu';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { forkJoin } from 'rxjs';

import {
  AttendeeAssignmentRequest,
  AttendeeResponse,
  AttendeesClient,
  BulkAssignmentRequest,
  IBulkAssignmentRequest,
  OccurrenceResponse,
  TeamRequest,
  TeamResponse,
  TeamsClient,
} from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { LayoutService } from '../../../core/layout.service';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadFile } from '../../../core/utils/files';
import { NoTouchAutofocusDirective } from '../../../shared/directives/no-touch-autofocus.directive';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { AttendeeRow, countRows, filterRows, TeamFilter, toAttendeeRow } from './attendee-rows';
import { TeamCardsComponent } from './team-cards.component';

@Component({
  selector: 'app-teams-widget',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    NgTemplateOutlet,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    ColorPickerModule,
    DialogModule,
    FieldsetModule,
    IconFieldModule,
    InputIconModule,
    InputTextModule,
    MenuModule,
    SelectModule,
    TableModule,
    TeamCardsComponent,
  ],
  templateUrl: './teams-widget.component.html',
  styles: `
    .team-dot {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      border-radius: 50%;
      margin-right: 0.5rem;
      vertical-align: middle;
    }
    /* As tall as the buttons it swaps with, so that selecting someone does not move the table. */
    .actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem;
      min-height: 2.25rem;
    }
    .attendee-toggle {
      width: 100%;
      padding: 0;
      font: inherit;
      text-align: left;
      color: inherit;
      cursor: pointer;
      background: none;
      border: 0;
    }
  `,
})
export class TeamsWidgetComponent {
  readonly layout = inject(LayoutService);
  readonly authService = inject(AuthService);
  private readonly attendeesClient = inject(AttendeesClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly attendees = signal<AttendeeResponse[]>([]);
  readonly teams = signal<TeamResponse[]>([]);
  readonly loading = signal(false);
  readonly assigning = signal(false);
  readonly teamsDialogVisible = signal(false);
  newTeamName = '';
  newTeamColor = '#ec4899';
  readonly editedTeamId = signal<number | null>(null);
  readonly savingTeam = signal(false);
  editedTeamName = '';
  editedTeamColor = '';

  readonly teamsById = computed(() => new Map(this.teams().map((team) => [team.id, team])));
  readonly rows = computed<AttendeeRow[]>(() =>
    this.attendees().map((attendee) => toAttendeeRow(attendee, this.teamsById())),
  );
  readonly unassignedCount = computed(() => this.rows().filter((row) => !row.team).length);

  // ── Filters ───────────────────────────────────────────
  readonly search = signal('');
  readonly teamFilter = signal<TeamFilter>(null);
  readonly staffFilter = signal<boolean | null>(null);
  readonly optionFilter = signal<string | null>(null);
  readonly staffChoices = [
    { label: 'Staff', value: true },
    { label: 'Non staff', value: false },
  ];
  readonly optionChoices = computed(() =>
    [...new Set(this.attendees().flatMap((attendee) => attendee.paid_options))].sort((a, b) =>
      a.localeCompare(b, 'fr'),
    ),
  );
  readonly filteredRows = computed(() =>
    filterRows(this.rows(), {
      search: this.search(),
      team: this.teamFilter(),
      isStaff: this.staffFilter(),
      option: this.optionFilter(),
    }),
  );
  readonly hasFilters = computed(
    () =>
      !!this.search().trim() ||
      this.teamFilter() !== null ||
      this.staffFilter() !== null ||
      this.optionFilter() !== null,
  );

  // ── Selection: kept while the filters change, to pick people one search after another ──
  private readonly selectedIds = signal<ReadonlySet<string>>(new Set());
  readonly selectedRows = computed(() =>
    this.rows().filter((row) => this.selectedIds().has(row.attendee.id)),
  );
  private readonly shownSelectedCount = computed(
    () => this.filteredRows().filter((row) => this.selectedIds().has(row.attendee.id)).length,
  );
  readonly hiddenSelectedCount = computed(
    () => this.selectedRows().length - this.shownSelectedCount(),
  );
  readonly allShownSelected = computed(
    () => !!this.filteredRows().length && this.shownSelectedCount() === this.filteredRows().length,
  );
  readonly someShownSelected = computed(
    () => !!this.shownSelectedCount() && !this.allShownSelected(),
  );
  readonly assignMenu = computed<MenuItem[]>(() =>
    this.teams().map((team) => ({
      label: team.name,
      color: team.color,
      command: () => this.updateSelected({ team_id: team.id }),
    })),
  );
  /** Phones: the attendee whose details are open. */
  readonly openedId = signal<string | null>(null);
  /** Keeps the table's rows (and the focused field) in place when an attendee changes. */
  readonly trackRow = (_index: number, row: AttendeeRow): string => row.attendee.id;

  constructor() {
    effect(() => {
      this.occurrence();
      untracked(() => {
        this.clearFilters();
        this.clearSelection();
        this.load();
      });
    });
  }

  load(): void {
    const occurrenceId = this.occurrence().id;
    this.loading.set(true);
    forkJoin({
      attendees: this.attendeesClient.get_attendees(occurrenceId),
      teams: this.teamsClient.get_teams(occurrenceId),
    }).subscribe({
      next: ({ attendees, teams }) => {
        this.attendees.set(attendees);
        this.teams.set(teams);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  clearFilters(): void {
    this.search.set('');
    this.teamFilter.set(null);
    this.staffFilter.set(null);
    this.optionFilter.set(null);
  }

  isSelected(row: AttendeeRow): boolean {
    return this.selectedIds().has(row.attendee.id);
  }

  select(rows: AttendeeRow[], selected: boolean): void {
    const ids = new Set(this.selectedIds());
    for (const { attendee } of rows) {
      if (selected) ids.add(attendee.id);
      else ids.delete(attendee.id);
    }
    this.selectedIds.set(ids);
  }

  clearSelection(): void {
    this.selectedIds.set(new Set());
  }

  headcount(team: TeamResponse): number {
    return countRows(this.rows().filter((row) => row.team?.id === team.id)).total;
  }

  updateSelected(change: Omit<IBulkAssignmentRequest, 'attendee_ids'>): void {
    const ids = this.selectedRows().map((row) => row.attendee.id);
    if (!ids.length || this.assigning()) return;
    this.assigning.set(true);
    this.attendeesClient
      .update_attendees(
        this.occurrence().id,
        new BulkAssignmentRequest({ attendee_ids: ids, ...change }),
      )
      .subscribe({
        next: (attendees) => {
          this.assigning.set(false);
          this.attendees.set(attendees);
          this.clearSelection();
          this.messageService.add({
            severity: 'success',
            summary: ids.length > 1 ? `${ids.length} participants modifiés` : 'Participant modifié',
          });
        },
        error: (error) => {
          this.assigning.set(false);
          this.error(error);
        },
      });
  }

  updateAttendee(
    attendee: AttendeeResponse,
    change: { teamId?: number | null; isStaff?: boolean },
  ): void {
    const { is_staff, team_id } = attendee;
    const isStaff = change.isStaff ?? is_staff;
    const teamId = change.teamId !== undefined ? change.teamId : team_id;
    const request = new AttendeeAssignmentRequest({
      is_staff: isStaff,
      team_id: teamId ?? undefined,
    });
    // Shown at once, and put back on failure: the field would otherwise keep the unsaved value.
    this.patchAttendee(attendee.id, { is_staff: isStaff, team_id: teamId ?? undefined });
    this.attendeesClient.update_attendee(this.occurrence().id, attendee.id, request).subscribe({
      error: (error) => {
        this.patchAttendee(attendee.id, change.teamId !== undefined ? { team_id } : { is_staff });
        this.error(error);
      },
    });
  }

  /** Give a team to the attendees who have none; nobody else moves. */
  fillTeams(): void {
    const count = this.unassignedCount();
    this.assignRandomTeams(
      false,
      count > 1 ? `${count} participants répartis` : '1 participant réparti',
    );
  }

  reshuffleTeams(): void {
    this.confirmationService.confirm({
      header: 'Tout remélanger',
      message:
        'Tous les participants, staff compris, seront réassignés au hasard. ' +
        'Les équipes actuelles seront perdues. Continuer ?',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Tout remélanger',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.assignRandomTeams(true, 'Équipes remélangées'),
    });
  }

  downloadCsv(): void {
    this.attendeesClient.export_attendees_csv(this.occurrence().id).subscribe({
      next: (file) => downloadFile(file, `participants-${this.occurrence().name}.csv`),
      error: (error) => this.error(error),
    });
  }

  createTeam(): void {
    const name = this.newTeamName.trim();
    if (!name) return;
    const color = this.newTeamColor.startsWith('#') ? this.newTeamColor : `#${this.newTeamColor}`;
    this.teamsClient.create_team(this.occurrence().id, new TeamRequest({ name, color })).subscribe({
      next: (team) => {
        this.teams.update((teams) => [...teams, team]);
        this.newTeamName = '';
      },
      error: (error) => this.error(error),
    });
  }

  editTeam(team: TeamResponse): void {
    this.editedTeamName = team.name;
    this.editedTeamColor = team.color;
    this.editedTeamId.set(team.id);
  }

  saveTeam(): void {
    const id = this.editedTeamId();
    const name = this.editedTeamName.trim();
    if (id === null || !name || this.savingTeam()) return;
    this.savingTeam.set(true);
    this.teamsClient
      .update_team(id, new TeamRequest({ name, color: this.editedTeamColor }))
      .subscribe({
        next: () => {
          this.savingTeam.set(false);
          this.editedTeamId.set(null);
          this.refreshTeams();
        },
        error: (error) => {
          this.savingTeam.set(false);
          this.error(error);
        },
      });
  }

  removeTeam(team: TeamResponse): void {
    this.confirmationService.confirm({
      header: 'Supprimer une équipe',
      message: `Supprimer l'équipe ${team.name} ? Ses membres n'auront plus d'équipe.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.teamsClient.delete_team(team.id).subscribe({
          next: () => {
            if (this.teamFilter() === team.id) this.teamFilter.set(null);
            this.load();
          },
          error: (error) => this.error(error),
        }),
    });
  }

  private assignRandomTeams(reshuffle: boolean, summary: string): void {
    this.assigning.set(true);
    this.attendeesClient.assign_random_teams(this.occurrence().id, reshuffle).subscribe({
      next: (attendees) => {
        this.assigning.set(false);
        this.attendees.set(attendees);
        this.messageService.add({ severity: 'success', summary });
      },
      error: (error) => {
        this.assigning.set(false);
        this.error(error);
      },
    });
  }

  private patchAttendee(
    id: string,
    change: Partial<Pick<AttendeeResponse, 'is_staff' | 'team_id'>>,
  ): void {
    this.attendees.update((items) =>
      items.map((item) => (item.id === id ? new AttendeeResponse({ ...item, ...change }) : item)),
    );
  }

  private refreshTeams(): void {
    this.teamsClient.get_teams(this.occurrence().id).subscribe({
      next: (teams) => this.teams.set(teams),
      error: (error) => this.error(error),
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
