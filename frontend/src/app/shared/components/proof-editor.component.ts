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
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { DatePickerModule } from 'primeng/datepicker';
import { IftaLabelModule } from 'primeng/iftalabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';
import { SelectModule } from 'primeng/select';
import { Observable } from 'rxjs';

import {
  ExpenseProofResponse,
  ExpenseProofsClient,
  UpdateExpenseProofRequest,
} from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { apiErrorMessage } from '../../core/utils/api-error';
import { fromApiDate, toApiDate } from '../../core/utils/dates';
import { ProofEditorFrameComponent } from './proof-editor-frame.component';
import { ReportEmailButtonComponent } from './report-email-button.component';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Edit an expense proof (legacy `app-proof-editor`). Read-only when locked in a report, or for its
 * owner once its state no longer allows them to edit it (validated, paid...): accountants still can. */
@Component({
  selector: 'app-proof-editor',
  imports: [
    NoTouchAutofocusDirective,
    NgTemplateOutlet,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    DatePickerModule,
    IftaLabelModule,
    InputNumberModule,
    InputTextModule,
    SelectModule,
    ProofEditorFrameComponent,
    ReportEmailButtonComponent,
  ],
  template: `
    @if (framed()) {
      <app-proof-editor-frame [proofId]="proof().id" [pageCount]="proof().page_count">
        <ng-container [ngTemplateOutlet]="form" />
      </app-proof-editor-frame>
    } @else {
      <ng-container [ngTemplateOutlet]="form" />
    }

    <ng-template #form>
      @let locked = proof().is_locked || ownerLocked();
      <div class="flex flex-column gap-2 w-full">
        <p-iftalabel>
          <p-select
            inputId="editor-event"
            [options]="store.events()"
            optionValue="id"
            [ngModel]="eventId()"
            (ngModelChange)="onEventChange($event)"
            [disabled]="locked"
            appendTo="body"
            styleClass="w-full"
          >
            <ng-template #selectedItem let-item>{{ item.emoji }} {{ item.name }}</ng-template>
            <ng-template #item let-item>{{ item.emoji }} {{ item.name }}</ng-template>
          </p-select>
          <label for="editor-event">Evènement</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-select
            inputId="editor-occurrence"
            [options]="occurrences()"
            optionLabel="name"
            optionValue="id"
            [(ngModel)]="occurrenceId"
            [disabled]="locked"
            appendTo="body"
            styleClass="w-full"
          />
          <label for="editor-occurrence">Occurrence</label>
        </p-iftalabel>
        <p-iftalabel>
          <input
            pInputText
            id="editor-description"
            [(ngModel)]="description"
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
              [(ngModel)]="amount"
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
              [(ngModel)]="date"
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
          <p-select
            inputId="editor-department"
            [options]="store.departments()"
            optionValue="id"
            [(ngModel)]="departmentId"
            [disabled]="locked"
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
          <label for="editor-department">Pôle</label>
        </p-iftalabel>
        <p-iftalabel>
          <p-select
            inputId="editor-type"
            [options]="store.expenseTypes()"
            optionValue="id"
            [(ngModel)]="expenseTypeId"
            [disabled]="locked"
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
          <label for="editor-type">Type de dépense</label>
        </p-iftalabel>
        <div class="flex align-items-center">
          <p-checkbox
            inputId="editor-internal"
            [binary]="true"
            [(ngModel)]="isInternal"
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
          @if (auth.isAccountant() && proof().report_id; as reportId) {
            <div class="text-center">
              <app-report-email-button [reportId]="reportId" />
            </div>
          }
        } @else if (ownerLocked()) {
          <div class="mt-2 text-center font-italic line-height-3">
            <i class="pi pi-lock mr-2"></i>Déjà traité ({{ proof().state.name }}) : demandez à un
            trésorier de le repasser en attente pour le modifier
          </div>
        } @else if (inline()) {
          <!-- Review workspace: the fields are the details; the decision saves pending changes. -->
          @if (dirty()) {
            <div class="flex gap-2">
              <p-button
                label="Annuler les modifications"
                severity="secondary"
                [text]="true"
                size="small"
                class="flex-1"
                [fluid]="true"
                [disabled]="saving()"
                (onClick)="reset()"
              />
              <p-button
                label="Enregistrer"
                icon="pi pi-save"
                severity="secondary"
                [outlined]="true"
                size="small"
                class="flex-1"
                [fluid]="true"
                [loading]="saving()"
                [disabled]="!valid()"
                (onClick)="save()"
              />
            </div>
          } @else {
            <p-button
              [label]="proof().is_deleted ? 'Restaurer' : 'Marquer comme supprimé'"
              [icon]="proof().is_deleted ? 'pi pi-refresh' : 'pi pi-trash'"
              [severity]="proof().is_deleted ? 'secondary' : 'danger'"
              [text]="true"
              size="small"
              [loading]="saving()"
              (onClick)="toggleDeleted()"
            />
          }
        } @else {
          @if (backToReview()) {
            <small class="text-color-secondary line-height-3">
              <i class="pi pi-info-circle mr-1"></i>Enregistrer vos modifications renverra ce
              justificatif en vérification.
            </small>
          }
          <!-- Stacked full width (the editor is at most 26rem wide), the main action on top. -->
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
              [disabled]="!valid()"
              (onClick)="save()"
            />
          </div>
        }
      </div>
    </ng-template>
  `,
})
export class ProofEditorComponent {
  readonly store = inject(ReferenceDataStore);
  readonly auth = inject(AuthService);
  private readonly client = inject(ExpenseProofsClient);
  private readonly messageService = inject(MessageService);

  readonly proof = input.required<ExpenseProofResponse>();
  readonly saved = output<ExpenseProofResponse>();
  /** False when the host already shows the proof (the review workspace). */
  readonly framed = input(true);
  /** Review workspace: always editable, compact actions shown once something changed. */
  readonly inline = input(false);

  /** Same rule as the server: owners edit only in the states that allow it, accountants always. */
  readonly ownerLocked = computed(
    () => !this.auth.isAccountant() && !this.proof().state.editable_by_owner,
  );
  /** An owner fixing a proof outside the default state (e.g. rejected) sends it back to review. */
  readonly backToReview = computed(
    () => !this.auth.isAccountant() && !this.proof().state.is_default,
  );

  readonly eventId = signal<number | null>(null);
  readonly occurrences = computed(() => this.store.occurrencesOf(this.eventId()));
  readonly saving = signal(false);
  readonly occurrenceId = signal<number | null>(null);
  readonly departmentId = signal<number | null>(null);
  readonly expenseTypeId = signal<number | null>(null);
  readonly amount = signal<number | null>(0);
  readonly description = signal('');
  readonly date = signal<Date | null>(null);
  readonly isInternal = signal(false);

  readonly valid = computed(
    () =>
      !!this.occurrenceId() &&
      !!this.departmentId() &&
      !!this.expenseTypeId() &&
      !!this.description().trim() &&
      !!this.date(),
  );

  /** The form differs from the saved proof. */
  readonly dirty = computed(() => {
    const proof = this.proof();
    const date = this.date();
    return (
      this.eventId() !== proof.event_id ||
      this.occurrenceId() !== proof.occurrence_id ||
      this.departmentId() !== proof.department_id ||
      this.expenseTypeId() !== proof.expense_type_id ||
      (this.amount() ?? 0) !== proof.amount ||
      this.description().trim() !== proof.description ||
      (date ? toApiDate(date) : null) !== proof.date.slice(0, 10) ||
      this.isInternal() !== proof.is_internal
    );
  });

  constructor() {
    effect(() => {
      this.proof();
      untracked(() => this.reset());
    });
  }

  /** Back to the saved values. */
  reset(): void {
    const proof = this.proof();
    this.eventId.set(proof.event_id);
    this.occurrenceId.set(proof.occurrence_id);
    this.departmentId.set(proof.department_id);
    this.expenseTypeId.set(proof.expense_type_id);
    this.amount.set(proof.amount);
    this.description.set(proof.description);
    this.date.set(fromApiDate(proof.date));
    this.isInternal.set(proof.is_internal);
  }

  onEventChange(eventId: number): void {
    this.eventId.set(eventId);
    this.occurrenceId.set(this.store.occurrencesOf(eventId)[0]?.id ?? null);
  }

  /** The update the form describes, for a host that saves it along with something else. */
  updateRequest(): UpdateExpenseProofRequest {
    return new UpdateExpenseProofRequest({
      event_id: this.eventId()!,
      occurrence_id: this.occurrenceId()!,
      department_id: this.departmentId()!,
      expense_type_id: this.expenseTypeId()!,
      amount: this.amount() ?? 0,
      date: toApiDate(this.date()!),
      description: this.description().trim(),
      is_internal: this.isInternal(),
    });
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
