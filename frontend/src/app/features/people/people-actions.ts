import { computed, inject, Injectable, signal } from '@angular/core';
import { ConfirmationService, MenuItem } from 'primeng/api';
import { Observable } from 'rxjs';

import {
  InviteeIdsRequest,
  InviteeResponse,
  InviteesChangedResponse,
  InviteesClient,
  InviteesDeclinedRequest,
  InviteesGroupRequest,
  InviteHoldersRequest,
  MailContactResponse,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { askConfirmation } from '../../core/utils/confirm';
import { plural } from '../../core/utils/plural';
import { GroupRequest } from './invitee-group-dialog.component';
import { PeopleEmails } from './people-emails';
import { PeopleSelection } from './people-selection';
import { ActionTargets, targetsOf } from './people-targets';
import { PeopleTeams } from './people-teams';
import { PeopleStore } from './people.store';

type StateAction = 'join' | 'leave' | 'offered' | 'decline' | 'undecline';

function countSuffix(ids: unknown[], counted: boolean): string {
  return counted ? ` (${ids.length})` : '';
}

function changedMessage({ changed }: InviteesChangedResponse): { summary: string } {
  return { summary: plural(changed, 'personne modifiée', 'personnes modifiées') };
}

/**
 * What can be done with invitees, one or several: the menus of a row and of the selection, and the
 * changes behind them. A signal that is set opens the dialog that asks for the rest.
 */
@Injectable()
export class PeopleActions {
  private readonly store = inject(PeopleStore);
  private readonly selection = inject(PeopleSelection);
  private readonly teams = inject(PeopleTeams);
  private readonly emails = inject(PeopleEmails);
  private readonly inviteesClient = inject(InviteesClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly busy = signal(false);
  readonly editing = signal<InviteeResponse | null>(null);
  readonly linking = signal<InviteeResponse | null>(null);
  readonly linkingHolder = signal<MailContactResponse | null>(null);
  readonly grouping = signal<GroupRequest | null>(null);

  // ── Menus ─────────────────────────────────────────────
  /** The selection's less common actions, behind "Plus": the same as in the menu of a row. */
  readonly selectionItems = computed<MenuItem[]>(() => {
    const targets = this.selection.targets();
    const items = this.stateItems(targets, true);
    if (targets.offStaff.length) {
      items.unshift({
        label: 'Retirer du staff' + countSuffix(targets.offStaff, true),
        icon: 'pi pi-user',
        command: () => this.teams.updateSelected(targets.offStaff, { is_staff: false }),
      });
    }
    if (targets.undecline.length) items.push(this.undeclineItem(targets, true));
    if (targets.inviteeIds.length) {
      if (items.length) items.push({ separator: true });
      items.push(this.removeItem(targets, true));
    }
    return items;
  });

  /** The bar's actions for one person, plus those that only make sense for one. */
  rowMenuItems(contact: MailContactResponse): MenuItem[] {
    const targets = targetsOf([contact], this.store.invitedEmails());
    const template = this.emails.chosenTemplate();
    const email: MenuItem = {
      label: template ? `Écrire avec « ${template.name} »` : 'Écrire',
      icon: 'pi pi-envelope',
      command: () => this.emails.emailTo(targets),
    };
    if (!contact.invitee_id) {
      const items = [
        email,
        {
          label: 'Relier à un invité…',
          icon: 'pi pi-link',
          command: () => this.linkingHolder.set(contact),
        },
      ];
      // One email is on the invite list once: a friend's ticket has its buyer's.
      if (targets.addable.length) {
        items.push({
          label: 'Ajouter aux invités…',
          icon: 'pi pi-user-plus',
          command: () => this.addToInvitees(targets),
        });
      }
      return items;
    }
    return [
      email,
      {
        label: 'Changer le groupe…',
        icon: 'pi pi-tag',
        command: () => this.changeGroup(targets),
      },
      {
        label: 'Modifier nom et email…',
        icon: 'pi pi-pencil',
        command: () => this.editing.set(this.store.inviteeOf(contact)),
      },
      {
        label: 'Lier à un billet…',
        icon: 'pi pi-ticket',
        command: () => this.linking.set(this.store.inviteeOf(contact)),
      },
      ...this.stateItems(targets),
      targets.undecline.length
        ? this.undeclineItem(targets)
        : {
            label: 'Ne vient pas',
            icon: 'pi pi-user-minus',
            command: () => this.changeState('decline', targets.toDecline),
          },
      this.removeItem(targets),
    ];
  }

  /** The waiting-list actions that apply; `counted` says to how many people, as in the bar. */
  private stateItems(targets: ActionTargets, counted = false): MenuItem[] {
    const items: MenuItem[] = [];
    if (targets.toWaitlist.length) {
      items.push({
        label: "Mettre en liste d'attente" + countSuffix(targets.toWaitlist, counted),
        icon: 'pi pi-hourglass',
        command: () => this.changeState('join', targets.toWaitlist),
      });
    }
    if (targets.offWaitlist.length) {
      items.push({
        label: "Retirer de la liste d'attente" + countSuffix(targets.offWaitlist, counted),
        icon: 'pi pi-times',
        command: () => this.changeState('leave', targets.offWaitlist),
      });
    }
    if (targets.offerable.length) {
      items.push({
        label: 'Marquer « place proposée »' + countSuffix(targets.offerable, counted),
        icon: 'pi pi-send',
        command: () => this.changeState('offered', targets.offerable),
      });
    }
    return items;
  }

  private undeclineItem(targets: ActionTargets, counted = false): MenuItem {
    return {
      label: 'Annuler « ne vient pas »' + countSuffix(targets.undecline, counted),
      icon: 'pi pi-undo',
      command: () => this.changeState('undecline', targets.undecline),
    };
  }

  private removeItem(targets: ActionTargets, counted = false): MenuItem {
    return {
      label: 'Retirer de la liste' + countSuffix(targets.inviteeIds, counted),
      icon: 'pi pi-trash',
      styleClass: 'menu-item-danger',
      command: () => this.remove(targets),
    };
  }

  // ── Changes ───────────────────────────────────────────
  changeGroup({ contacts, inviteeIds }: ActionTargets): void {
    const groups = new Set(contacts.filter((c) => c.invitee_id).map((c) => c.group));
    const [current] = groups;
    this.grouping.set({ kind: 'change', inviteeIds, current: groups.size === 1 ? current : null });
  }

  /** Ticket holders nobody invited join the list, each linked to their ticket. */
  addToInvitees({ addable }: ActionTargets): void {
    this.grouping.set({ kind: 'add', attendeeIds: addable });
  }

  applyGroup(group: string): void {
    const request = this.grouping();
    if (!request) return;
    if (request.kind === 'change') {
      this.run(
        this.inviteesClient.set_group(
          this.store.editionId(),
          new InviteesGroupRequest({ invitee_ids: request.inviteeIds, group }),
        ),
        changedMessage,
      );
      return;
    }
    this.run(
      this.inviteesClient.invite_holders(
        this.store.editionId(),
        new InviteHoldersRequest({ attendee_ids: request.attendeeIds, group }),
      ),
      ({ added, skipped }) => ({
        summary: plural(added, 'invité ajouté', 'invités ajoutés'),
        detail: skipped
          ? `${plural(skipped, 'billet laissé', 'billets laissés')} de côté : déjà sur la liste, ou pris avec une adresse déjà invitée (liez-le à la main).`
          : undefined,
      }),
    );
  }

  /** Waiting list and "cannot come" for several invitees; "cannot come" is confirmed first. */
  changeState(action: StateAction, inviteeIds: number[]): void {
    if (!inviteeIds.length || this.busy()) return;
    if (action === 'decline') {
      const holders = this.store
        .contacts()
        .filter((c) => c.has_ticket && c.invitee_id && inviteeIds.includes(c.invitee_id)).length;
      const who = inviteeIds.length > 1 ? `Ces ${inviteeIds.length} personnes` : 'Cette personne';
      const refund =
        inviteeIds.length === 1 && holders
          ? ' Son billet est à rembourser dans HelloAsso pour libérer la place.'
          : holders
            ? ` ${plural(holders, 'personne a', 'personnes ont')} un billet : à rembourser dans HelloAsso pour libérer la place.`
            : '';
      askConfirmation(this.confirmationService, {
        header: 'Ne vient pas',
        message: `${who} ne recevr${inviteeIds.length > 1 ? 'ont' : 'a'} plus aucun email de l'édition.${refund}`,
        icon: 'pi pi-user-minus',
        acceptLabel: 'Confirmer',
        accept: () => this.applyState(action, inviteeIds),
      });
      return;
    }
    this.applyState(action, inviteeIds);
  }

  private applyState(action: StateAction, inviteeIds: number[]): void {
    const editionId = this.store.editionId();
    const ids = new InviteeIdsRequest({ invitee_ids: inviteeIds });
    const requests: Record<typeof action, () => Observable<InviteesChangedResponse>> = {
      join: () => this.inviteesClient.join_waitlist(editionId, ids),
      leave: () => this.inviteesClient.leave_waitlist(editionId, ids),
      offered: () => this.inviteesClient.mark_offered(editionId, ids),
      decline: () =>
        this.inviteesClient.set_declined(
          editionId,
          new InviteesDeclinedRequest({ invitee_ids: inviteeIds, declined: true }),
        ),
      undecline: () =>
        this.inviteesClient.set_declined(
          editionId,
          new InviteesDeclinedRequest({ invitee_ids: inviteeIds, declined: false }),
        ),
    };
    this.run(requests[action](), changedMessage);
  }

  /** Saves a change to one or several people, says what it did, and reloads the list. */
  private run<T>(
    request: Observable<T>,
    message: (result: T) => { summary: string; detail?: string },
  ): void {
    if (this.busy()) return;
    this.messages.clear();
    this.busy.set(true);
    request.subscribe({
      next: (result) => {
        this.busy.set(false);
        this.grouping.set(null);
        this.selection.clear();
        const { summary, detail } = message(result);
        // A detail says what was left aside.
        if (detail) this.messages.warn(summary, detail);
        else this.messages.success(summary);
        this.store.load();
      },
      error: (error) => {
        this.busy.set(false);
        this.messages.error(error);
      },
    });
  }

  /** Takes one or several invitees off the list, once confirmed. */
  remove({ contacts, inviteeIds }: ActionTargets): void {
    const several = inviteeIds.length > 1;
    const [first] = contacts.filter((contact) => contact.invitee_id);
    const who = several ? `${inviteeIds.length} personnes` : first.full_name || first.email;
    askConfirmation(this.confirmationService, {
      header: 'Retirer de la liste',
      message: `Retirer ${who} des invités ? L'historique des envois est gardé ; les billets HelloAsso ne changent pas.`,
      danger: true,
      acceptLabel: several ? `Retirer ${who}` : 'Retirer',
      accept: () =>
        this.run(
          this.inviteesClient.delete_invitees(
            this.store.editionId(),
            new InviteeIdsRequest({ invitee_ids: inviteeIds }),
          ),
          ({ deleted }) => ({
            summary: plural(deleted, 'personne retirée', 'personnes retirées'),
          }),
        ),
    });
  }
}
