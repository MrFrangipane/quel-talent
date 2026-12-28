import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MenuItem, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { IconFieldModule } from 'primeng/iconfield';
import { InputIconModule } from 'primeng/inputicon';
import { InputTextModule } from 'primeng/inputtext';
import { MenuModule } from 'primeng/menu';
import { MultiSelectModule } from 'primeng/multiselect';
import { ProgressBarModule } from 'primeng/progressbar';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';
import { CheckboxModule } from 'primeng/checkbox';
import { InputNumberModule } from 'primeng/inputnumber';
import { Observable, forkJoin } from 'rxjs';

import {
  ContactState,
  InviteHoldersRequest,
  InviteeIdsRequest,
  InviteeResponse,
  InviteesChangedResponse,
  InviteesDeclinedRequest,
  InviteesGroupRequest,
  InviteesClient,
  InviteesResponse,
  MailCampaignsClient,
  MailContactResponse,
  MailContactsResponse,
  OccurrenceResponse,
  StaffFilter,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { plural } from '../mailing-model';
import { MailSelection, MailSelectionStore } from '../mail-selection.store';
import { describeAudience, toSelectionFilter } from '../send/send-model';
import {
  CONTACT_STATUS,
  ContactFilter,
  EMPTY_CONTACT_FILTER,
  NO_TEAM,
  StatusFilter,
  contactCounts,
  filterContacts,
  reachable,
  toContactsRecipientFilter,
  isDeclined,
  isWaiting,
  receivedSummary,
  statusLabel,
} from './contacts-model';
import { InviteeEditDialogComponent } from './invitee-edit-dialog.component';
import { GroupRequest, InviteeGroupDialogComponent } from './invitee-group-dialog.component';
import { InviteeImportDialogComponent } from './invitee-import-dialog.component';
import { InviteeLinkDialogComponent } from './invitee-link-dialog.component';
import { SuppressionsDialogComponent } from './suppressions-dialog.component';

/** Some people (the selection, or one row) and the ids each action would apply to among them. */
interface ActionTargets {
  contacts: MailContactResponse[];
  /** Those on the invite list. */
  inviteeIds: number[];
  /** Attendee ids of the ticket holders who can join it. */
  addable: string[];
  toWaitlist: number[];
  offWaitlist: number[];
  toDecline: number[];
  undecline: number[];
  offerable: number[];
}

function countSuffix(ids: number[], counted: boolean): string {
  return counted ? ` (${ids.length})` : '';
}

function changedMessage({ changed }: InviteesChangedResponse): { summary: string } {
  return { summary: plural(changed, 'personne modifiée', 'personnes modifiées') };
}

/** "Gérer un évènement" › Invités: the invite list, the ticket holders nobody invited, what each received. */
@Component({
  selector: 'app-invitees-widget',
  imports: [
    FormsModule,
    ButtonModule,
    CheckboxModule,
    IconFieldModule,
    InputIconModule,
    InputNumberModule,
    InputTextModule,
    MenuModule,
    MultiSelectModule,
    ProgressBarModule,
    SelectModule,
    TableModule,
    TagModule,
    TooltipModule,
    InviteeEditDialogComponent,
    InviteeGroupDialogComponent,
    InviteeImportDialogComponent,
    InviteeLinkDialogComponent,
    SuppressionsDialogComponent,
  ],
  template: `
    <div class="flex flex-column gap-3">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <div class="flex flex-column gap-1">
          <span class="text-color-secondary text-sm">
            Les invités de l'édition, les billets HelloAsso et ce que chacun a reçu.
          </span>
          @if (capacity(); as capacity) {
            <span class="text-sm font-semibold" [class.text-red-600]="capacity.over > 0">
              {{ capacity.label }}
            </span>
          }
        </div>
        <div class="flex gap-2">
          <p-button
            label="Ajouter des invités"
            icon="pi pi-user-plus"
            (onClick)="importVisible.set(true)"
          />
          <p-button
            icon="pi pi-ellipsis-v"
            severity="secondary"
            [outlined]="true"
            ariaLabel="Plus d'actions"
            (onClick)="moreMenu.toggle($event)"
          />
          <p-menu #moreMenu [model]="moreItems()" [popup]="true" appendTo="body" />
        </div>
      </div>

      <div
        class="flex flex-wrap align-items-center gap-2"
        role="group"
        aria-label="Filtrer par statut"
      >
        <span class="text-sm text-color-secondary mr-1">{{ totalLabel() }}</span>
        @for (chip of countChips(); track chip.value) {
          <button
            type="button"
            class="count-chip"
            [class.count-chip--active]="status() === chip.value"
            [attr.aria-pressed]="status() === chip.value"
            [attr.aria-label]="chip.ariaLabel"
            (click)="toggleStatus(chip.value)"
          >
            <p-tag [severity]="chip.severity" [value]="chip.label" />
          </button>
        }
      </div>

      <div class="flex flex-wrap align-items-center gap-2">
        @if (groups().length) {
          <p-multiselect
            [options]="groups()"
            [ngModel]="groupFilter()"
            (ngModelChange)="groupFilter.set($event)"
            placeholder="Tous les groupes"
            [showClear]="true"
            size="small"
            appendTo="body"
          />
        }
        @if (series().length) {
          <p-select
            [options]="series()"
            [ngModel]="notReceivedSeriesId()"
            (ngModelChange)="notReceivedSeriesId.set($event)"
            [optionLabel]="'template_name'"
            optionValue="id"
            [showClear]="true"
            placeholder="N'a pas reçu…"
            size="small"
            appendTo="body"
          />
        }
        @if (teamChoices().length) {
          <p-multiselect
            [options]="teamChoices()"
            optionLabel="label"
            optionValue="value"
            [ngModel]="teamFilter()"
            (ngModelChange)="teamFilter.set($event)"
            placeholder="Toutes les équipes"
            [showClear]="true"
            size="small"
            appendTo="body"
          />
        }
        @if (hasStaff()) {
          <p-select
            [options]="staffChoices"
            optionLabel="label"
            optionValue="value"
            [ngModel]="staffFilter()"
            (ngModelChange)="staffFilter.set($event)"
            ariaLabel="Staff"
            size="small"
            appendTo="body"
          />
        }
        @if (optionChoices().length) {
          <p-multiselect
            [options]="optionChoices()"
            [ngModel]="optionFilter()"
            (ngModelChange)="optionFilter.set($event)"
            placeholder="Toutes les options"
            [showClear]="true"
            size="small"
            appendTo="body"
          />
        }
        <p-iconfield class="flex-1" style="min-width: 12rem">
          <p-inputicon styleClass="pi pi-search" />
          <input
            pInputText
            type="search"
            pSize="small"
            class="w-full"
            placeholder="Nom ou email"
            [ngModel]="search()"
            (ngModelChange)="search.set($event)"
          />
        </p-iconfield>
        <!-- The one way to start an email: to what the list shows (or, ticked, see the bar below). -->
        @if (!selectedCount()) {
          <p-button
            [label]="writeLabel()"
            icon="pi pi-envelope"
            size="small"
            [disabled]="!writable().length"
            [pTooltip]="writeTooltip()"
            tooltipPosition="bottom"
            (onClick)="emailShown()"
          />
        }
      </div>

      @if (status() === 'waitlist' && firstWaiting().length) {
        <div class="flex flex-wrap align-items-center gap-2 text-sm">
          <span>Sélectionner les</span>
          <p-inputnumber
            [ngModel]="firstCount()"
            (ngModelChange)="firstCount.set($event ?? 1)"
            [min]="1"
            [max]="firstWaiting().length"
            [showButtons]="true"
            size="small"
            inputStyleClass="w-6rem"
            ariaLabel="Nombre de personnes en attente à sélectionner"
          />
          <span>premiers en attente</span>
          <p-button
            label="Sélectionner"
            icon="pi pi-check-square"
            severity="secondary"
            [outlined]="true"
            size="small"
            (onClick)="selectFirst()"
          />
        </div>
      }

      @if (loading() && !contacts().length) {
        <p-progressbar mode="indeterminate" style="height: 0.25rem" />
      }

      <p-table
        [value]="filtered()"
        [paginator]="filtered().length > 50"
        [rows]="50"
        [rowHover]="true"
        [scrollable]="true"
        dataKey="contact_key"
        styleClass="text-sm"
      >
        <ng-template #header>
          <tr>
            <th style="width: 3rem">
              @if (filtered().length) {
                <p-checkbox
                  [binary]="true"
                  [ngModel]="allSelected()"
                  [indeterminate]="selectedCount() > 0 && !allSelected()"
                  (ngModelChange)="selectAll($event)"
                  ariaLabel="Sélectionner toutes les personnes affichées"
                  [pTooltip]="'Toutes les personnes affichées (' + filtered().length + ')'"
                />
              }
            </th>
            @if (showPosition()) {
              <th>N°</th>
            }
            <th>Nom</th>
            <th class="hidden md:table-cell">Statut</th>
            <th>Groupe</th>
            @if (hasTeams()) {
              <th>Équipe</th>
            }
            @if (series().length) {
              <th class="text-center" [pTooltip]="receivedHeaderTooltip()" tooltipPosition="top">
                Reçu
              </th>
            }
            <th pFrozenColumn alignFrozen="right" style="width: 3.5rem"></th>
          </tr>
        </ng-template>
        <ng-template #body let-contact>
          <tr>
            <td>
              <p-checkbox
                [binary]="true"
                [ngModel]="selected().has(contact.contact_key)"
                (ngModelChange)="toggle(contact, $event)"
                [ariaLabel]="'Sélectionner ' + (contact.full_name || contact.email)"
              />
            </td>
            @if (showPosition()) {
              <td>{{ contact.waitlist_position ?? '—' }}</td>
            }
            <td>
              <div class="white-space-nowrap">
                {{ contact.full_name || '—' }}
                @if (contact.unsubscribed) {
                  <p-tag value="Désinscrit" severity="danger" styleClass="ml-1" />
                }
              </div>
              <div class="text-xs text-color-secondary white-space-nowrap">{{ contact.email }}</div>
              <!-- Narrow screens: the status under the name, where it stays in view. -->
              <div class="md:hidden mt-1">
                <p-tag [value]="statusText(contact)" [severity]="statusSeverity(contact)" />
              </div>
            </td>
            <td class="hidden md:table-cell white-space-nowrap">
              <p-tag [value]="statusText(contact)" [severity]="statusSeverity(contact)" />
            </td>
            <td class="white-space-nowrap">{{ contact.group || '—' }}</td>
            @if (hasTeams()) {
              <td class="white-space-nowrap">{{ contact.team_name ?? '—' }}</td>
            }
            @if (series().length) {
              @let received = receivedOf(contact);
              <td class="text-center white-space-nowrap" [pTooltip]="received.tooltip">
                <span [class.text-color-secondary]="!received.received">
                  {{ received.received }} / {{ series().length }}
                </span>
                @if (received.failed) {
                  <i
                    class="pi pi-exclamation-circle text-red-500 ml-1"
                    [attr.aria-label]="plural(received.failed, 'échec')"
                  ></i>
                }
              </td>
            }
            <td pFrozenColumn alignFrozen="right" class="text-right">
              <p-button
                icon="pi pi-ellipsis-h"
                severity="secondary"
                [text]="true"
                [rounded]="true"
                [ariaLabel]="'Actions pour ' + (contact.full_name || contact.email)"
                (onClick)="openRowMenu(contact, rowMenu, $event)"
              />
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td [attr.colspan]="columnCount()" class="font-italic text-color-secondary">
              @if (contacts().length) {
                Personne ne correspond à ces filtres.
              } @else {
                Personne pour l'instant : ajoutez des invités, ou liez l'édition à un évènement
                HelloAsso.
              }
            </td>
          </tr>
        </ng-template>
      </p-table>
      <p-menu #rowMenu [model]="rowItems()" [popup]="true" appendTo="body" />

      @if (selectedCount()) {
        <div
          class="selection-bar flex flex-column gap-2 p-2 border-round surface-100"
          role="region"
          aria-label="Sélection"
        >
          <div class="flex flex-wrap align-items-center gap-2">
            <span class="font-semibold text-sm">
              {{ plural(selectedCount(), 'personne sélectionnée', 'personnes sélectionnées') }}
            </span>
            <p-button
              label="Désélectionner"
              severity="secondary"
              [text]="true"
              size="small"
              (onClick)="selected.set(emptySelection)"
            />
          </div>
          <div class="flex flex-wrap align-items-center gap-2">
            <p-button
              [label]="'Envoyer un email (' + selectedCount() + ')'"
              icon="pi pi-envelope"
              size="small"
              (onClick)="emailTo(bulk())"
            />
            @if (bulk().inviteeIds.length) {
              <p-button
                [label]="'Changer le groupe (' + bulk().inviteeIds.length + ')…'"
                icon="pi pi-tag"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="changeGroup(bulk())"
              />
            }
            @if (bulk().addable.length) {
              <p-button
                [label]="'Ajouter aux invités (' + bulk().addable.length + ')…'"
                icon="pi pi-user-plus"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="addToInvitees(bulk())"
              />
            }
            @if (bulk().toDecline.length) {
              <p-button
                [label]="'Ne vient pas (' + bulk().toDecline.length + ')'"
                icon="pi pi-user-minus"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="changeState('decline', bulk().toDecline)"
              />
            }
            @if (bulkMoreItems().length) {
              <p-button
                label="Plus"
                icon="pi pi-ellipsis-h"
                severity="secondary"
                [outlined]="true"
                size="small"
                ariaLabel="Plus d'actions sur la sélection"
                [disabled]="busy()"
                (onClick)="bulkMenu.toggle($event)"
              />
            }
            <p-menu #bulkMenu [model]="bulkMoreItems()" [popup]="true" appendTo="body" />
          </div>
        </div>
      }
    </div>

    <app-invitee-import-dialog
      [(visible)]="importVisible"
      [occurrenceId]="occurrence().id"
      [groups]="groups()"
      (imported)="load()"
    />
    <app-invitee-edit-dialog [(invitee)]="editing" (saved)="load()" />
    <app-invitee-group-dialog
      [(request)]="grouping"
      [groups]="groups()"
      [saving]="busy()"
      (applied)="applyGroup($event)"
    />
    <app-invitee-link-dialog
      [(invitee)]="linking"
      [uninvitedHolders]="invitees()?.uninvited_holders ?? []"
      (saved)="load()"
    />
    <app-suppressions-dialog [(visible)]="suppressionsVisible" (changed)="load()" />
  `,
  styles: `
    .count-chip {
      padding: 0;
      border: 2px solid transparent;
      border-radius: 8px;
      background: none;
      cursor: pointer;
      display: inline-flex;
    }
    .count-chip:hover {
      filter: brightness(0.95);
    }
    .count-chip:focus-visible {
      outline: 2px solid var(--p-primary-color);
      outline-offset: 1px;
    }
    .count-chip--active {
      border-color: var(--p-text-color);
    }
    /* Under the table and kept on screen: appearing does not move the rows being ticked. */
    .selection-bar {
      position: sticky;
      bottom: 0.5rem;
      z-index: 2;
      box-shadow: 0 2px 12px rgb(0 0 0 / 15%);
    }
  `,
})
export class InviteesWidgetComponent {
  readonly references = inject(ReferenceDataStore);
  private readonly campaignsClient = inject(MailCampaignsClient);
  private readonly inviteesClient = inject(InviteesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly selectionStore = inject(MailSelectionStore);

  readonly plural = plural;
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);

  readonly data = signal<MailContactsResponse | null>(null);
  readonly invitees = signal<InviteesResponse | null>(null);
  readonly loading = signal(false);

  readonly status = signal<StatusFilter | null>(null);
  readonly groupFilter = signal<string[]>([]);
  readonly notReceivedSeriesId = signal<number | null>(null);
  readonly search = signal('');
  readonly teamFilter = signal<number[]>([]);
  readonly staffFilter = signal<StaffFilter>(StaffFilter.All);
  readonly optionFilter = signal<string[]>([]);
  readonly staffChoices = [
    { label: 'Staff et non-staff', value: StaffFilter.All },
    { label: 'Staff seulement', value: StaffFilter.Only },
    { label: 'Sans le staff', value: StaffFilter.Exclude },
  ];

  /** Contacts (contact keys) picked to act on together. */
  readonly emptySelection: ReadonlySet<string> = new Set();
  readonly selected = signal<ReadonlySet<string>>(this.emptySelection);
  readonly busy = signal(false);
  readonly firstCount = signal(1);
  readonly rowItems = signal<MenuItem[]>([]);

  readonly importVisible = signal(false);
  readonly suppressionsVisible = signal(false);
  readonly editing = signal<InviteeResponse | null>(null);
  readonly linking = signal<InviteeResponse | null>(null);
  readonly grouping = signal<GroupRequest | null>(null);

  readonly contacts = computed(() => this.data()?.contacts ?? []);
  /** Oldest first, so the columns read in the order the emails went out. */
  readonly series = computed(() => [...(this.data()?.series ?? [])].reverse());
  readonly groups = computed(() => this.invitees()?.groups ?? []);
  readonly counts = computed(() => contactCounts(this.contacts()));
  /** The totals, each a shortcut for the status filter (click again to turn it off). */
  readonly totalLabel = computed(() => plural(this.contacts().length, 'personne'));
  /** One chip per status (each person is in exactly one), then the unsubscribed; click to filter. */
  readonly countChips = computed(() => {
    const counts = this.counts();
    const chips: {
      value: StatusFilter;
      label: string;
      severity: 'secondary' | 'success' | 'info' | 'warn' | 'danger' | 'contrast';
      always?: boolean;
    }[] = [
      { value: 'ticket', label: `${counts.ticket} avec billet`, severity: 'success', always: true },
      {
        value: 'no_ticket',
        label: `${counts.no_ticket} sans billet`,
        severity: 'info',
        always: true,
      },
      { value: 'waitlist', label: `${counts.waitlist} en attente`, severity: 'contrast' },
      {
        value: 'declined',
        label: `${counts.declined} ne ${counts.declined > 1 ? 'viennent' : 'vient'} pas`,
        severity: 'secondary',
      },
      {
        value: 'uninvited',
        label: plural(counts.uninvited, 'billet non invité', 'billets non invités'),
        severity: 'warn',
      },
      {
        value: 'unsubscribed',
        label: plural(counts.unsubscribed, 'désinscrit'),
        severity: 'danger',
      },
    ];
    // A status nobody is in: no chip, unless it is the filter in use.
    return chips
      .filter((chip) => chip.always || counts[chip.value] || this.status() === chip.value)
      .map((chip) => ({ ...chip, ariaLabel: `Afficher : ${chip.label}` }));
  });
  private readonly contactFilter = computed<ContactFilter>(() => ({
    status: this.status(),
    groups: this.groupFilter(),
    notReceivedSeriesId: this.notReceivedSeriesId(),
    search: this.search(),
    teamIds: this.teamFilter(),
    staff: this.staffFilter(),
    options: this.optionFilter(),
  }));
  readonly filtered = computed(() => filterContacts(this.contacts(), this.contactFilter()));
  /** Team, staff and option filters: only when someone has a team, is staff, paid an option. */
  private readonly teamNames = computed(
    () =>
      new Map(
        this.contacts()
          .filter((contact) => contact.team_id != null)
          .map((contact) => [contact.team_id!, contact.team_name ?? '']),
      ),
  );
  readonly teamChoices = computed(() => {
    const teams = [...this.teamNames()]
      .map(([value, label]) => ({ value, label }))
      .sort((a, b) => a.label.localeCompare(b.label, 'fr'));
    return teams.length ? [...teams, { value: NO_TEAM, label: 'Sans équipe' }] : [];
  });
  readonly hasStaff = computed(() => this.contacts().some((contact) => contact.is_staff));
  readonly optionChoices = computed(() =>
    [...new Set(this.contacts().flatMap((contact) => contact.options))].sort((a, b) =>
      a.localeCompare(b, 'fr'),
    ),
  );
  /** Who an email to the list as shown would reach. */
  readonly writable = computed(() => reachable(this.filtered()));
  readonly writeLabel = computed(() => `Écrire à ${plural(this.writable().length, 'personne')}`);
  readonly writeTooltip = computed(() => {
    const left = this.filtered().length - this.writable().length;
    const base = 'Un email aux personnes affichées (cochez-en pour en choisir certaines).';
    if (!left) return base;
    return left > 1
      ? `${base} ${left} personnes exclues (ne viennent pas ou désinscrites).`
      : `${base} 1 personne exclue (ne vient pas ou désinscrite).`;
  });
  private readonly inviteeById = computed(
    () => new Map((this.invitees()?.invitees ?? []).map((invitee) => [invitee.id, invitee])),
  );
  readonly showPosition = computed(() => this.status() === 'waitlist');
  readonly hasTeams = computed(() => this.contacts().some((contact) => !!contact.team_name));
  readonly columnCount = computed(
    () =>
      5 +
      (this.showPosition() ? 1 : 0) +
      (this.hasTeams() ? 1 : 0) +
      (this.series().length ? 1 : 0),
  );
  readonly invitedCount = computed(() => this.invitees()?.invitees.length ?? 0);
  readonly receivedHeaderTooltip = computed(
    () =>
      `Envois reçus : ${this.series()
        .map((s) => s.template_name)
        .join(' · ')}`,
  );
  readonly selectedCount = computed(() => this.selected().size);
  readonly allSelected = computed(() => {
    const rows = this.filtered();
    return rows.length > 0 && rows.every((contact) => this.selected().has(contact.contact_key));
  });
  private readonly selectedContacts = computed(() => {
    const keys = this.selected();
    return this.contacts().filter((contact) => keys.has(contact.contact_key));
  });
  readonly bulk = computed(() => this.targetsOf(this.selectedContacts()));
  /** The selection's less common actions, behind "Plus": the same as in the menu of a row. */
  readonly bulkMoreItems = computed<MenuItem[]>(() => {
    const targets = this.bulk();
    const items = this.stateItems(targets, true);
    if (targets.undecline.length) items.push(this.undeclineItem(targets, true));
    if (targets.inviteeIds.length) {
      if (items.length) items.push({ separator: true });
      items.push(this.removeItem(targets, true));
    }
    return items;
  });
  /** On the waiting list and not offered a place yet, in order. */
  readonly firstWaiting = computed(() =>
    this.filtered().filter((contact) => contact.state === ContactState.Waitlisted),
  );
  /** Tickets against the edition's limit (information only: HelloAsso sells the tickets). */
  readonly capacity = computed(() => {
    const limit = this.occurrence().attendance_limit;
    const invitees = this.invitees();
    if (!limit || !invitees) return null;
    const tickets = new Set([
      ...invitees.invitees.flatMap((invitee) => invitee.tickets.map((t) => t.attendee_id)),
      ...invitees.uninvited_holders.map((holder) => holder.attendee_id),
    ]).size;
    const left = limit - tickets;
    const status =
      left > 0
        ? plural(left, 'place restante', 'places restantes')
        : left === 0
          ? 'complet'
          : `complet (+${-left})`;
    return { label: `${plural(tickets, 'billet')} / ${limit} places · ${status}`, over: -left };
  });
  private readonly invitedEmails = computed(
    () => new Set((this.invitees()?.invitees ?? []).map((invitee) => invitee.email)),
  );

  readonly moreItems = computed<MenuItem[]>(() => [
    {
      label: 'Désinscrits',
      icon: 'pi pi-ban',
      command: () => this.suppressionsVisible.set(true),
    },
    {
      label: 'Vider la liste des invités',
      icon: 'pi pi-trash',
      styleClass: 'menu-item-danger',
      disabled: !this.invitedCount(),
      command: () => this.clear(),
    },
  ]);

  constructor() {
    this.references.load();
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      const occurrence = this.occurrenceId();
      untracked(() => {
        this.data.set(null);
        this.invitees.set(null);
        // Back from writing an email: the list is as it was left.
        const left = this.selectionStore.takeListState(occurrence);
        const filter = left?.filter ?? {
          ...EMPTY_CONTACT_FILTER,
          status: this.status(),
          search: this.search(),
        };
        this.status.set(filter.status);
        this.search.set(filter.search);
        this.groupFilter.set(filter.groups);
        this.notReceivedSeriesId.set(filter.notReceivedSeriesId);
        this.teamFilter.set(filter.teamIds);
        this.staffFilter.set(filter.staff);
        this.optionFilter.set(filter.options);
        this.selected.set(left?.selected ?? this.emptySelection);
        if (occurrence) this.load();
      });
    });
  }

  statusSeverity(contact: MailContactResponse) {
    return CONTACT_STATUS[contact.state].severity;
  }

  statusText(contact: MailContactResponse): string {
    return statusLabel(contact);
  }

  receivedOf(contact: MailContactResponse) {
    return receivedSummary(contact, this.series());
  }

  isEmailInvited(contact: MailContactResponse): boolean {
    return this.invitedEmails().has(contact.email);
  }

  edit(contact: MailContactResponse): void {
    this.editing.set(this.inviteeOf(contact));
  }

  link(contact: MailContactResponse): void {
    this.linking.set(this.inviteeOf(contact));
  }

  /** Takes one or several invitees off the list, once confirmed. */
  remove({ contacts, inviteeIds }: ActionTargets): void {
    const several = inviteeIds.length > 1;
    const [first] = contacts.filter((contact) => contact.invitee_id);
    const who = several ? `${inviteeIds.length} personnes` : first.full_name || first.email;
    this.confirmationService.confirm({
      header: 'Retirer de la liste',
      message: `Retirer ${who} des invités ? L'historique des envois est gardé ; les billets HelloAsso ne changent pas.`,
      icon: 'pi pi-trash',
      acceptLabel: several ? `Retirer ${who}` : 'Retirer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.run(
          this.inviteesClient.delete_invitees(
            this.occurrenceId(),
            new InviteeIdsRequest({ invitee_ids: inviteeIds }),
          ),
          ({ deleted }) => ({
            summary: plural(deleted, 'personne retirée', 'personnes retirées'),
          }),
        ),
    });
  }

  toggleStatus(value: StatusFilter): void {
    this.status.set(this.status() === value ? null : value);
  }

  /** A ticket holder nobody invited, whose email is not on the list either. */
  isAddable(contact: MailContactResponse): boolean {
    return !contact.invitee_id && !!contact.attendee_id && !this.isEmailInvited(contact);
  }

  toggle(contact: MailContactResponse, checked: boolean): void {
    const next = new Set(this.selected());
    if (checked) next.add(contact.contact_key);
    else next.delete(contact.contact_key);
    this.selected.set(next);
  }

  /** Every row the filters show, on all pages (not only the one on screen). */
  selectAll(checked: boolean): void {
    const next = new Set(this.selected());
    for (const contact of this.filtered()) {
      if (checked) next.add(contact.contact_key);
      else next.delete(contact.contact_key);
    }
    this.selected.set(next);
  }

  /** The next people in line, to offer them a place. */
  selectFirst(): void {
    const keys = this.firstWaiting()
      .slice(0, this.firstCount())
      .map((contact) => contact.contact_key);
    this.selected.set(new Set(keys));
  }

  openRowMenu(
    contact: MailContactResponse,
    menu: { toggle: (event: Event) => void },
    event: Event,
  ): void {
    this.rowItems.set(this.rowMenuItems(contact));
    menu.toggle(event);
  }

  /** What each action would apply to among some people: the selection, or one row. */
  private targetsOf(contacts: MailContactResponse[]): ActionTargets {
    const invitees = contacts.filter((contact) => !!contact.invitee_id);
    const ids = (rows: MailContactResponse[]) => rows.map((contact) => contact.invitee_id!);
    return {
      contacts,
      inviteeIds: ids(invitees),
      addable: contacts.filter((contact) => this.isAddable(contact)).map((c) => c.attendee_id!),
      toWaitlist: ids(invitees.filter((c) => !c.has_ticket && !isWaiting(c))),
      offWaitlist: ids(invitees.filter((c) => isWaiting(c))),
      toDecline: ids(invitees.filter((c) => !isDeclined(c))),
      undecline: ids(invitees.filter((c) => isDeclined(c))),
      offerable: ids(invitees.filter((c) => !c.has_ticket && !isDeclined(c))),
    };
  }

  /** The bar's actions for one person, plus those that only make sense for one. */
  private rowMenuItems(contact: MailContactResponse): MenuItem[] {
    const targets = this.targetsOf([contact]);
    const email: MenuItem = {
      label: 'Envoyer un email',
      icon: 'pi pi-envelope',
      command: () => this.emailTo(targets),
    };
    if (!contact.invitee_id) {
      return [
        email,
        targets.addable.length
          ? {
              label: 'Ajouter aux invités…',
              icon: 'pi pi-user-plus',
              command: () => this.addToInvitees(targets),
            }
          : {
              label: 'Email déjà invité : liez cet invité au billet',
              icon: 'pi pi-info-circle',
              disabled: true,
            },
      ];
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
        command: () => this.edit(contact),
      },
      { label: 'Lier à un billet…', icon: 'pi pi-ticket', command: () => this.link(contact) },
      { separator: true },
      ...this.stateItems(targets),
      targets.undecline.length
        ? this.undeclineItem(targets)
        : {
            label: 'Ne vient pas',
            icon: 'pi pi-user-minus',
            command: () => this.changeState('decline', targets.toDecline),
          },
      { separator: true },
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
          this.occurrenceId(),
          new InviteesGroupRequest({ invitee_ids: request.inviteeIds, group }),
        ),
        changedMessage,
      );
      return;
    }
    this.run(
      this.inviteesClient.invite_holders(
        this.occurrenceId(),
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
  changeState(
    action: 'join' | 'leave' | 'offered' | 'decline' | 'undecline',
    inviteeIds: number[],
  ): void {
    if (!inviteeIds.length || this.busy()) return;
    if (action === 'decline') {
      const holders = this.contacts().filter(
        (c) => c.has_ticket && c.invitee_id && inviteeIds.includes(c.invitee_id),
      ).length;
      const who = inviteeIds.length > 1 ? `Ces ${inviteeIds.length} personnes` : 'Cette personne';
      const refund =
        inviteeIds.length === 1 && holders
          ? ' Son billet est à rembourser dans HelloAsso pour libérer la place.'
          : holders
            ? ` ${plural(holders, 'personne a', 'personnes ont')} un billet : à rembourser dans HelloAsso pour libérer la place.`
            : '';
      this.confirmationService.confirm({
        header: 'Ne vient pas',
        message: `${who} ne recevr${inviteeIds.length > 1 ? 'ont' : 'a'} plus aucun email de l'édition.${refund}`,
        icon: 'pi pi-user-minus',
        acceptLabel: 'Confirmer',
        rejectLabel: 'Annuler',
        accept: () => this.applyState(action, inviteeIds),
      });
      return;
    }
    this.applyState(action, inviteeIds);
  }

  private applyState(
    action: 'join' | 'leave' | 'offered' | 'decline' | 'undecline',
    inviteeIds: number[],
  ): void {
    const occurrenceId = this.occurrenceId();
    const ids = new InviteeIdsRequest({ invitee_ids: inviteeIds });
    const requests: Record<typeof action, () => Observable<InviteesChangedResponse>> = {
      join: () => this.inviteesClient.join_waitlist(occurrenceId, ids),
      leave: () => this.inviteesClient.leave_waitlist(occurrenceId, ids),
      offered: () => this.inviteesClient.mark_offered(occurrenceId, ids),
      decline: () =>
        this.inviteesClient.set_declined(
          occurrenceId,
          new InviteesDeclinedRequest({ invitee_ids: inviteeIds, declined: true }),
        ),
      undecline: () =>
        this.inviteesClient.set_declined(
          occurrenceId,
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
    this.busy.set(true);
    request.subscribe({
      next: (result) => {
        this.busy.set(false);
        this.grouping.set(null);
        this.selected.set(this.emptySelection);
        const { summary, detail } = message(result);
        // A detail says what was left aside: it stays longer.
        this.messageService.add({
          severity: detail ? 'warn' : 'success',
          summary,
          detail,
          life: detail ? 8000 : 3000,
        });
        this.load();
      },
      error: (error) => {
        this.busy.set(false);
        this.error(error);
      },
    });
  }

  /** Opens a new campaign for exactly these people. */
  emailTo({ contacts, offerable }: ActionTargets): void {
    const keys = contacts.map((contact) => contact.contact_key);
    this.writeTo({
      occurrenceId: this.occurrenceId(),
      filter: toSelectionFilter(this.occurrenceId(), keys),
      description: plural(keys.length, 'personne choisie', 'personnes choisies'),
      offerableInviteeIds: offerable,
    });
  }

  /**
   * Opens a new campaign for what the list shows. Its filters go with the campaign, so that
   * "send to the new ones" later reaches whoever matches them by then; a search cannot be kept,
   * so the people found are sent to by name.
   */
  emailShown(): void {
    const occurrenceId = this.occurrenceId();
    const shown = this.writable();
    if (!shown.length) return;
    const filter =
      toContactsRecipientFilter(occurrenceId, this.contactFilter()) ??
      toSelectionFilter(
        occurrenceId,
        shown.map((contact) => contact.contact_key),
      );
    // Offering places is for the waiting list; elsewhere nobody is marked by surprise.
    const offerable =
      this.status() === 'waitlist'
        ? shown.filter((c) => c.invitee_id != null && !c.has_ticket).map((c) => c.invitee_id!)
        : [];
    this.writeTo({
      occurrenceId,
      filter,
      description: describeAudience(filter, this.teamNames()),
      offerableInviteeIds: offerable,
    });
  }

  private writeTo(selection: MailSelection): void {
    this.selectionStore.set(selection, {
      filter: this.contactFilter(),
      selected: this.selected(),
    });
    this.router.navigate(['/mailing/new']);
  }

  load(): void {
    const occurrence = this.occurrence();
    if (!occurrence) return;
    this.loading.set(true);
    forkJoin({
      contacts: this.campaignsClient.get_mail_contacts(occurrence.id),
      invitees: this.inviteesClient.get_invitees(occurrence.id),
    }).subscribe({
      next: ({ contacts, invitees }) => {
        if (this.occurrence()?.id !== occurrence.id) return;
        this.loading.set(false);
        this.data.set(contacts);
        this.invitees.set(invitees);
        // Whoever left the list meanwhile is no longer selected.
        const keys = new Set(contacts.contacts.map((contact) => contact.contact_key));
        this.selected.update((selected) => new Set([...selected].filter((key) => keys.has(key))));
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private clear(): void {
    const occurrence = this.occurrence();
    if (!occurrence) return;
    const count = this.invitedCount();
    this.confirmationService.confirm({
      header: 'Vider la liste des invités',
      message: `Retirer les ${plural(count, 'invité')} de ${this.references.occurrenceLabel(occurrence.id)} ? L'historique des envois est gardé ; les billets HelloAsso ne changent pas.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Vider la liste',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.inviteesClient.delete_occurrence_invitees(occurrence.id).subscribe({
          next: () => this.load(),
          error: (error) => this.error(error),
        }),
    });
  }

  private inviteeOf(contact: MailContactResponse): InviteeResponse | null {
    return contact.invitee_id ? (this.inviteeById().get(contact.invitee_id) ?? null) : null;
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
