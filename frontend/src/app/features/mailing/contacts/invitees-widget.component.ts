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
  InviteesClient,
  InviteesResponse,
  MailCampaignsClient,
  MailContactResponse,
  MailContactsResponse,
  MailSeriesResponse,
  OccurrenceResponse,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { plural } from '../mailing-model';
import { MailSelectionStore } from '../mail-selection.store';
import {
  CONTACT_STATUS,
  STATUS_FILTER_OPTIONS,
  StatusFilter,
  contactCounts,
  filterContacts,
  isDeclined,
  isWaiting,
  SERIES_ICON,
  seriesStatus,
  statusLabel,
} from './contacts-model';
import { InviteeEditDialogComponent } from './invitee-edit-dialog.component';
import { InviteeImportDialogComponent } from './invitee-import-dialog.component';
import { InviteeLinkDialogComponent } from './invitee-link-dialog.component';
import { SuppressionsDialogComponent } from './suppressions-dialog.component';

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

      <div class="flex flex-wrap gap-2" role="group" aria-label="Filtrer par statut">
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
        <p-select
          [options]="statusOptions"
          [ngModel]="status()"
          (ngModelChange)="status.set($event)"
          optionLabel="label"
          optionValue="value"
          [showClear]="true"
          placeholder="Tous les statuts"
          size="small"
          appendTo="body"
        />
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
            <th>Email</th>
            <th>Groupe</th>
            <th>Statut</th>
            <th>Équipe</th>
            @for (s of series(); track s.id) {
              <th class="text-center" [pTooltip]="seriesTooltip(s)" tooltipPosition="top">
                <span class="white-space-nowrap">{{ shortName(s.template_name) }}</span>
              </th>
            }
            <th></th>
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
            <td class="white-space-nowrap">
              {{ contact.full_name || '—' }}
              @if (contact.unsubscribed) {
                <p-tag value="Désinscrit" severity="danger" styleClass="ml-1" />
              }
            </td>
            <td>{{ contact.email }}</td>
            <td class="white-space-nowrap">{{ contact.group || '—' }}</td>
            <td class="white-space-nowrap">
              <p-tag [value]="statusText(contact)" [severity]="statusSeverity(contact)" />
            </td>
            <td>{{ contact.team_name ?? '—' }}</td>
            @for (s of series(); track s.id) {
              @let delivery = deliveryOf(contact, s);
              <td class="text-center">
                @if (delivery) {
                  <i
                    [class]="seriesIcon[delivery].icon + ' ' + seriesIcon[delivery].color"
                    [pTooltip]="seriesIcon[delivery].label"
                    [attr.aria-label]="seriesIcon[delivery].label"
                  ></i>
                } @else {
                  <span class="text-color-secondary">—</span>
                }
              </td>
            }
            <td class="text-right white-space-nowrap">
              @if (contact.invitee_id) {
                <p-button
                  icon="pi pi-pencil"
                  severity="secondary"
                  [text]="true"
                  [rounded]="true"
                  ariaLabel="Modifier"
                  (onClick)="edit(contact)"
                />
                <p-button
                  icon="pi pi-ellipsis-h"
                  severity="secondary"
                  [text]="true"
                  [rounded]="true"
                  [ariaLabel]="'Actions pour ' + (contact.full_name || contact.email)"
                  (onClick)="openRowMenu(contact, rowMenu, $event)"
                />
              } @else {
                <p-button
                  icon="pi pi-user-plus"
                  severity="secondary"
                  [text]="true"
                  [rounded]="true"
                  ariaLabel="Ajouter aux invités"
                  [pTooltip]="inviteTooltip(contact)"
                  [disabled]="isEmailInvited(contact)"
                  (onClick)="invite(contact)"
                />
              }
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td
              [attr.colspan]="7 + series().length + (showPosition() ? 1 : 0)"
              class="font-italic text-color-secondary"
            >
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
              (onClick)="emailSelected()"
            />
            @if (bulk().toWaitlist.length) {
              <p-button
                [label]="bulkLabels().toWaitlist"
                icon="pi pi-hourglass"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="changeState('join', bulk().toWaitlist)"
              />
            }
            @if (bulk().offWaitlist.length) {
              <p-button
                [label]="bulkLabels().offWaitlist"
                icon="pi pi-times"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="changeState('leave', bulk().offWaitlist)"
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
            @if (bulk().undecline.length) {
              <p-button
                [label]="'Annuler « ne vient pas » (' + bulk().undecline.length + ')'"
                icon="pi pi-undo"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="busy()"
                (onClick)="changeState('undecline', bulk().undecline)"
              />
            }
          </div>
          @if (bulk().addable.length) {
            <div class="flex flex-wrap align-items-center gap-2">
              <input
                pInputText
                pSize="small"
                list="bulk-groups"
                maxlength="64"
                placeholder="Groupe (facultatif)"
                aria-label="Groupe des nouveaux invités"
                style="width: 12rem"
                [ngModel]="bulkGroup()"
                (ngModelChange)="bulkGroup.set($event)"
              />
              <datalist id="bulk-groups">
                @for (existing of groups(); track existing) {
                  <option [value]="existing"></option>
                }
              </datalist>
              <p-button
                [label]="'Ajouter aux invités (' + bulk().addable.length + ')'"
                icon="pi pi-user-plus"
                severity="secondary"
                [outlined]="true"
                size="small"
                [loading]="inviting()"
                (onClick)="inviteSelected()"
              />
            </div>
          }
        </div>
      }
    </div>

    <app-invitee-import-dialog
      [(visible)]="importVisible"
      [occurrenceId]="occurrence().id"
      [groups]="groups()"
      (imported)="load()"
    />
    <app-invitee-edit-dialog [(invitee)]="editing" [groups]="groups()" (saved)="load()" />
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
  readonly statusOptions = STATUS_FILTER_OPTIONS;
  readonly seriesIcon = SERIES_ICON;
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);

  readonly data = signal<MailContactsResponse | null>(null);
  readonly invitees = signal<InviteesResponse | null>(null);
  readonly loading = signal(false);

  readonly status = signal<StatusFilter | null>(null);
  readonly groupFilter = signal<string[]>([]);
  readonly notReceivedSeriesId = signal<number | null>(null);
  readonly search = signal('');

  /** Contacts (contact keys) picked to act on together. */
  readonly emptySelection: ReadonlySet<string> = new Set();
  readonly selected = signal<ReadonlySet<string>>(this.emptySelection);
  readonly bulkGroup = signal('');
  readonly inviting = signal(false);
  readonly busy = signal(false);
  readonly firstCount = signal(1);
  readonly rowItems = signal<MenuItem[]>([]);

  readonly importVisible = signal(false);
  readonly suppressionsVisible = signal(false);
  readonly editing = signal<InviteeResponse | null>(null);
  readonly linking = signal<InviteeResponse | null>(null);

  readonly contacts = computed(() => this.data()?.contacts ?? []);
  /** Oldest first, so the columns read in the order the emails went out. */
  readonly series = computed(() => [...(this.data()?.series ?? [])].reverse());
  readonly groups = computed(() => this.invitees()?.groups ?? []);
  readonly counts = computed(() => contactCounts(this.contacts()));
  /** The totals, each a shortcut for the status filter (click again to turn it off). */
  readonly countChips = computed(() => {
    const counts = this.counts();
    const chips: {
      value: StatusFilter;
      label: string;
      severity: 'secondary' | 'success' | 'info' | 'warn' | 'danger' | 'contrast';
      ariaLabel?: string;
      count: number;
    }[] = [
      { value: 'invited', label: plural(counts.invited, 'invité'), severity: 'secondary' },
      { value: 'with_ticket', label: `${counts.with_ticket} avec billet`, severity: 'success' },
      {
        value: 'without_ticket',
        label: `${counts.without_ticket} sans billet`,
        severity: 'info',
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
    ].map((chip) => ({ ...chip, count: counts[chip.value as StatusFilter] })) as typeof chips;
    for (const chip of chips) chip.ariaLabel = `Afficher : ${chip.label}`;
    // Optional states nobody is in: no tag, unless it is the filter in use.
    const optional: StatusFilter[] = ['waitlist', 'declined', 'unsubscribed'];
    return chips.filter(
      (chip) => !optional.includes(chip.value) || chip.count || this.status() === chip.value,
    );
  });
  readonly filtered = computed(() =>
    filterContacts(this.contacts(), {
      status: this.status(),
      groups: this.groupFilter(),
      notReceivedSeriesId: this.notReceivedSeriesId(),
      search: this.search(),
    }),
  );
  private readonly inviteeById = computed(
    () => new Map((this.invitees()?.invitees ?? []).map((invitee) => [invitee.id, invitee])),
  );
  readonly showPosition = computed(
    () => this.status() === 'waitlist' || this.status() === 'offered',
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
  /** What each bulk action would apply to among the selected people. */
  readonly bulk = computed(() => {
    const contacts = this.selectedContacts();
    const invitees = contacts.filter((contact) => !!contact.invitee_id);
    const ids = (rows: MailContactResponse[]) => rows.map((contact) => contact.invitee_id!);
    return {
      addable: contacts.filter((contact) => this.isAddable(contact)).map((c) => c.attendee_id!),
      toWaitlist: ids(invitees.filter((c) => !c.has_ticket && !isWaiting(c))),
      offWaitlist: ids(invitees.filter((c) => isWaiting(c))),
      toDecline: ids(invitees.filter((c) => !isDeclined(c))),
      undecline: ids(invitees.filter((c) => isDeclined(c))),
      offerable: ids(invitees.filter((c) => !c.has_ticket && !isDeclined(c))),
    };
  });
  readonly bulkLabels = computed(() => ({
    toWaitlist: `Mettre en liste d'attente (${this.bulk().toWaitlist.length})`,
    offWaitlist: `Retirer de la liste d'attente (${this.bulk().offWaitlist.length})`,
  }));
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
      styleClass: 'text-red-500',
      disabled: !this.counts().invited,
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
        this.groupFilter.set([]);
        this.notReceivedSeriesId.set(null);
        this.selected.set(this.emptySelection);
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

  deliveryOf(contact: MailContactResponse, series: MailSeriesResponse) {
    return seriesStatus(contact, series.id);
  }

  shortName(name: string): string {
    return name.length > 14 ? `${name.slice(0, 13)}…` : name;
  }

  seriesTooltip(series: MailSeriesResponse): string {
    const passes = series.pass_count > 1 ? ` · ${series.pass_count} passages` : '';
    return `${series.template_name}${passes}`;
  }

  isEmailInvited(contact: MailContactResponse): boolean {
    return this.invitedEmails().has(contact.email);
  }

  inviteTooltip(contact: MailContactResponse): string {
    return this.isEmailInvited(contact)
      ? `Son billet a été pris avec ${contact.email}, déjà sur la liste : liez plutôt cet invité au billet`
      : 'Ajouter aux invités';
  }

  edit(contact: MailContactResponse): void {
    this.editing.set(this.inviteeOf(contact));
  }

  link(contact: MailContactResponse): void {
    this.linking.set(this.inviteeOf(contact));
  }

  remove(contact: MailContactResponse): void {
    const invitee = this.inviteeOf(contact);
    if (!invitee) return;
    this.confirmationService.confirm({
      header: 'Retirer de la liste',
      message: `Retirer ${contact.full_name || contact.email} des invités ? Son historique d'envois est gardé.`,
      icon: 'pi pi-trash',
      acceptLabel: 'Retirer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.inviteesClient.delete_invitee(invitee.id).subscribe({
          next: () => this.load(),
          error: (error) => this.error(error),
        }),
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

  private rowMenuItems(contact: MailContactResponse): MenuItem[] {
    const id = contact.invitee_id!;
    const items: MenuItem[] = [
      { label: 'Lier à un billet', icon: 'pi pi-ticket', command: () => this.link(contact) },
    ];
    if (isWaiting(contact)) {
      items.push({
        label: "Retirer de la liste d'attente",
        icon: 'pi pi-times',
        command: () => this.changeState('leave', [id]),
      });
    } else if (!contact.has_ticket) {
      items.push({
        label: "Mettre en liste d'attente",
        icon: 'pi pi-hourglass',
        command: () => this.changeState('join', [id]),
      });
    }
    if (!contact.has_ticket && !isDeclined(contact)) {
      items.push({
        label: 'Marquer « place proposée »',
        icon: 'pi pi-send',
        command: () => this.changeState('offered', [id]),
      });
    }
    items.push(
      isDeclined(contact)
        ? {
            label: 'Annuler « ne vient pas »',
            icon: 'pi pi-undo',
            command: () => this.changeState('undecline', [id]),
          }
        : {
            label: 'Ne vient pas',
            icon: 'pi pi-user-minus',
            command: () => this.changeState('decline', [id]),
          },
      { separator: true },
      {
        label: 'Retirer de la liste',
        icon: 'pi pi-trash',
        styleClass: 'text-red-500',
        command: () => this.remove(contact),
      },
    );
    return items;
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
    this.busy.set(true);
    requests[action]().subscribe({
      next: (result) => {
        this.busy.set(false);
        this.selected.set(this.emptySelection);
        if (inviteeIds.length > 1) {
          this.messageService.add({
            severity: 'success',
            summary: plural(result.changed, 'personne modifiée', 'personnes modifiées'),
            life: 3000,
          });
        }
        this.load();
      },
      error: (error) => {
        this.busy.set(false);
        this.error(error);
      },
    });
  }

  /** Opens a new campaign for exactly the selected people. */
  emailSelected(): void {
    this.selectionStore.set({
      occurrenceId: this.occurrenceId(),
      contactKeys: [...this.selected()],
      offerableInviteeIds: this.bulk().offerable,
    });
    this.router.navigate(['/mailing/new']);
  }

  /** A ticket holder nobody invited joins the list, linked to their ticket. */
  invite(contact: MailContactResponse): void {
    if (contact.attendee_id) this.addHolders([contact.attendee_id], '');
  }

  inviteSelected(): void {
    this.addHolders(this.bulk().addable, this.bulkGroup().trim());
  }

  private addHolders(attendeeIds: string[], group: string): void {
    const occurrence = this.occurrence();
    if (!occurrence || !attendeeIds.length || this.inviting()) return;
    this.inviting.set(true);
    const body = new InviteHoldersRequest({ attendee_ids: attendeeIds, group });
    this.inviteesClient.invite_holders(occurrence.id, body).subscribe({
      next: (result) => {
        this.inviting.set(false);
        this.selected.set(this.emptySelection);
        this.bulkGroup.set('');
        if (attendeeIds.length > 1 || result.skipped) {
          this.messageService.add({
            severity: result.skipped ? 'warn' : 'success',
            summary: plural(result.added, 'invité ajouté', 'invités ajoutés'),
            detail: result.skipped
              ? `${plural(result.skipped, 'billet laissé', 'billets laissés')} de côté : déjà sur la liste, ou pris avec une adresse déjà invitée (liez-le à la main).`
              : undefined,
            life: result.skipped ? 8000 : 3000,
          });
        }
        this.load();
      },
      error: (error) => {
        this.inviting.set(false);
        this.error(error);
      },
    });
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
    const count = this.counts().invited;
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
