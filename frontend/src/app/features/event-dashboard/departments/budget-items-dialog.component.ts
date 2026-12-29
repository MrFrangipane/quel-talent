import { CurrencyPipe, DatePipe } from '@angular/common';
import {
  Component,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import {
  BudgetItemResponse,
  ExpenseProofResponse,
  ExpenseProofsClient,
  IncomeProofResponse,
  IncomeProofsClient,
  ReportingClient,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { IncomeProofEditorComponent } from '../../../shared/components/income-proof-editor.component';
import { ProofEditorComponent } from '../../../shared/components/proof-editor.component';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../../shared/directives/no-touch-autofocus.directive';

/** What the dialog lists: a pôle's lines, or the general income (departmentId null). */
export interface BudgetListing {
  title: string;
  icon?: string;
  departmentId: number | null;
}

/** Budget lines behind a figure, each opening its proof. Open while `listing` is set. */
@Component({
  selector: 'app-budget-items-dialog',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    CurrencyPipe,
    DatePipe,
    ButtonModule,
    DialogModule,
    TableModule,
    TooltipModule,
    ProofEditorComponent,
    IncomeProofEditorComponent,
  ],
  templateUrl: './budget-items-dialog.component.html',
  styleUrl: './budget-items-dialog.component.scss',
})
export class BudgetItemsDialogComponent {
  private readonly reportingClient = inject(ReportingClient);
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);
  private readonly messageService = inject(MessageService);

  readonly occurrenceId = input.required<number>();
  readonly listing = input<BudgetListing | null>(null);
  readonly closed = output<void>();
  /** A line was edited, deleted or restored: the budget figures are out of date. */
  readonly changed = output<void>();

  readonly items = signal<BudgetItemResponse[]>([]);
  readonly itemsLoading = signal(false);
  /** Line whose proof is being fetched before the editor opens. */
  readonly editLoadingKey = signal<string | null>(null);
  /** Proof behind a ledger line, open in the editor dialog. */
  readonly editingProof = signal<
    | { kind: 'expense'; proof: ExpenseProofResponse }
    | { kind: 'income'; proof: IncomeProofResponse }
    | null
  >(null);
  /** The expense being edited: closing its dialog asks before dropping its edits. */
  readonly proofEditor = viewChild(ProofEditorComponent);

  constructor() {
    effect(() => {
      if (this.listing()) untracked(() => this.loadItems());
    });
  }

  loadItems(): void {
    const listing = this.listing();
    if (!listing) return;
    const occurrenceId = this.occurrenceId();
    this.items.set([]);
    this.itemsLoading.set(true);
    const request =
      listing.departmentId === null
        ? this.reportingClient.get_general_income_items(occurrenceId)
        : this.reportingClient.get_budget_items(occurrenceId, listing.departmentId);
    request.subscribe({
      next: (items) => {
        this.items.set(items);
        this.itemsLoading.set(false);
      },
      error: (error) => {
        this.itemsLoading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  toggleItem(item: BudgetItemResponse): void {
    let request: Observable<unknown>;
    if (item.expense_proof_id) {
      request = item.is_deleted
        ? this.expenseClient.restore_expense_proof(item.expense_proof_id)
        : this.expenseClient.mark_expense_proof_deleted(item.expense_proof_id);
    } else if (item.income_proof_id) {
      request = item.is_deleted
        ? this.incomeClient.restore_income_proof(item.income_proof_id)
        : this.incomeClient.mark_income_proof_deleted(item.income_proof_id);
    } else {
      return;
    }
    request.subscribe({
      next: () => {
        this.loadItems();
        this.changed.emit();
      },
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }

  itemKey(item: BudgetItemResponse): string {
    return item.expense_proof_id ? `e${item.expense_proof_id}` : `i${item.income_proof_id}`;
  }

  /** There is no get-by-id endpoint: fetch the occurrence's proofs and pick the line's one. */
  editItem(item: BudgetItemResponse): void {
    const occurrenceId = this.occurrenceId();
    const fail = (summary: string) => {
      this.editLoadingKey.set(null);
      this.messageService.add({ severity: 'error', summary });
    };
    this.editLoadingKey.set(this.itemKey(item));
    if (item.expense_proof_id) {
      const id = item.expense_proof_id;
      this.expenseClient.get_expense_proofs(occurrenceId, undefined).subscribe({
        next: (proofs) => {
          const proof = proofs.find((p) => p.id === id);
          if (!proof) return fail('Dépense introuvable');
          this.editLoadingKey.set(null);
          this.editingProof.set({ kind: 'expense', proof });
        },
        error: (error) => fail(apiErrorMessage(error)),
      });
    } else if (item.income_proof_id) {
      const id = item.income_proof_id;
      this.incomeClient.get_income_proofs(occurrenceId).subscribe({
        next: (proofs) => {
          const proof = proofs.find((p) => p.id === id);
          if (!proof) return fail('Recette introuvable');
          this.editLoadingKey.set(null);
          this.editingProof.set({ kind: 'income', proof });
        },
        error: (error) => fail(apiErrorMessage(error)),
      });
    }
  }

  onProofSaved(): void {
    this.editingProof.set(null);
    this.loadItems();
    this.changed.emit();
  }
}
