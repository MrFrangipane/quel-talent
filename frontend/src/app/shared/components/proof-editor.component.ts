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
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { CheckboxModule } from 'primeng/checkbox';
import { DatePickerModule } from 'primeng/datepicker';
import { IftaLabelModule } from 'primeng/iftalabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { Observable } from 'rxjs';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  Permission,
  UpdateExpenseProofRequest,
} from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { confirmDelete } from '../../core/utils/confirm';
import { ExpenseProofForm } from './expense-proof-form';
import { EmojiSelectComponent } from './emoji-select.component';
import { ProofEditorActionsComponent } from './proof-editor-actions.component';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { ProofEditionFieldsComponent } from './proof-edition-fields.component';
import { ReportEmailButtonComponent } from './report-email-button.component';
import { LOCALE } from '../../core/utils/locale';

/** Edit an expense proof (legacy `app-proof-editor`). Read-only when locked in a report, or for its
 * owner once its state no longer allows them to edit it (validated, paid...): another accountant can. */
@Component({
  selector: 'app-proof-editor',
  imports: [
    NgTemplateOutlet,
    FormsModule,
    CheckboxModule,
    DatePickerModule,
    IftaLabelModule,
    InputNumberModule,
    InputTextModule,
    EmojiSelectComponent,
    ProofEditorActionsComponent,
    ProofEditorFrameComponent,
    ProofEditionFieldsComponent,
    ReportEmailButtonComponent,
  ],
  templateUrl: './proof-editor.component.html',
})
export class ProofEditorComponent {
  protected readonly locale = LOCALE;
  readonly store = inject(ReferenceDataStore);
  readonly auth = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(ExpenseProofsClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly proof = input.required<ExpenseProofResponse>();
  readonly saved = output<ExpenseProofResponse>();
  /** False when the host already shows the proof (the review workspace). */
  readonly framed = input(true);
  /** Review workspace: compact actions, shown once something changed. */
  readonly inline = input(false);

  /** Accountants are owners like any other for their own expenses. */
  private readonly own = computed(() => this.proof().user_id === this.auth.currentUser()?.id);
  /** Same rule as the server: owners edit only in the states that allow it, accountants the expenses
   * of others always. */
  readonly ownerLocked = computed(() => this.own() && !this.proof().state.editable_by_owner);
  /** An owner fixing a proof outside the default state (e.g. rejected) sends it back to review. */
  readonly backToReview = computed(() => this.own() && !this.proof().state.is_default);

  readonly form = new ExpenseProofForm();
  readonly valid = this.form.valid;
  readonly dirty = computed(() => this.form.isDirty(this.proof()));
  readonly saving = signal(false);

  constructor() {
    effect(() => {
      this.proof();
      untracked(() => this.reset());
    });
  }

  /** Back to the saved values. */
  reset(): void {
    this.form.reset(this.proof());
  }

  /** The update the form describes, for a host that saves it along with something else. */
  updateRequest(): UpdateExpenseProofRequest {
    return this.form.toRequest();
  }

  save(): void {
    this.run(this.client.update_expense_proof(this.proof().id, this.updateRequest()));
  }

  toggleDeleted(): void {
    const proof = this.proof();
    if (proof.is_deleted) {
      this.run(this.client.restore_expense_proof(proof.id));
      return;
    }
    confirmDelete(this.confirmationService, {
      header: 'Supprimer la dépense',
      message: `Supprimer « ${proof.description} » ? Elle pourra être restaurée.`,
      accept: () => this.run(this.client.mark_expense_proof_deleted(proof.id)),
    });
  }

  private run(request: Observable<ExpenseProofResponse>): void {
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
