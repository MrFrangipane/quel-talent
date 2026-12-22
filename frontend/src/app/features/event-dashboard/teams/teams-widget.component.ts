import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { BadgeModule } from 'primeng/badge';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { ColorPickerModule } from 'primeng/colorpicker';
import { DialogModule } from 'primeng/dialog';
import { FieldsetModule } from 'primeng/fieldset';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { forkJoin } from 'rxjs';

import {
  AttendeeAssignmentRequest,
  AttendeeResponse,
  AttendeesClient,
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

interface AttendeeRow {
  attendee: AttendeeResponse;
  teamName: string;
  options: string;
}

@Component({
  selector: 'app-teams-widget',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    FormsModule,
    BadgeModule,
    ButtonModule,
    CheckboxModule,
    ColorPickerModule,
    DialogModule,
    FieldsetModule,
    InputTextModule,
    SelectModule,
    TableModule,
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

  readonly teamsById = computed(() => new Map(this.teams().map((team) => [team.id, team])));
  readonly rows = computed<AttendeeRow[]>(() =>
    this.attendees().map((attendee) => ({
      attendee,
      teamName: attendee.team_id ? (this.teamsById().get(attendee.team_id)?.name ?? '') : '',
      options: attendee.paid_options.join(', '),
    })),
  );

  constructor() {
    effect(() => {
      this.occurrence();
      this.load();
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

  updateAttendee(
    attendee: AttendeeResponse,
    change: { teamId?: number | null; isStaff?: boolean },
  ): void {
    const request = new AttendeeAssignmentRequest({
      is_staff: change.isStaff ?? attendee.is_staff,
      team_id: (change.teamId !== undefined ? change.teamId : attendee.team_id) ?? undefined,
    });
    this.attendeesClient.update_attendee(this.occurrence().id, attendee.id, request).subscribe({
      next: (updated) => {
        this.attendees.update((items) =>
          items.map((item) => (item.id === updated.id ? updated : item)),
        );
        this.refreshTeams();
      },
      error: (error) => this.error(error),
    });
  }

  assignRandomTeams(): void {
    this.confirmationService.confirm({
      header: 'Assigner les équipes',
      message: 'Les équipes actuelles des participants seront remplacées. Continuer ?',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Assigner',
      rejectLabel: 'Annuler',
      accept: () => {
        this.assigning.set(true);
        this.attendeesClient.assign_random_teams(this.occurrence().id).subscribe({
          next: (attendees) => {
            this.assigning.set(false);
            this.attendees.set(attendees);
            this.refreshTeams();
          },
          error: (error) => {
            this.assigning.set(false);
            this.error(error);
          },
        });
      },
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
          next: () => this.load(),
          error: (error) => this.error(error),
        }),
    });
  }

  private refreshTeams(): void {
    this.teamsClient.get_teams(this.occurrence().id).subscribe((teams) => this.teams.set(teams));
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
