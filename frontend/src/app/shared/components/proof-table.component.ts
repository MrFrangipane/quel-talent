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
import { IconFieldModule } from 'primeng/iconfield';
import { InputIconModule } from 'primeng/inputicon';
import { InputTextModule } from 'primeng/inputtext';
import { TableModule } from 'primeng/table';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { ProofCompactCellsComponent } from './proof-compact-cells.component';
import { ProofFullCellsComponent } from './proof-full-cells.component';
import { balanceDue, ProofRow, proofSearchText } from './proof-rows';

/** Expense proofs list (legacy `app-proof-table`), `user` or `accountant` mode. */
@Component({
  selector: 'app-proof-table',
  imports: [
    CurrencyPipe,
    ButtonModule,
    IconFieldModule,
    InputIconModule,
    InputTextModule,
    TableModule,
    ProofCompactCellsComponent,
    ProofFullCellsComponent,
  ],
  template: `
    <div class="flex flex-wrap gap-2 align-items-center justify-content-end mb-2 text-sm">
      <span>
        {{ mode() === 'user' ? 'Solde' : 'A rembourser' }} : {{ balance() | currency: 'EUR' }}
      </span>
      <span class="flex-grow-1"></span>
      <p-iconfield iconPosition="right" style="max-width: 10rem">
        <input
          pInputText
          placeholder="Recherche"
          class="p-inputtext-sm w-full"
          [value]="search()"
          (input)="search.set($any($event.target).value)"
        />
        @if (search()) {
          <p-inputicon
            styleClass="pi pi-times cursor-pointer"
            role="button"
            tabindex="0"
            aria-label="Effacer la recherche"
            (click)="search.set('')"
            (keydown.enter)="search.set('')"
          />
        }
      </p-iconfield>
      <ng-content />
      <p-button icon="pi pi-refresh" severity="contrast" size="small" (onClick)="refresh.emit()" />
    </div>
    <p-table
      [value]="sortedRows()"
      [loading]="loading()"
      [scrollable]="true"
      [scrollHeight]="height()"
      selectionMode="single"
      [selection]="selectedRow()"
      (onRowSelect)="onRowSelect($event.data)"
      dataKey="proof.id"
      [sortField]="sortField()"
      [sortOrder]="sortOrder()"
      (onSort)="onSort($event)"
      [stripedRows]="true"
      styleClass="text-sm"
    >
      <ng-template #header>
        @if (compact()) {
          <tr class="text-xs">
            <th style="width: 3rem"></th>
            <th pSortableColumn="proof.id">Dépense <p-sortIcon field="proof.id" /></th>
            <th pSortableColumn="proof.amount" style="width: 6rem">
              Montant <p-sortIcon field="proof.amount" />
            </th>
          </tr>
        } @else {
          <tr class="text-xs">
            <th style="width: 3rem"></th>
            <th pSortableColumn="proof.occurrence_id">
              Evènement <p-sortIcon field="proof.occurrence_id" />
            </th>
            @if (mode() === 'accountant') {
              <th pSortableColumn="proof.user_id">Membre <p-sortIcon field="proof.user_id" /></th>
            }
            <th pSortableColumn="proof.id">Détails <p-sortIcon field="proof.id" /></th>
            @if (mode() === 'accountant') {
              <th style="width: 2rem"></th>
              <th>Pôle</th>
            }
            <!-- Frozen so the details button stays on screen when the table scrolls sideways. -->
            <th style="width: 3rem" pFrozenColumn alignFrozen="right"></th>
          </tr>
        }
      </ng-template>
      <ng-template #body let-row>
        @let proof = row.proof;
        @if (compact()) {
          <!-- Narrow list (beside the review panel, or on phones): everything in one cell, the
               row opens it. The member's name leads in accountant mode, the description in user mode. -->
          <tr
            appProofCompactCells
            [proof]="proof"
            [mode]="mode()"
            [pSelectableRow]="row"
            [class.deleted]="proof.is_deleted"
            class="cursor-pointer"
          ></tr>
        } @else {
          <tr
            appProofFullCells
            [proof]="proof"
            [mode]="mode()"
            [pSelectableRow]="row"
            [class.deleted]="proof.is_deleted"
            (details)="details.emit(proof)"
          ></tr>
        }
      </ng-template>
      <ng-template #emptymessage>
        <tr>
          <td colspan="8" class="text-center font-italic">Aucune dépense</td>
        </tr>
      </ng-template>
    </p-table>
  `,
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
  readonly loading = input(false);
  /** One cell per proof, no action buttons: a narrow list where clicking a row opens it
   *  (beside a panel, or on phones where the full columns would scroll sideways). */
  readonly compact = input(false);
  readonly height = input('calc(100vh - 220px)');
  readonly selected = input<ExpenseProofResponse | null>(null);

  readonly select = output<ExpenseProofResponse>();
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

  onSort(event: { field?: string; order?: number }): void {
    if (event.field) this.sortField.set(event.field);
    if (event.order) this.sortOrder.set(event.order);
  }

  onRowSelect(row: ProofRow | ProofRow[] | undefined): void {
    if (row && !Array.isArray(row)) this.select.emit(row.proof);
  }
}
