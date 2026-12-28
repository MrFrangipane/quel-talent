import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { Observable } from 'rxjs';

import {
  CreateOccurrenceRequest,
  EventResponse,
  OccurrenceResponse,
  OccurrencesClient,
  Permission,
  UpdateOccurrenceRequest,
} from '../../../../core/api/api-client';
import { AuthService } from '../../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../../../core/utils/dates';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { EditDialogComponent } from '../shared/edit-dialog.component';
import { CardTexts, EditableCard } from '../shared/editable-card';
import { OccurrenceFieldsComponent, OccurrenceForm } from './occurrence-fields.component';

@Component({
  selector: 'app-occurrences-card',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CardModule,
    SelectModule,
    TableModule,
    TagModule,
    EditDialogComponent,
    OccurrenceFieldsComponent,
  ],
  template: `
    <p-card header="Occurrences">
      <div class="flex justify-content-between align-items-center gap-2 mb-3">
        <p-select
          [options]="store.events()"
          [ngModel]="event()"
          (ngModelChange)="event.set($event)"
          placeholder="Evènement"
          size="small"
          styleClass="w-15rem"
        >
          <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
          <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
        </p-select>
        @if (authService.can(Permission.Create_events)) {
          <p-button
            label="Nouvelle occurrence"
            icon="pi pi-plus"
            size="small"
            [disabled]="!event()"
            (onClick)="openNew()"
          />
        }
      </div>
      <p-table
        [value]="items()"
        [loading]="loading()"
        [stripedRows]="true"
        sortField="date"
        [sortOrder]="-1"
      >
        <ng-template #header>
          <tr>
            <th pSortableColumn="name">Nom <p-sortIcon field="name" /></th>
            <th pSortableColumn="date">Date <p-sortIcon field="date" /></th>
            <th>Jauge</th>
            <th>Prix</th>
            <th>Marge</th>
            <th style="width: 7rem"></th>
          </tr>
        </ng-template>
        <ng-template #body let-item>
          <tr [class.opacity-50]="item.is_deleted">
            <td>
              {{ item.name }}
              @if (item.is_deleted) {
                <p-tag value="Supprimée" severity="secondary" styleClass="ml-2" />
              }
            </td>
            <td>{{ item.date | date: 'dd/MM/yyyy' }}</td>
            <td>{{ item.attendance_limit }}</td>
            <td>{{ item.ticket_price | currency: 'EUR' }}</td>
            <td>{{ item.budget_security_margin_percent }} %</td>
            <td>
              <p-button icon="pi pi-pencil" [text]="true" (onClick)="openEdit(item)" />
              @if (item.is_deleted) {
                <p-button
                  icon="pi pi-undo"
                  [text]="true"
                  severity="info"
                  (onClick)="restore(item)"
                />
              } @else {
                <p-button
                  icon="pi pi-trash"
                  [text]="true"
                  severity="danger"
                  (onClick)="confirmDelete(item)"
                />
              }
            </td>
          </tr>
        </ng-template>
        <ng-template #emptymessage>
          <tr>
            <td colspan="6">{{ event() ? 'Aucune occurrence' : 'Sélectionnez un évènement' }}</td>
          </tr>
        </ng-template>
      </p-table>
    </p-card>

    <app-edit-dialog
      [header]="dialogHeader()"
      [(visible)]="dialogVisible"
      width="28rem"
      [saving]="saving()"
      [valid]="!!form().name.trim() && !!form().date"
      (save)="save()"
    >
      <app-occurrence-fields [(form)]="form" [isNew]="!editing()" />
    </app-edit-dialog>
  `,
})
export class OccurrencesCardComponent extends EditableCard<OccurrenceResponse, OccurrenceForm> {
  readonly store = inject(ReferenceDataStore);
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(OccurrencesClient);
  private readonly confirmationService = inject(ConfirmationService);

  readonly event = signal<EventResponse | null>(null);

  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'occurrence" : 'Nouvelle occurrence',
  );

  constructor() {
    super();
    this.store.load();
    effect(() => {
      if (this.event()) this.load();
      else this.items.set([]);
    });
  }

  /** Nothing to load before an event is picked. */
  override ngOnInit(): void {}

  protected texts(): CardTexts {
    return {
      loadFailed: 'Impossible de charger les occurrences',
      created: 'Occurrence créée',
      updated: 'Occurrence mise à jour',
      saveFailed: "Impossible d'enregistrer l'occurrence",
    };
  }

  protected emptyForm(): OccurrenceForm {
    return { name: '', date: null, attendanceLimit: 0, ticketPrice: 0, margin: 10 };
  }

  protected toForm(item: OccurrenceResponse): OccurrenceForm {
    return {
      name: item.name,
      date: fromApiDate(item.date),
      attendanceLimit: item.attendance_limit,
      ticketPrice: item.ticket_price,
      margin: item.budget_security_margin_percent,
    };
  }

  protected fetch(): Observable<OccurrenceResponse[]> {
    return this.client.get_occurrences(this.event()!.id, true);
  }

  protected send(
    form: OccurrenceForm,
    editing: OccurrenceResponse | null,
  ): Observable<OccurrenceResponse> {
    return editing
      ? this.client.update_occurrence(
          editing.id,
          new UpdateOccurrenceRequest({
            name: form.name.trim(),
            date: toApiDate(form.date!),
            helloasso_slugs: editing.helloasso_slugs,
            attendance_limit: form.attendanceLimit,
            ticket_price: form.ticketPrice,
            budget_security_margin_percent: form.margin,
          }),
        )
      : this.client.create_occurrence(
          this.event()!.id,
          new CreateOccurrenceRequest({ name: form.name.trim(), date: toApiDate(form.date!) }),
        );
  }

  protected override onSaved(occurrence: OccurrenceResponse): void {
    this.store.upsertOccurrence(occurrence);
  }

  confirmDelete(item: OccurrenceResponse): void {
    this.confirmationService.confirm({
      header: "Supprimer l'occurrence",
      message: `Marquer ${item.name} comme supprimée ? Elle pourra être restaurée.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.run(this.client.mark_occurrence_deleted(item.id), 'Occurrence supprimée'),
    });
  }

  restore(item: OccurrenceResponse): void {
    this.run(this.client.restore_occurrence(item.id), 'Occurrence restaurée');
  }

  private run(request: Observable<OccurrenceResponse>, success: string): void {
    request.subscribe({
      next: () => {
        this.toast('success', success);
        this.load();
        this.store.refresh().subscribe();
      },
      error: (error) => this.toast('error', apiErrorMessage(error)),
    });
  }
}
