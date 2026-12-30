import { Component, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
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
import { Messages } from '../../core/messages.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { confirmDelete } from '../../core/utils/confirm';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { EmojiSelectComponent } from './emoji-select.component';
import { ProofEditorActionsComponent } from './proof-editor-actions.component';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { ProofEditionFieldsComponent } from './proof-edition-fields.component';
import { FormSnapshot } from '../../core/utils/form-snapshot';
import { LOCALE } from '../../core/utils/locale';

/** Edit an income proof: the income counterpart of `app-proof-editor`. */
@Component({
  selector: 'app-income-proof-editor',
  imports: [
    FormsModule,
    DatePickerModule,
    IftaLabelModule,
    InputNumberModule,
    InputTextModule,
    EmojiSelectComponent,
    ProofEditorActionsComponent,
    ProofEditorFrameComponent,
    ProofEditionFieldsComponent,
  ],
  templateUrl: './income-proof-editor.component.html',
})
export class IncomeProofEditorComponent {
  protected readonly locale = LOCALE;
  readonly store = inject(ReferenceDataStore);
  private readonly client = inject(IncomeProofsClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly proof = input.required<IncomeProofResponse>();
  readonly saved = output<IncomeProofResponse>();

  readonly eventId = signal<number | null>(null);
  readonly saving = signal(false);
  editionId: number | null = null;
  departmentId: number | null = null;
  incomeTypeId: number | null = null;
  amount = 0;
  description = '';
  date: Date | null = null;

  readonly snapshot = new FormSnapshot(() => [
    this.eventId(),
    this.editionId,
    this.departmentId,
    this.incomeTypeId,
    this.amount,
    this.description,
    this.date,
  ]);

  constructor() {
    effect(() => {
      const proof = this.proof();
      this.eventId.set(proof.event_id);
      this.editionId = proof.edition_id;
      this.departmentId = proof.department_id ?? null;
      this.incomeTypeId = proof.income_type_id;
      this.amount = proof.amount;
      this.description = proof.description;
      this.date = fromApiDate(proof.date);
      this.snapshot.take();
    });
  }

  save(): void {
    const request = new UpdateIncomeProofRequest({
      event_id: this.eventId()!,
      edition_id: this.editionId!,
      department_id: this.departmentId ?? undefined,
      income_type_id: this.incomeTypeId!,
      amount: this.amount ?? 0,
      date: toApiDate(this.date!),
      description: this.description.trim(),
    });
    this.run(this.client.update_income_proof(this.proof().id, request));
  }

  toggleDeleted(): void {
    const proof = this.proof();
    if (proof.is_deleted) {
      this.run(this.client.restore_income_proof(proof.id));
      return;
    }
    confirmDelete(this.confirmationService, {
      header: 'Supprimer la recette',
      message: `Supprimer « ${proof.description} » ? Elle pourra être restaurée.`,
      accept: () => this.run(this.client.mark_income_proof_deleted(proof.id)),
    });
  }

  private run(request: Observable<IncomeProofResponse>): void {
    this.saving.set(true);
    request.subscribe({
      next: (proof) => {
        this.saving.set(false);
        this.saved.emit(proof);
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }
}
