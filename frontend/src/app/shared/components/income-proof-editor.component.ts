import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DatePickerModule } from 'primeng/datepicker';
import { IftaLabelModule } from 'primeng/iftalabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { Observable } from 'rxjs';

import {
  IncomeProofResponse,
  IncomeProofsClient,
  UpdateIncomeProofRequest,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Edit an income proof: the income counterpart of `app-proof-editor`. */
@Component({
  selector: 'app-income-proof-editor',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    DatePickerModule,
    IftaLabelModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    ProofEditorFrameComponent,
  ],
  template: `
    <app-proof-editor-frame [proofId]="proof().id" [pageCount]="proof().page_count" kind="income">
      <div class="flex flex-column gap-2 w-full">
        <p-iftalabel>
          <p-select
            inputId="income-editor-event"
            [options]="store.events()"
            optionValue="id"
            [ngModel]="eventId()"
            (ngModelChange)="onEventChange($event)"
            appendTo="body"
            styleClass="w-full"
          >
            <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
            <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
          </p-select>
          <label for="income-editor-event">Evènement</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-select
            inputId="income-editor-occurrence"
            [options]="occurrences()"
            optionLabel="name"
            optionValue="id"
            [(ngModel)]="occurrenceId"
            appendTo="body"
            styleClass="w-full"
          />
          <label for="income-editor-occurrence">Occurrence</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-input-number
            inputId="income-editor-amount"
            [(ngModel)]="amount"
            mode="currency"
            currency="EUR"
            locale="fr-FR"
            [fluid]="true"
          />
          <label for="income-editor-amount">Montant</label>
        </p-iftalabel>
        <p-iftalabel>
          <input
            pInputText
            id="income-editor-description"
            [(ngModel)]="description"
            class="w-full"
          />
          <label for="income-editor-description">Description</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-date-picker
            inputId="income-editor-date"
            [(ngModel)]="date"
            [readonlyInput]="true"
            [showButtonBar]="true"
            dateFormat="dd/mm/yy"
            appendTo="body"
            [fluid]="true"
          />
          <label for="income-editor-date">Date</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-select
            inputId="income-editor-department"
            [options]="store.departments()"
            optionValue="id"
            [(ngModel)]="departmentId"
            [showClear]="true"
            placeholder="Recette générale"
            appendTo="body"
            styleClass="w-full"
          >
            <ng-template #selectedItem let-item
              ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
            >
            <ng-template #item let-item
              ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
            >
          </p-select>
          <label for="income-editor-department">Pôle</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-select
            inputId="income-editor-type"
            [options]="store.incomeTypes()"
            optionValue="id"
            [(ngModel)]="incomeTypeId"
            appendTo="body"
            styleClass="w-full"
          >
            <ng-template #selectedItem let-item
              ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
            >
            <ng-template #item let-item
              ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
            >
          </p-select>
          <label for="income-editor-type">Type de recette</label>
        </p-iftalabel>

        <div class="flex flex-column-reverse gap-2">
          <p-button
            [label]="proof().is_deleted ? 'Restaurer' : 'Marquer comme supprimé'"
            [icon]="proof().is_deleted ? 'pi pi-refresh' : 'pi pi-trash'"
            [severity]="proof().is_deleted ? 'secondary' : 'danger'"
            [outlined]="true"
            [fluid]="true"
            [loading]="saving()"
            (onClick)="toggleDeleted()"
          />
          <p-button
            label="Sauvegarder les modifications"
            icon="pi pi-save"
            [fluid]="true"
            [loading]="saving()"
            [disabled]="!occurrenceId || !incomeTypeId || !description.trim() || !date"
            (onClick)="save()"
          />
        </div>
      </div>
    </app-proof-editor-frame>
  `,
})
export class IncomeProofEditorComponent {
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(IncomeProofsClient);
  private readonly messageService = inject(MessageService);

  readonly proof = input.required<IncomeProofResponse>();
  readonly saved = output<IncomeProofResponse>();

  readonly eventId = signal<number | null>(null);
  readonly occurrences = computed(() => this.store.occurrencesOf(this.eventId()));
  readonly saving = signal(false);
  occurrenceId: number | null = null;
  departmentId: number | null = null;
  incomeTypeId: number | null = null;
  amount = 0;
  description = '';
  date: Date | null = null;

  constructor() {
    effect(() => {
      const proof = this.proof();
      this.eventId.set(proof.event_id);
      this.occurrenceId = proof.occurrence_id;
      this.departmentId = proof.department_id ?? null;
      this.incomeTypeId = proof.income_type_id;
      this.amount = proof.amount;
      this.description = proof.description;
      this.date = fromApiDate(proof.date);
    });
  }

  onEventChange(eventId: number): void {
    this.eventId.set(eventId);
    this.occurrenceId = this.store.occurrencesOf(eventId)[0]?.id ?? null;
  }

  save(): void {
    const request = new UpdateIncomeProofRequest({
      event_id: this.eventId()!,
      occurrence_id: this.occurrenceId!,
      department_id: this.departmentId ?? undefined,
      income_type_id: this.incomeTypeId!,
      amount: this.amount ?? 0,
      date: toApiDate(this.date!),
      description: this.description.trim(),
    });
    this.run(this.client.update_income_proof(this.proof().id, request), 'Recette mise à jour');
  }

  toggleDeleted(): void {
    const id = this.proof().id;
    this.run(
      this.proof().is_deleted
        ? this.client.restore_income_proof(id)
        : this.client.mark_income_proof_deleted(id),
      this.proof().is_deleted ? 'Recette restaurée' : 'Recette marquée comme supprimée',
    );
  }

  private run(request: Observable<IncomeProofResponse>, success: string): void {
    this.saving.set(true);
    request.subscribe({
      next: (proof) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'success', summary: success });
        this.saved.emit(proof);
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
