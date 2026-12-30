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
import { Messages } from '../../../core/messages.service';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { IncomeProofEditorComponent } from '../../../shared/components/income-proof-editor.component';
import { ProofEditorComponent } from '../../../shared/components/proof-editor.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';

/** What the dialog lists: a pôle's lines, or the general income (departmentId null). */
export interface BudgetListing {
  title: string;
  emoji?: string;
  departmentId: number | null;
}

/** Budget lines behind a figure, each opening its proof. Open while `listing` is set. */
@Component({
  selector: 'app-budget-items-dialog',
  imports: [
    DialogDirective,
    CurrencyPipe,
    DatePipe,
    ButtonModule,
    DialogModule,
    TableModule,
    TooltipModule,
    LoadStateComponent,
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
  private readonly messages = inject(Messages);

  readonly editionId = input.required<number>();
  readonly listing = input<BudgetListing | null>(null);
  readonly closed = output<void>();
  /** A line was edited, deleted or restored: the budget figures are out of date. */
  readonly changed = output<void>();

  readonly items = signal<BudgetItemResponse[]>([]);
  readonly state = new LoadState();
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
  readonly incomeEditor = viewChild(IncomeProofEditorComponent);

  constructor() {
    effect(() => {
      if (!this.listing()) return;
      untracked(() => {
        this.state.reset();
        this.loadItems();
      });
    });
  }

  loadItems(): void {
    const listing = this.listing();
    if (!listing) return;
    const editionId = this.editionId();
    const request =
      listing.departmentId === null
        ? this.reportingClient.get_general_income_items(editionId)
        : this.reportingClient.get_budget_items(editionId, listing.departmentId);
    this.state.run(request, (items) => this.items.set(items));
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
      error: (error) => this.messages.error(error),
    });
  }

  itemKey(item: BudgetItemResponse): string {
    return item.expense_proof_id ? `e${item.expense_proof_id}` : `i${item.income_proof_id}`;
  }

  /** There is no get-by-id endpoint: fetch the edition's proofs and pick the line's one. */
  editItem(item: BudgetItemResponse): void {
    const editionId = this.editionId();
    const fail = (summary: string) => {
      this.editLoadingKey.set(null);
      this.messages.error(summary);
    };
    this.editLoadingKey.set(this.itemKey(item));
    if (item.expense_proof_id) {
      const id = item.expense_proof_id;
      this.expenseClient.get_expense_proofs(editionId, undefined).subscribe({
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
      this.incomeClient.get_income_proofs(editionId).subscribe({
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
