import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DatePickerModule } from 'primeng/datepicker';
import { DialogModule } from 'primeng/dialog';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { Observable } from 'rxjs';

import {
  CreateOccurrenceRequest,
  EventResponse,
  OccurrenceResponse,
  OccurrencesClient,
  UpdateOccurrenceRequest,
} from '../../../../core/api/api-client';
import { ReferenceDataStore } from '../../../../core/reference-data.store';
import { apiErrorMessage } from '../../../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../../../core/utils/dates';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

interface OccurrenceForm {
  name: string;
  date: Date | null;
  attendanceLimit: number;
  ticketPrice: number;
  margin: number;
}

@Component({
  selector: 'app-occurrences-card',
  imports: [
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CardModule,
    DatePickerModule,
    DialogModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    TableModule,
    TagModule,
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
        <p-button
          label="Nouvelle occurrence"
          icon="pi pi-plus"
          size="small"
          [disabled]="!event()"
          (onClick)="openNew()"
        />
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

    <p-dialog
      [header]="dialogHeader()"
      [modal]="true"
      [visible]="dialogVisible()"
      (visibleChange)="dialogVisible.set($event)"
      [style]="{ width: '28rem' }"
    >
      <div class="flex flex-column gap-3">
        <label class="flex flex-column gap-1">
          <span>Nom</span>
          <input pInputText [ngModel]="form().name" (ngModelChange)="updateForm('name', $event)" />
        </label>
        <label class="flex flex-column gap-1">
          <span>Date</span>
          <p-date-picker
            [ngModel]="form().date"
            (ngModelChange)="updateForm('date', $event)"
            dateFormat="dd/mm/yy"
            appendTo="body"
            [fluid]="true"
          />
        </label>
        @if (editing()) {
          <label class="flex flex-column gap-1">
            <span>Jauge (places)</span>
            <p-input-number
              [ngModel]="form().attendanceLimit"
              (ngModelChange)="updateForm('attendanceLimit', $event ?? 0)"
              [min]="0"
              [fluid]="true"
            />
          </label>
          <label class="flex flex-column gap-1">
            <span>Prix du billet</span>
            <p-input-number
              [ngModel]="form().ticketPrice"
              (ngModelChange)="updateForm('ticketPrice', $event ?? 0)"
              mode="currency"
              currency="EUR"
              locale="fr-FR"
              [min]="0"
              [fluid]="true"
            />
          </label>
          <label class="flex flex-column gap-1">
            <span>Marge de sécurité du budget (%)</span>
            <p-input-number
              [ngModel]="form().margin"
              (ngModelChange)="updateForm('margin', $event ?? 0)"
              [min]="0"
              [max]="100"
              [fluid]="true"
            />
          </label>
        }
      </div>
      <ng-template #footer>
        <p-button
          label="Annuler"
          severity="secondary"
          [text]="true"
          (onClick)="dialogVisible.set(false)"
        />
        <p-button
          label="Enregistrer"
          [loading]="saving()"
          [disabled]="!form().name.trim() || !form().date"
          (onClick)="save()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class OccurrencesCardComponent {
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(OccurrencesClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly event = signal<EventResponse | null>(null);
  readonly items = signal<OccurrenceResponse[]>([]);
  readonly loading = signal(false);
  readonly saving = signal(false);
  readonly dialogVisible = signal(false);
  readonly editing = signal<OccurrenceResponse | null>(null);
  readonly form = signal<OccurrenceForm>(this.emptyForm());
  readonly dialogHeader = computed(() =>
    this.editing() ? "Modifier l'occurrence" : 'Nouvelle occurrence',
  );

  constructor() {
    this.store.load();
    effect(() => {
      if (this.event()) this.load();
      else this.items.set([]);
    });
  }

  load(): void {
    const event = this.event();
    if (!event) return;
    this.loading.set(true);
    this.client.get_occurrences(event.id, true).subscribe({
      next: (items) => {
        this.items.set(items);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.toast('error', apiErrorMessage(error, 'Impossible de charger les occurrences'));
      },
    });
  }

  openNew(): void {
    this.editing.set(null);
    this.form.set(this.emptyForm());
    this.dialogVisible.set(true);
  }

  openEdit(item: OccurrenceResponse): void {
    this.editing.set(item);
    this.form.set({
      name: item.name,
      date: fromApiDate(item.date),
      attendanceLimit: item.attendance_limit,
      ticketPrice: item.ticket_price,
      margin: item.budget_security_margin_percent,
    });
    this.dialogVisible.set(true);
  }

  updateForm<K extends keyof OccurrenceForm>(field: K, value: OccurrenceForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  save(): void {
    const form = this.form();
    const editing = this.editing();
    const request = editing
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
    this.saving.set(true);
    request.subscribe({
      next: (occurrence) => {
        this.saving.set(false);
        this.dialogVisible.set(false);
        this.toast('success', editing ? 'Occurrence mise à jour' : 'Occurrence créée');
        this.store.upsertOccurrence(occurrence);
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.toast('error', apiErrorMessage(error, "Impossible d'enregistrer l'occurrence"));
      },
    });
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

  private emptyForm(): OccurrenceForm {
    return { name: '', date: null, attendanceLimit: 0, ticketPrice: 0, margin: 10 };
  }

  private toast(severity: 'success' | 'error', summary: string): void {
    this.messageService.add({ severity, summary, life: 3000 });
  }
}
