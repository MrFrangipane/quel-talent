import { CurrencyPipe } from '@angular/common';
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
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from './load-state.component';
import { ProofCompactCellsComponent } from './proof-compact-cells.component';
import { ProofFullCellsComponent } from './proof-full-cells.component';
import { balanceDue, ProofRow, proofSearchText } from './proof-rows';
import { SearchFieldComponent } from './search-field.component';

/** Expense proofs list (legacy `app-proof-table`), `user` or `accountant` mode. */
@Component({
  selector: 'app-proof-table',
  imports: [
    TooltipModule,
    SearchFieldComponent,
    CurrencyPipe,
    ButtonModule,
    LoadStateComponent,
    TableModule,
    ProofCompactCellsComponent,
    ProofFullCellsComponent,
  ],
  templateUrl: './proof-table.component.html',
})
export class ProofTableComponent {
  readonly store = inject(ReferenceDataStore);

  constructor() {
    effect(() => {
      const proofs = this.sortedRows().map((row) => row.proof);
      untracked(() => this.order.emit(proofs));
    });
  }

  readonly proofs = input.required<ExpenseProofResponse[]>();
  readonly mode = input<'user' | 'accountant'>('user');
  readonly state = input.required<LoadState>();
  /** One cell per proof, no action buttons: a narrow list where clicking a row opens it
   *  (beside a panel, or on phones where the full columns would scroll sideways). */
  readonly compact = input(false);
  readonly height = input('calc(100vh - 220px)');
  readonly selected = input<ExpenseProofResponse | null>(null);

  readonly picked = output<ExpenseProofResponse>();
  readonly details = output<ExpenseProofResponse>();
  readonly refresh = output<void>();
  /** The proofs in the order shown (search and sort applied), e.g. for previous / next. */
  readonly order = output<ExpenseProofResponse[]>();

  readonly search = signal('');

  readonly rows = computed<ProofRow[]>(() => {
    const term = this.search().trim().toLowerCase();
    const rows = this.proofs().map((proof) => ({
      proof,
      search: proofSearchText(proof, this.store),
    }));
    return term ? rows.filter((row) => row.search.includes(term)) : rows;
  });
  /** Sorted here too (the table sorts the same way), so the shown order can be told to the host. */
  readonly sortField = signal('proof.id');
  readonly sortOrder = signal(-1);
  readonly sortedRows = computed(() => {
    const key = this.sortField().replace(/^proof\./, '') as keyof ExpenseProofResponse;
    const order = this.sortOrder();
    return [...this.rows()].sort(
      (a, b) => (Number(a.proof[key] ?? 0) - Number(b.proof[key] ?? 0)) * order,
    );
  });
  readonly selectedRow = computed(() => {
    const selected = this.selected();
    return selected ? (this.rows().find((row) => row.proof.id === selected.id) ?? null) : null;
  });

  readonly balance = computed(() => balanceDue(this.proofs()));

  /** The names shown come from the reference data: it may be what failed. */
  reload(): void {
    this.store.load();
    this.refresh.emit();
  }

  onSort(event: { field?: string; order?: number }): void {
    if (event.field) this.sortField.set(event.field);
    if (event.order) this.sortOrder.set(event.order);
  }

  onRowSelect(row: ProofRow | ProofRow[] | undefined): void {
    if (row && !Array.isArray(row)) this.picked.emit(row.proof);
  }
}
