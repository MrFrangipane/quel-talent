import {
  Component,
  computed,
  DestroyRef,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ConfirmationService, MenuItem } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { InputNumberModule } from 'primeng/inputnumber';
import { MenuModule } from 'primeng/menu';
import { TooltipModule } from 'primeng/tooltip';

import {
  AttendeesClient,
  EditionResponse,
  InviteesClient,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { Messages } from '../../core/messages.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { askConfirmation } from '../../core/utils/confirm';
import { downloadFile } from '../../core/utils/files';
import { plural } from '../../core/utils/plural';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { SuppressionsDialogComponent } from '../mailing/contacts/suppressions-dialog.component';
import { MailSelectionStore } from '../mailing/mail-selection.store';
import { HolderLinkDialogComponent } from './holder-link-dialog.component';
import { InviteeEditDialogComponent } from './invitee-edit-dialog.component';
import { InviteeGroupDialogComponent } from './invitee-group-dialog.component';
import { InviteeImportDialogComponent } from './invitee-import-dialog.component';
import { InviteeLinkDialogComponent } from './invitee-link-dialog.component';
import { PeopleActions } from './people-actions';
import { PeopleChecksComponent } from './people-checks.component';
import { PeopleEmails } from './people-emails';
import { PeopleFilters } from './people-filters';
import { PeopleFiltersComponent } from './people-filters.component';
import { PeopleSelection } from './people-selection';
import { PeopleSelectionBarComponent } from './people-selection-bar.component';
import { PeopleTableComponent } from './people-table.component';
import { PeopleTeams } from './people-teams';
import { PeopleStore } from './people.store';
import { TeamAssignments } from './team-assignments';
import { TemplatePickerComponent } from './template-picker.component';

/**
 * "Gérer un évènement" › Personnes: one row per person, invited, with a ticket, or both; their team, and what
 * they received. The invite list and the emails are for the communication role: the others see the ticket holders and teams.
 *
 * The parts share the services provided here: `PeopleStore` (the data), `PeopleFilters`, `PeopleSelection`,
 * and what can be done, in `PeopleTeams`, `PeopleEmails` and `PeopleActions` (invitees).
 */
@Component({
  selector: 'app-people-widget',
  providers: [
    PeopleStore,
    PeopleFilters,
    PeopleSelection,
    TeamAssignments,
    PeopleTeams,
    PeopleEmails,
    PeopleActions,
  ],
  imports: [
    FormsModule,
    RouterLink,
    ButtonModule,
    InputNumberModule,
    MenuModule,
    TooltipModule,
    LoadStateComponent,
    HolderLinkDialogComponent,
    InviteeEditDialogComponent,
    InviteeGroupDialogComponent,
    InviteeImportDialogComponent,
    InviteeLinkDialogComponent,
    SuppressionsDialogComponent,
    PeopleChecksComponent,
    PeopleFiltersComponent,
    PeopleSelectionBarComponent,
    PeopleTableComponent,
    TemplatePickerComponent,
  ],
  templateUrl: './people-widget.component.html',
})
export class PeopleWidgetComponent {
  readonly store = inject(PeopleStore);
  readonly filters = inject(PeopleFilters);
  readonly selection = inject(PeopleSelection);
  readonly teams = inject(PeopleTeams);
  readonly emails = inject(PeopleEmails);
  readonly actions = inject(PeopleActions);
  private readonly references = inject(ReferenceDataStore);
  private readonly authService = inject(AuthService);
  private readonly attendeesClient = inject(AttendeesClient);
  private readonly inviteesClient = inject(InviteesClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly selectionStore = inject(MailSelectionStore);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  /** The template emails are written with, kept in the page's address; none: chosen afterwards. */
  readonly templateId = input<number | null>(null);
  readonly templateIdChange = output<number | null>();

  /** The person whose details and actions are open. */
  readonly openKey = signal<string | null>(null);
  readonly importVisible = signal(false);
  readonly suppressionsVisible = signal(false);

  /** Teams are created and described in Contenu. */
  readonly contentParams = computed(() => ({
    edition_id: this.editionId(),
    dashboard_widget: 'content',
  }));
  /** Tickets against the edition's limit (information only: HelloAsso sells the tickets). */
  readonly capacity = computed(() => {
    const limit = this.edition().attendance_limit;
    if (!limit || !this.store.data()) return null;
    const tickets = this.store.ticketCount();
    const left = limit - tickets;
    const status =
      left > 0
        ? plural(left, 'place restante', 'places restantes')
        : left === 0
          ? 'complet'
          : `complet (+${-left})`;
    return { label: `${plural(tickets, 'billet')} / ${limit} places · ${status}`, over: -left };
  });

  readonly moreItems = computed<MenuItem[]>(() => {
    const items: MenuItem[] = [];
    if (this.authService.can(Permission.Export_attendees)) {
      items.push({
        label: 'Télécharger les participants (CSV)',
        icon: 'pi pi-download',
        command: () => this.downloadCsv(),
      });
    }
    if (this.store.managesInvitees()) {
      items.push(
        {
          label: 'Désinscrits',
          icon: 'pi pi-ban',
          command: () => this.suppressionsVisible.set(true),
        },
        {
          label: 'Vider la liste des invités',
          icon: 'pi pi-trash',
          styleClass: 'menu-item-danger',
          disabled: !this.store.invitedCount(),
          command: () => this.clear(),
        },
      );
    }
    return items;
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.messages.clearUndo());
    this.references.load();
    if (this.store.managesInvitees()) this.emails.loadTemplates();
    effect(() => this.emails.templateId.set(this.templateId()));
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      const edition = this.editionId();
      untracked(() => {
        this.messages.clearUndo();
        this.openKey.set(null);
        // Back from writing an email: the list is as it was left.
        const left = this.selectionStore.takeListState(edition);
        this.filters.restore(left?.filter);
        this.selection.restore(left?.selected);
        this.store.open(edition);
      });
    });
  }

  private downloadCsv(): void {
    this.attendeesClient.export_attendees_csv(this.editionId()).subscribe({
      next: (file) => downloadFile(file, `participants-${this.edition().name}.csv`),
      error: (error) => this.messages.error(error),
    });
  }

  private clear(): void {
    const edition = this.edition();
    const count = this.store.invitedCount();
    askConfirmation(this.confirmationService, {
      header: 'Vider la liste des invités',
      message: `Retirer les ${plural(count, 'invité')} de ${this.references.editionLabel(edition.id)} ? L'historique des envois est gardé ; les billets HelloAsso ne changent pas.`,
      danger: true,
      acceptLabel: 'Vider la liste',
      accept: () =>
        this.inviteesClient.delete_edition_invitees(edition.id).subscribe({
          next: () => this.store.load(),
          error: (error) => this.messages.error(error),
        }),
    });
  }
}
