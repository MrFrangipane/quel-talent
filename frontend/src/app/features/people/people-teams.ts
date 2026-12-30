import { computed, inject, Injectable } from '@angular/core';
import { ConfirmationService, MenuItem } from 'primeng/api';

import { IBulkAssignmentRequest, MailContactResponse } from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { askConfirmation } from '../../core/utils/confirm';
import { plural } from '../../core/utils/plural';
import { PeopleSelection } from './people-selection';
import { PeopleStore } from './people.store';
import { TeamAssignments } from './team-assignments';

type AssignmentChange = Omit<IBulkAssignmentRequest, 'attendee_ids'>;

/** Who is in which team, and who is staff: for one person, for the selection, or for everyone at random. */
@Injectable()
export class PeopleTeams {
  private readonly store = inject(PeopleStore);
  private readonly selection = inject(PeopleSelection);
  private readonly assignments = inject(TeamAssignments);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly saving = this.assignments.saving;
  /** The team menu of the selection. */
  readonly menuItems = computed<MenuItem[]>(() => [
    ...this.store.teams().map((team) => ({
      label: team.name,
      color: team.color,
      command: () => this.updateSelected(this.selection.targets().holders, { team_id: team.id }),
    })),
    { separator: true },
    {
      label: "Retirer de l'équipe",
      command: () =>
        this.updateSelected(this.selection.targets().holders, { remove_from_team: true }),
    },
  ]);

  changeTeam(contact: MailContactResponse, teamId: number | null): void {
    this.updateHolders(
      [contact.attendee_id!],
      teamId ? { team_id: teamId } : { remove_from_team: true },
      null,
    );
  }

  changeStaff(contact: MailContactResponse, isStaff: boolean): void {
    this.updateHolders([contact.attendee_id!], { is_staff: isStaff }, null);
  }

  /** `attendeeIds`: those of the selection the change is for. */
  updateSelected(attendeeIds: string[], change: AssignmentChange): void {
    const summary = plural(attendeeIds.length, 'personne modifiée', 'personnes modifiées');
    this.updateHolders(attendeeIds, change, summary, () => this.selection.clear());
  }

  private updateHolders(
    attendeeIds: string[],
    change: AssignmentChange,
    summary: string | null,
    then?: () => void,
  ): void {
    this.assignments.update(this.store.editionId(), attendeeIds, change, summary, {
      saved: (attendees) => {
        this.store.showAssignments(attendees);
        then?.();
      },
      failed: () => this.store.load(),
    });
  }

  /** Gives a team to those who have none, once confirmed; nobody else moves. */
  fillTeams(): void {
    const count = this.store.unassignedCount();
    const several = count > 1;
    askConfirmation(this.confirmationService, {
      header: 'Répartir les sans équipe',
      message:
        `${plural(count, 'personne')} sans équipe ${several ? 'seront réparties' : 'sera placée'} au hasard ` +
        `(${plural(this.store.teams().length, 'équipe')}). Les autres ne changent pas.`,
      icon: 'pi pi-users',
      acceptLabel: 'Répartir',
      accept: () => this.fill(),
    });
  }

  private fill(): void {
    const waiting = new Set(
      this.store
        .contacts()
        .filter((contact) => contact.attendee_id && !contact.team_id)
        .map((contact) => contact.attendee_id!),
    );
    this.messages.clearUndo();
    this.assignments.assignRandomly(this.store.editionId(), false, null, {
      saved: (attendees) => {
        this.store.showAssignments(attendees);
        const placed = new Map(
          attendees
            .filter((attendee) => waiting.has(attendee.id) && attendee.team_id)
            .map((attendee) => [attendee.id, attendee.team_id!]),
        );
        this.messages.undoable({
          summary: plural(placed.size, 'personne répartie', 'personnes réparties'),
          undo: placed.size ? () => this.undoFill(placed) : undefined,
          sticky: true,
        });
      },
      failed: () => this.store.load(),
    });
  }

  /** Takes the people just placed out of their team, except those moved to another one since. */
  private undoFill(placed: ReadonlyMap<string, number>): void {
    const ids = this.store
      .contacts()
      .filter(
        ({ attendee_id, team_id }) => attendee_id && team_id && placed.get(attendee_id) === team_id,
      )
      .map((contact) => contact.attendee_id!);
    const summary = plural(ids.length, 'personne de nouveau', 'personnes de nouveau');
    this.updateHolders(ids, { remove_from_team: true }, `${summary} sans équipe`);
  }

  reshuffleTeams(): void {
    askConfirmation(this.confirmationService, {
      header: 'Tout remélanger',
      message:
        'Toutes les personnes avec un billet, staff compris, seront réassignées au hasard. ' +
        'Les équipes actuelles seront perdues. Continuer ?',
      danger: true,
      acceptLabel: 'Tout remélanger',
      accept: () => this.reshuffle(),
    });
  }

  private reshuffle(): void {
    this.messages.clearUndo();
    this.assignments.assignRandomly(this.store.editionId(), true, 'Équipes remélangées', {
      saved: (attendees) => this.store.showAssignments(attendees),
      failed: () => this.store.load(),
    });
  }
}
