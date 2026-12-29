import { Component, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { DatePickerModule } from 'primeng/datepicker';
import { IftaLabelModule } from 'primeng/iftalabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { Observable } from 'rxjs';

import {
  IncomeProofResponse,
  IncomeProofsClient,
  UpdateIncomeProofRequest,
} from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { IconSelectComponent } from './icon-select.component';
import { ProofEditorActionsComponent } from './proof-editor-actions.component';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { ProofOccurrenceFieldsComponent } from './proof-occurrence-fields.component';

/** Edit an income proof: the income counterpart of `app-proof-editor`. */
@Component({
  selector: 'app-income-proof-editor',
  imports: [
    FormsModule,
    DatePickerModule,
    IftaLabelModule,
    InputNumberModule,
    InputTextModule,
    IconSelectComponent,
    ProofEditorActionsComponent,
    ProofEditorFrameComponent,
    ProofOccurrenceFieldsComponent,
  ],
  templateUrl: './income-proof-editor.component.html',
})
export class IncomeProofEditorComponent {
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(IncomeProofsClient);
  private readonly messageService = inject(MessageService);

  readonly proof = input.required<IncomeProofResponse>();
  readonly saved = output<IncomeProofResponse>();

  readonly eventId = signal<number | null>(null);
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
