import { NgTemplateOutlet } from '@angular/common';
import {
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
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
import { ToastModule } from 'primeng/toast';
import { TooltipModule } from 'primeng/tooltip';
import { CheckboxModule } from 'primeng/checkbox';
import { InputNumberModule } from 'primeng/inputnumber';
import { Observable, forkJoin, map } from 'rxjs';

import {
  AttendeeResponse,
  AttendeesClient,
  ContactState,
  IBulkAssignmentRequest,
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
  MailTemplatesClient,
  MailTemplateSummaryResponse,
  OccurrenceResponse,
  StaffFilter,
  TeamResponse,
  TeamsClient,
  Permission,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { LayoutService } from '../../core/layout.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { downloadFile } from '../../core/utils/files';
import { plural } from '../mailing/mailing-model';
import { MailSelection, MailSelectionStore } from '../mailing/mail-selection.store';
import { describeAudience, toSelectionFilter } from '../mailing/send/send-model';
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
} from '../mailing/contacts/contacts-model';
import { InviteeEditDialogComponent } from '../mailing/contacts/invitee-edit-dialog.component';
import {
  GroupRequest,
  InviteeGroupDialogComponent,
} from '../mailing/contacts/invitee-group-dialog.component';
import { InviteeImportDialogComponent } from '../mailing/contacts/invitee-import-dialog.component';
import { InviteeLinkDialogComponent } from '../mailing/contacts/invitee-link-dialog.component';
import { SuppressionsDialogComponent } from '../mailing/contacts/suppressions-dialog.component';
import { HolderLinkDialogComponent } from './holder-link-dialog.component';
import { PeopleChecksComponent } from './people-checks.component';
import { headcountLabel, sortByOrder, toPerson, withAssignments } from './people-model';
import { TeamAssignments } from './team-assignments';

const PAGE_SIZE = 50;
/** The message that offers to undo "Répartir". */
const FILL_TOAST = 'teams-filled';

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
  /** Attendee ids of those with a ticket: only they can have a team or be staff. */
  holders: string[];
}

type AssignmentChange = Omit<IBulkAssignmentRequest, 'attendee_ids'>;

interface Loaded {
  teams: TeamResponse[];
  contacts: MailContactsResponse;
  /** Null for those who may not see the invite list. */
  invitees: InviteesResponse | null;
}

function countSuffix(ids: unknown[], counted: boolean): string {
  return counted ? ` (${ids.length})` : '';
}

function changedMessage({ changed }: InviteesChangedResponse): { summary: string } {
  return { summary: plural(changed, 'personne modifiée', 'personnes modifiées') };
}

/**
 * "Gérer un évènement" › Personnes: one row per person, invited, with a ticket, or both; their team, and what
 * they received. The invite list and the emails are for the communication role: the others see the ticket holders and teams.
 */
@Component({
  selector: 'app-people-widget',
  providers: [TeamAssignments],
  imports: [
    NgTemplateOutlet,
    RouterLink,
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
    ToastModule,
    TooltipModule,
    InviteeEditDialogComponent,
    InviteeGroupDialogComponent,
    InviteeImportDialogComponent,
    InviteeLinkDialogComponent,
    SuppressionsDialogComponent,
    HolderLinkDialogComponent,
    PeopleChecksComponent,
  ],
  template: `
    <div class="flex flex-column gap-3">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <div class="flex flex-column gap-1">
          <span class="text-color-secondary text-sm">
            {{
              managesInvitees()
                ? 'Les invités et les billets HelloAsso : une ligne par personne, avec son équipe et ses emails.'
                : 'Les billets HelloAsso : une ligne par personne, avec son équipe.'
            }}
          </span>
          @if (capacity(); as capacity) {
            <span class="text-sm font-semibold" [class.text-red-600]="capacity.over > 0">
              {{ capacity.label }}
            </span>
          }
        </div>
        <div class="flex gap-2">
          @if (managesInvitees()) {
            <p-button
              label="Ajouter des invités"
              icon="pi pi-user-plus"
              (onClick)="importVisible.set(true)"
            />
          }
          @if (moreItems().length) {
            <p-button
              icon="pi pi-ellipsis-v"
              severity="secondary"
              [outlined]="true"
              ariaLabel="Plus d'actions"
              (onClick)="moreMenu.toggle($event)"
            />
          }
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

      @if (invitees()?.to_check?.length) {
        <app-people-checks [checks]="invitees()!.to_check" (answered)="load()" />
      }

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
        <p-button
          label="Par commande"
          icon="pi pi-ticket"
          size="small"
          [severity]="byOrder() ? 'primary' : 'secondary'"
          [outlined]="true"
          [attr.aria-pressed]="byOrder()"
          pTooltip="Regroupe les billets pris ensemble"
          tooltipPosition="bottom"
          (onClick)="byOrder.set(!byOrder())"
        />
      </div>

      <!-- With nobody ticked: what applies to everyone. The one way to start an email is here too: to what
           the list shows (or, ticked, see the bar below). -->
      @if (!selectedCount()) {
        <div class="flex flex-wrap align-items-center gap-2">
          @if (ticketCount()) {
            @if (teams().length) {
              <p-button
                [label]="
                  unassignedCount()
                    ? 'Répartir les sans équipe (' + unassignedCount() + ')'
                    : 'Tout le monde a une équipe'
                "
                icon="pi pi-users"
                severity="secondary"
                [outlined]="true"
                size="small"
                [loading]="assignments.saving()"
                [disabled]="!unassignedCount()"
                (onClick)="fillTeams()"
              />
              <p-button
                label="Tout remélanger…"
                severity="secondary"
                [text]="true"
                size="small"
                [disabled]="assignments.saving()"
                (onClick)="reshuffleTeams()"
              />
            } @else if (data()) {
              <span class="text-sm">
                Aucune équipe pour l'instant :
                <a routerLink="/event-dashboard" [queryParams]="contentParams()"
                  >créez-les dans Contenu</a
                >.
              </span>
            }
          }
          @if (managesInvitees()) {
            <div class="flex flex-wrap align-items-center gap-2 w-full md:w-auto md:ml-auto">
              <ng-container [ngTemplateOutlet]="templatePicker" />
              <p-button
                [label]="writeLabel()"
                icon="pi pi-envelope"
                size="small"
                [disabled]="!writable().length"
                [pTooltip]="writeTooltip()"
                tooltipPosition="bottom"
                (onClick)="emailShown()"
              />
            </div>
          }
        </div>
      }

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
        [value]="rows()"
        [paginator]="rows().length > pageSize"
        [rows]="pageSize"
        [rowHover]="true"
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
            <th>Personne</th>
            @if (!phone()) {
              @if (managesInvitees()) {
                <th>Statut</th>
              }
              <th style="width: 13rem">Équipe</th>
              <th class="text-center" style="width: 4rem">Staff</th>
              @if (series().length) {
                <th
                  class="text-center"
                  style="width: 5rem"
                  [pTooltip]="receivedHeaderTooltip()"
                  tooltipPosition="top"
                >
                  Reçu
                </th>
              }
            }
          </tr>
        </ng-template>
        <ng-template #body let-contact let-rowIndex="rowIndex">
          @if (byOrder() && startsOrder(contact, rowIndex)) {
            <tr class="order-row">
              <td>
                @if (contact.order_id) {
                  <p-checkbox
                    [binary]="true"
                    [ngModel]="orderSelected(contact.order_id)"
                    (ngModelChange)="toggleOrder(contact.order_id, $event)"
                    [ariaLabel]="'Sélectionner la commande ' + contact.order_id"
                  />
                }
              </td>
              <td [attr.colspan]="columnCount() - 1">{{ orderTitle(contact.order_id) }}</td>
            </tr>
          }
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
              <button
                type="button"
                class="person"
                [attr.aria-expanded]="openKey() === contact.contact_key"
                (click)="
                  openKey.set(openKey() === contact.contact_key ? null : contact.contact_key)
                "
              >
                <span class="font-semibold">{{ contact.full_name || contact.email }}</span>
                <i
                  class="pi text-xs ml-2 text-color-secondary"
                  [class]="openKey() === contact.contact_key ? 'pi-chevron-up' : 'pi-chevron-down'"
                ></i>
              </button>
              @if (contact.unsubscribed) {
                <p-tag value="Désinscrit" severity="danger" styleClass="ml-1" />
              }
              <div class="text-xs text-color-secondary" style="overflow-wrap: anywhere">
                {{ origin(contact) }}
              </div>
              @if (phone()) {
                <div class="flex flex-wrap align-items-center gap-2 mt-1 text-xs">
                  @if (managesInvitees()) {
                    <ng-container
                      *ngTemplateOutlet="statusField; context: { $implicit: contact }"
                    />
                  }
                  @if (contact.attendee_id) {
                    <span>{{ contact.team_name ?? 'Sans équipe' }}</span>
                  }
                  @if (contact.is_staff) {
                    <strong>staff</strong>
                  }
                </div>
              }
            </td>
            @if (!phone()) {
              @if (managesInvitees()) {
                <td>
                  <ng-container *ngTemplateOutlet="statusField; context: { $implicit: contact }" />
                </td>
              }
              <td>
                <ng-container *ngTemplateOutlet="teamField; context: { $implicit: contact }" />
              </td>
              <td class="text-center">
                <ng-container *ngTemplateOutlet="staffField; context: { $implicit: contact }" />
              </td>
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
            }
          </tr>
          @if (openKey() === contact.contact_key) {
            <tr>
              <td></td>
              <td [attr.colspan]="columnCount() - 1">
                <div class="flex flex-column gap-2">
                  @if (phone() && contact.attendee_id) {
                    <div class="flex flex-column gap-2">
                      <div>
                        <ng-container
                          *ngTemplateOutlet="teamField; context: { $implicit: contact }"
                        />
                      </div>
                      <label class="flex align-items-center gap-2">
                        <ng-container
                          *ngTemplateOutlet="staffField; context: { $implicit: contact }"
                        />
                        staff
                      </label>
                    </div>
                  }
                  <span class="text-color-secondary">{{ details(contact) }}</span>
                  @if (managesInvitees()) {
                    <div class="flex flex-wrap gap-2">
                      @for (item of rowMenuItems(contact); track item.label) {
                        <p-button
                          [label]="item.label"
                          [icon]="item.icon"
                          [severity]="item.styleClass ? 'danger' : 'secondary'"
                          [outlined]="true"
                          size="small"
                          [disabled]="busy()"
                          (onClick)="item.command!({})"
                        />
                      }
                    </div>
                  }
                </div>
              </td>
            </tr>
          }
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td [attr.colspan]="columnCount()" class="font-italic text-color-secondary">
              @if (contacts().length) {
                Personne ne correspond à ces filtres.
              } @else if (data()) {
                Personne pour l'instant :
                {{
                  managesInvitees() ? "ajoutez des invités, ou liez l'édition" : "liez l'édition"
                }}
                à un évènement HelloAsso.
              }
            </td>
          </tr>
        </ng-template>
      </p-table>

      <ng-template #statusField let-contact>
        <p-tag [value]="statusText(contact)" [severity]="statusSeverity(contact)" />
        @if (unsureTicket(contact); as unsure) {
          <div class="text-xs text-color-secondary mt-1">{{ unsure }}</div>
        }
      </ng-template>
      <ng-template #teamField let-contact>
        @if (contact.attendee_id && teams().length) {
          <p-select
            [options]="teams()"
            optionLabel="name"
            optionValue="id"
            [ngModel]="contact.team_id"
            (ngModelChange)="changeTeam(contact, $event)"
            [showClear]="true"
            placeholder="Sans équipe"
            [ariaLabel]="'Équipe de ' + contact.full_name"
            appendTo="body"
            size="small"
            styleClass="w-full"
          >
            <ng-template #selectedItem let-team>
              <span class="team-dot" [style.background]="team.color"></span>{{ team.name }}
            </ng-template>
            <ng-template #item let-team>
              <span class="team-dot" [style.background]="team.color"></span>{{ team.name }}
            </ng-template>
          </p-select>
        } @else {
          <span class="text-color-secondary">—</span>
        }
      </ng-template>
      <ng-template #staffField let-contact>
        @if (contact.attendee_id) {
          <p-checkbox
            [binary]="true"
            [ariaLabel]="contact.full_name + ' est staff'"
            [ngModel]="contact.is_staff"
            (ngModelChange)="changeStaff(contact, $event)"
          />
        }
      </ng-template>

      <!-- Beside each « Écrire », which uses it. -->
      <ng-template #templatePicker>
        @if (templates()?.length) {
          <p-select
            [options]="templates()!"
            optionLabel="name"
            optionValue="id"
            [ngModel]="chosenTemplate()?.id ?? null"
            (ngModelChange)="templateIdChange.emit($event)"
            [showClear]="true"
            [filter]="templates()!.length > 8"
            filterBy="name"
            placeholder="Modèle : à choisir ensuite"
            ariaLabel="Modèle de l'email"
            size="small"
            appendTo="body"
            [style]="{ width: '16rem' }"
          >
            <ng-template #selectedItem let-template>Modèle : {{ template.name }}</ng-template>
          </p-select>
        }
      </ng-template>

      @if (selectedCount()) {
        <div
          class="selection-bar flex flex-column gap-2 p-2 border-round surface-100"
          role="region"
          aria-label="Sélection"
        >
          <div class="flex flex-wrap align-items-center gap-2">
            <span class="font-semibold text-sm">
              {{ plural(selectedCount(), 'personne sélectionnée', 'personnes sélectionnées') }}
              @if (hiddenSelected(); as hidden) {
                (dont {{ hidden }} hors filtre)
              }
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
            @if (managesInvitees()) {
              <ng-container [ngTemplateOutlet]="templatePicker" />
              <p-button
                [label]="'Écrire (' + selectedCount() + ')'"
                icon="pi pi-envelope"
                size="small"
                (onClick)="emailTo(bulk())"
              />
            }
            @if (bulk().holders.length) {
              @if (teams().length) {
                <p-button
                  [label]="'Équipe (' + bulk().holders.length + ')…'"
                  icon="pi pi-users"
                  severity="secondary"
                  [outlined]="true"
                  size="small"
                  [disabled]="assignments.saving()"
                  (onClick)="teamMenu.toggle($event)"
                />
              }
              <p-button
                [label]="'Marquer staff (' + bulk().holders.length + ')'"
                severity="secondary"
                [outlined]="true"
                size="small"
                [disabled]="assignments.saving()"
                (onClick)="updateSelected({ is_staff: true })"
              />
            }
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
            <p-menu #teamMenu [model]="teamItems()" [popup]="true" appendTo="body">
              <ng-template #item let-item>
                <a class="p-menu-item-link">
                  @if (item.color) {
                    <span class="team-dot" [style.background]="item.color"></span>
                  }
                  {{ item.label }}
                </a>
              </ng-template>
            </p-menu>
          </div>
        </div>
      }
    </div>

    <p-toast [key]="fillToast" position="bottom-center">
      <ng-template #message let-message>
        <div class="flex align-items-center gap-3 w-full">
          <i class="pi pi-check-circle text-xl"></i>
          <div class="flex-1 font-semibold">{{ message.summary }}</div>
          <p-button
            label="Annuler"
            icon="pi pi-undo"
            size="small"
            severity="secondary"
            [ariaLabel]="'Annuler : ' + message.summary"
            (onClick)="undoFill(message.data)"
          />
        </div>
      </ng-template>
    </p-toast>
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
    <app-holder-link-dialog
      [(holder)]="linkingHolder"
      [invitees]="invitees()?.invitees ?? []"
      (saved)="load()"
    />
    <app-suppressions-dialog [(visible)]="suppressionsVisible" (changed)="load()" />
  `,
  styles: `
    .team-dot {
      display: inline-block;
      width: 0.75rem;
      height: 0.75rem;
      margin-right: 0.5rem;
      border-radius: 50%;
      vertical-align: middle;
    }
    .person {
      padding: 0;
      font: inherit;
      text-align: left;
      color: inherit;
      cursor: pointer;
      background: none;
      border: 0;
    }
    .person:focus-visible {
      outline: 2px solid var(--p-primary-color);
    }
    .order-row td {
      background: var(--p-content-hover-background);
      font-weight: 600;
    }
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
export class PeopleWidgetComponent {
  readonly references = inject(ReferenceDataStore);
  readonly assignments = inject(TeamAssignments);
  private readonly authService = inject(AuthService);
  private readonly layout = inject(LayoutService);
  private readonly attendeesClient = inject(AttendeesClient);
  private readonly teamsClient = inject(TeamsClient);
  private readonly campaignsClient = inject(MailCampaignsClient);
  private readonly inviteesClient = inject(InviteesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly router = inject(Router);
  private readonly selectionStore = inject(MailSelectionStore);
  private readonly templatesClient = inject(MailTemplatesClient);

  readonly plural = plural;
  readonly pageSize = PAGE_SIZE;
  readonly fillToast = FILL_TOAST;
  /** Sees the invitees and writes to people; others only get the ticket holders and their teams. */
  readonly managesInvitees = computed(
    () =>
      this.authService.can(Permission.Manage_invitees) &&
      this.authService.can(Permission.Manage_mailing),
  );
  readonly phone = this.layout.isMobile;
  readonly occurrence = input.required<OccurrenceResponse>();
  private readonly occurrenceId = computed(() => this.occurrence().id);
  /** The template emails are written with, kept in the page's address; none: chosen afterwards. */
  readonly templateId = input<number | null>(null);
  readonly templateIdChange = output<number | null>();
  /** Null until loaded. */
  readonly templates = signal<MailTemplateSummaryResponse[] | null>(null);
  /** None for an unknown id, of a template deleted since. */
  readonly chosenTemplate = computed(() =>
    this.templates()?.find(({ id }) => id === this.templateId()),
  );

  readonly data = signal<MailContactsResponse | null>(null);
  readonly invitees = signal<InviteesResponse | null>(null);
  readonly teams = signal<TeamResponse[]>([]);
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
  /** Tickets bought together shown together. */
  readonly byOrder = signal(false);
  /** The person whose details and actions are open. */
  readonly openKey = signal<string | null>(null);

  readonly importVisible = signal(false);
  readonly suppressionsVisible = signal(false);
  readonly editing = signal<InviteeResponse | null>(null);
  readonly linking = signal<InviteeResponse | null>(null);
  readonly linkingHolder = signal<MailContactResponse | null>(null);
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
    if (!this.managesInvitees()) return [];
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
  private readonly teamNames = computed(
    () => new Map(this.teams().map((team) => [team.id, team.name])),
  );
  readonly teamChoices = computed(() => {
    const holders = this.contacts().filter((contact) => contact.attendee_id);
    if (!this.teams().length) return [];
    return [
      ...this.teams().map((team) => ({
        value: team.id,
        label: headcountLabel(
          team.name,
          holders.filter((holder) => holder.team_id === team.id),
        ),
      })),
      {
        value: NO_TEAM,
        label: headcountLabel(
          'Sans équipe',
          holders.filter((holder) => !holder.team_id),
        ),
      },
    ];
  });
  /** Teams are created and described in Contenu. */
  readonly contentParams = computed(() => ({
    occurrence_id: this.occurrenceId(),
    dashboard_widget: 'content',
  }));
  /** Every ticket is one row: an invitee's, or its holder's. */
  readonly ticketCount = computed(
    () => this.contacts().filter((contact) => contact.attendee_id).length,
  );
  readonly unassignedCount = computed(
    () => this.contacts().filter((contact) => contact.attendee_id && !contact.team_id).length,
  );
  readonly rows = computed(() => (this.byOrder() ? sortByOrder(this.filtered()) : this.filtered()));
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
  readonly columnCount = computed(() => {
    const always = 2 + (this.showPosition() ? 1 : 0);
    if (this.phone()) return always;
    return always + 2 + (this.managesInvitees() ? 1 : 0) + (this.series().length ? 1 : 0);
  });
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
  /** People ticked that the filters no longer show: the selection is kept from one search to the next. */
  readonly hiddenSelected = computed(() => {
    const shown = this.filtered().filter((contact) => this.selected().has(contact.contact_key));
    return this.selectedCount() - shown.length;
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
    if (targets.holders.length) {
      items.unshift({
        label: 'Retirer du staff' + countSuffix(targets.holders, true),
        icon: 'pi pi-user',
        command: () => this.updateSelected({ is_staff: false }),
      });
    }
    if (targets.undecline.length) items.push(this.undeclineItem(targets, true));
    if (targets.inviteeIds.length) {
      if (items.length) items.push({ separator: true });
      items.push(this.removeItem(targets, true));
    }
    return items;
  });
  readonly teamItems = computed<MenuItem[]>(() => [
    ...this.teams().map((team) => ({
      label: team.name,
      color: team.color,
      command: () => this.updateSelected({ team_id: team.id }),
    })),
    { separator: true },
    {
      label: "Retirer de l'équipe",
      command: () => this.updateSelected({ remove_from_team: true }),
    },
  ]);
  /** On the waiting list and not offered a place yet, in order. */
  readonly firstWaiting = computed(() =>
    this.filtered().filter((contact) => contact.state === ContactState.Waitlisted),
  );
  /** Tickets against the edition's limit (information only: HelloAsso sells the tickets). */
  readonly capacity = computed(() => {
    const limit = this.occurrence().attendance_limit;
    if (!limit || !this.data()) return null;
    const tickets = this.ticketCount();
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
  /** HelloAsso only knows the buyer's email: a friend's ticket carries it. */
  private readonly inviteeByEmail = computed(
    () =>
      new Map(
        this.contacts()
          .filter((contact) => contact.invitee_id)
          .map((contact) => [contact.email, contact]),
      ),
  );
  private readonly toCheckIds = computed(
    () => new Set((this.invitees()?.to_check ?? []).map((check) => check.invitee_id)),
  );

  readonly moreItems = computed<MenuItem[]>(() => {
    const items: MenuItem[] = [];
    if (this.authService.can(Permission.Export_attendees)) {
      items.push({
        label: 'Télécharger les participants (CSV)',
        icon: 'pi pi-download',
        command: () => this.downloadCsv(),
      });
    }
    if (this.managesInvitees()) {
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
          disabled: !this.invitedCount(),
          command: () => this.clear(),
        },
      );
    }
    return items;
  });

  constructor() {
    this.references.load();
    if (this.managesInvitees()) {
      this.templatesClient.get_mail_templates().subscribe({
        next: (templates) => this.templates.set(templates),
        error: (error) => this.error(error),
      });
    }
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      const occurrence = this.occurrenceId();
      untracked(() => {
        this.data.set(null);
        this.invitees.set(null);
        this.teams.set([]);
        this.messageService.clear(FILL_TOAST);
        this.openKey.set(null);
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

  /** Under the name: their email, or who bought their ticket. */
  origin(contact: MailContactResponse): string {
    const buyer = contact.invitee_id ? undefined : this.inviteeByEmail().get(contact.email);
    if (buyer) return `Billet pris par ${buyer.full_name || buyer.email}`;
    return contact.full_name ? contact.email : '';
  }

  /** A buyer of several tickets who is none of the holders, as far as is known. */
  unsureTicket(contact: MailContactResponse): string | null {
    if (!contact.invitee_id || !contact.has_ticket || contact.attendee_id) return null;
    return this.toCheckIds().has(contact.invitee_id)
      ? 'son billet : à préciser'
      : "billets pris pour d'autres";
  }

  details(contact: MailContactResponse): string {
    const parts = contact.attendee_id
      ? [
          `Commande ${contact.order_id}`,
          contact.options.length ? `Options : ${contact.options.join(', ')}` : 'Aucune option',
        ]
      : ['Pas de billet à son nom'];
    const buyer = this.inviteeByEmail().get(contact.ticket_email);
    if (contact.invitee_id && contact.attendee_id && buyer !== contact) {
      parts.push(`Billet pris par ${buyer?.full_name || contact.ticket_email}`);
    }
    if (contact.invitee_id) parts.unshift(`Groupe : ${contact.group || 'aucun'}`);
    if (this.series().length) parts.push(`Emails : ${this.receivedOf(contact).tooltip}`);
    return parts.join(' · ');
  }

  // ── Tickets bought together ───────────────────────────
  startsOrder(contact: MailContactResponse, rowIndex: number): boolean {
    // Said again at the top of a page.
    if (rowIndex % PAGE_SIZE === 0) return true;
    return this.rows()[rowIndex - 1]?.order_id !== contact.order_id;
  }

  orderTitle(orderId: number | undefined): string {
    if (!orderId) return 'Sans billet à leur nom';
    const holders = this.contacts().filter((contact) => contact.order_id === orderId);
    const [first] = holders;
    // The buyer is known by email only: their name comes from the invite list, or from a lone ticket.
    const buyer =
      this.inviteeByEmail().get(first.ticket_email)?.full_name ||
      (holders.length === 1 ? first.full_name : first.ticket_email);
    return `Commande ${orderId} · ${buyer} · ${plural(holders.length, 'billet')}`;
  }

  private shownOfOrder(orderId: number): MailContactResponse[] {
    return this.filtered().filter((contact) => contact.order_id === orderId);
  }

  orderSelected(orderId: number): boolean {
    return this.shownOfOrder(orderId).every((contact) => this.selected().has(contact.contact_key));
  }

  toggleOrder(orderId: number, checked: boolean): void {
    this.setSelected(this.shownOfOrder(orderId), checked);
  }

  // ── Teams and staff ───────────────────────────────────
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

  updateSelected(change: AssignmentChange): void {
    const { holders } = this.bulk();
    const summary = plural(holders.length, 'personne modifiée', 'personnes modifiées');
    this.updateHolders(holders, change, summary, () => this.selected.set(this.emptySelection));
  }

  private updateHolders(
    attendeeIds: string[],
    change: AssignmentChange,
    summary: string | null,
    then?: () => void,
  ): void {
    this.assignments.update(this.occurrenceId(), attendeeIds, change, summary, {
      saved: (attendees) => {
        this.showAssignments(attendees);
        then?.();
      },
      failed: () => this.load(),
    });
  }

  /** Gives a team to those who have none, once confirmed; nobody else moves. */
  fillTeams(): void {
    const count = this.unassignedCount();
    const several = count > 1;
    this.confirmationService.confirm({
      header: 'Répartir les sans équipe',
      message:
        `${plural(count, 'personne')} sans équipe ${several ? 'seront réparties' : 'sera placée'} au hasard ` +
        `(${plural(this.teams().length, 'équipe')}). Les autres ne changent pas.`,
      icon: 'pi pi-users',
      acceptLabel: 'Répartir',
      rejectLabel: 'Annuler',
      accept: () => this.fill(),
    });
  }

  private fill(): void {
    const waiting = new Set(
      this.contacts()
        .filter((contact) => contact.attendee_id && !contact.team_id)
        .map((contact) => contact.attendee_id!),
    );
    this.messageService.clear(FILL_TOAST);
    this.assignments.assignRandomly(this.occurrenceId(), false, null, {
      saved: (attendees) => {
        this.showAssignments(attendees);
        const placed = new Map(
          attendees
            .filter((attendee) => waiting.has(attendee.id) && attendee.team_id)
            .map((attendee) => [attendee.id, attendee.team_id!]),
        );
        this.messageService.add({
          key: FILL_TOAST,
          severity: 'success',
          summary: plural(placed.size, 'personne répartie', 'personnes réparties'),
          sticky: true,
          data: placed,
        });
      },
      failed: () => this.load(),
    });
  }

  /** Takes the people just placed out of their team, except those moved to another one since. */
  undoFill(placed: ReadonlyMap<string, number>): void {
    this.messageService.clear(FILL_TOAST);
    const ids = this.contacts()
      .filter(
        ({ attendee_id, team_id }) => attendee_id && team_id && placed.get(attendee_id) === team_id,
      )
      .map((contact) => contact.attendee_id!);
    const summary = plural(ids.length, 'personne de nouveau', 'personnes de nouveau');
    this.updateHolders(ids, { remove_from_team: true }, `${summary} sans équipe`);
  }

  reshuffleTeams(): void {
    this.confirmationService.confirm({
      header: 'Tout remélanger',
      message:
        'Toutes les personnes avec un billet, staff compris, seront réassignées au hasard. ' +
        'Les équipes actuelles seront perdues. Continuer ?',
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Tout remélanger',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.reshuffle(),
    });
  }

  private reshuffle(): void {
    this.messageService.clear(FILL_TOAST);
    this.assignments.assignRandomly(this.occurrenceId(), true, 'Équipes remélangées', {
      saved: (attendees) => this.showAssignments(attendees),
      failed: () => this.load(),
    });
  }

  private showAssignments(attendees: AttendeeResponse[]): void {
    this.data.update(
      (data) =>
        data &&
        new MailContactsResponse({
          ...data,
          contacts: withAssignments(data.contacts, attendees, this.teams()),
        }),
    );
  }

  private downloadCsv(): void {
    this.attendeesClient.export_attendees_csv(this.occurrenceId()).subscribe({
      next: (file) => downloadFile(file, `participants-${this.occurrence().name}.csv`),
      error: (error) => this.error(error),
    });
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
    this.setSelected([contact], checked);
  }

  /** Every row the filters show, on all pages (not only the one on screen). */
  selectAll(checked: boolean): void {
    this.setSelected(this.filtered(), checked);
  }

  private setSelected(contacts: MailContactResponse[], checked: boolean): void {
    const next = new Set(this.selected());
    for (const contact of contacts) {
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
      holders: contacts.filter((c) => !!c.attendee_id).map((c) => c.attendee_id!),
    };
  }

  /** The bar's actions for one person, plus those that only make sense for one. */
  rowMenuItems(contact: MailContactResponse): MenuItem[] {
    const targets = this.targetsOf([contact]);
    const template = this.chosenTemplate();
    const email: MenuItem = {
      label: template ? `Écrire avec « ${template.name} »` : 'Écrire',
      icon: 'pi pi-envelope',
      command: () => this.emailTo(targets),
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
        command: () => this.edit(contact),
      },
      { label: 'Lier à un billet…', icon: 'pi pi-ticket', command: () => this.link(contact) },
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
    // Not loaded: the next page checks it.
    const template = this.templates() ? this.chosenTemplate()?.id : this.templateId();
    this.router.navigate(['/mailing/new'], { queryParams: { template } });
  }

  load(): void {
    const id = this.occurrenceId();
    if (!id) return;
    this.loading.set(true);
    const teams = this.teamsClient.get_teams(id);
    const request: Observable<Loaded> = this.managesInvitees()
      ? forkJoin({
          teams,
          contacts: this.campaignsClient.get_mail_contacts(id),
          invitees: this.inviteesClient.get_invitees(id),
        })
      : forkJoin({ teams, attendees: this.attendeesClient.get_attendees(id) }).pipe(
          map(({ teams, attendees }) => ({
            teams,
            contacts: new MailContactsResponse({
              series: [],
              contacts: attendees.map((attendee) => toPerson(attendee, teams)),
            }),
            invitees: null,
          })),
        );
    request.subscribe({
      next: ({ teams, contacts, invitees }) => {
        if (this.occurrenceId() !== id) return;
        this.loading.set(false);
        this.teams.set(teams);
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
