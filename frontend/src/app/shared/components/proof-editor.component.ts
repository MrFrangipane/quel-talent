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
import { MessageService } from 'primeng/api';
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
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { ExpenseProofForm } from './expense-proof-form';
import { IconSelectComponent } from './icon-select.component';
import { ProofEditorActionsComponent } from './proof-editor-actions.component';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { ProofOccurrenceFieldsComponent } from './proof-occurrence-fields.component';
import { ReportEmailButtonComponent } from './report-email-button.component';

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
    IconSelectComponent,
    ProofEditorActionsComponent,
    ProofEditorFrameComponent,
    ProofOccurrenceFieldsComponent,
    ReportEmailButtonComponent,
  ],
  template: `
    @if (framed()) {
      <app-proof-editor-frame [proofId]="proof().id" [pageCount]="proof().page_count">
        <ng-container [ngTemplateOutlet]="fields" />
      </app-proof-editor-frame>
    } @else {
      <ng-container [ngTemplateOutlet]="fields" />
    }

    <ng-template #fields>
      @let locked = proof().is_locked || ownerLocked();
      <div class="flex flex-column gap-2 w-full">
        <app-proof-occurrence-fields
          idPrefix="editor"
          [(eventId)]="form.eventId"
          [(occurrenceId)]="form.occurrenceId"
          [disabled]="locked"
        />
        <p-iftalabel>
          <input
            pInputText
            id="editor-description"
            [(ngModel)]="form.description"
            [disabled]="locked"
            class="w-full"
          />
          <label for="editor-description">Description</label>
        </p-iftalabel>
        <!-- Short fields side by side, to save height. -->
        <div class="flex gap-2">
          <p-iftalabel class="flex-1 min-w-0">
            <p-input-number
              inputId="editor-amount"
              [(ngModel)]="form.amount"
              mode="currency"
              currency="EUR"
              locale="fr-FR"
              [disabled]="locked"
              [fluid]="true"
            />
            <label for="editor-amount">Montant</label>
          </p-iftalabel>
          <p-iftalabel class="flex-1 min-w-0">
            <p-date-picker
              inputId="editor-date"
              [(ngModel)]="form.date"
              [readonlyInput]="true"
              [showButtonBar]="true"
              dateFormat="dd/mm/yy"
              appendTo="body"
              [disabled]="locked"
              [fluid]="true"
            />
            <label for="editor-date">Date</label>
          </p-iftalabel>
        </div>
        <p-iftalabel>
          <app-icon-select
            inputId="editor-department"
            [options]="store.departments()"
            [(value)]="form.departmentId"
            [disabled]="locked"
          />
          <label for="editor-department">Pôle</label>
        </p-iftalabel>
        <p-iftalabel>
          <app-icon-select
            inputId="editor-type"
            [options]="store.expenseTypes()"
            [(value)]="form.expenseTypeId"
            [disabled]="locked"
          />
          <label for="editor-type">Type de dépense</label>
        </p-iftalabel>
        <div class="flex align-items-center">
          <p-checkbox
            inputId="editor-internal"
            [binary]="true"
            [(ngModel)]="form.isInternal"
            [disabled]="locked"
          />
          <label for="editor-internal" class="ml-2"
            >Dépense interne (faite avec le compte de l'asso)</label
          >
        </div>

        @if (proof().is_locked) {
          <div class="mt-2 text-center font-italic">
            <i class="pi pi-lock mr-2"></i>Verrouillé car dans la note de frais
            {{ proof().report_id }}
          </div>
          @if (auth.can(Permission.Review_expenses) && proof().report_id; as reportId) {
            <div class="text-center">
              <app-report-email-button [reportId]="reportId" />
            </div>
          }
        } @else if (ownerLocked()) {
          <div class="mt-2 text-center font-italic line-height-3">
            <i class="pi pi-lock mr-2"></i>Déjà traité ({{ proof().state.name }}) : demandez à un
            trésorier de le repasser en attente pour le modifier
          </div>
        } @else {
          @if (backToReview()) {
            <small class="text-color-secondary line-height-3">
              <i class="pi pi-info-circle mr-1"></i>Enregistrer vos modifications renverra ce
              justificatif en vérification.
            </small>
          }
          <app-proof-editor-actions
            [inline]="inline()"
            [dirty]="dirty()"
            [deleted]="proof().is_deleted"
            [valid]="valid()"
            [saving]="saving()"
            (save)="save()"
            (reset)="reset()"
            (toggleDeleted)="toggleDeleted()"
          />
        }
      </div>
    </ng-template>
  `,
})
export class ProofEditorComponent {
  readonly store = inject(ReferenceDataStore);
  readonly auth = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(ExpenseProofsClient);
  private readonly messageService = inject(MessageService);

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
    this.run(
      this.client.update_expense_proof(this.proof().id, this.updateRequest()),
      'Dépense mise à jour',
    );
  }

  toggleDeleted(): void {
    const id = this.proof().id;
    this.run(
      this.proof().is_deleted
        ? this.client.restore_expense_proof(id)
        : this.client.mark_expense_proof_deleted(id),
      this.proof().is_deleted ? 'Dépense restaurée' : 'Dépense marquée comme supprimée',
    );
  }

  private run(request: Observable<ExpenseProofResponse>, success: string): void {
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
