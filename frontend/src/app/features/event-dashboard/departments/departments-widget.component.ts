import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { forkJoin } from 'rxjs';

import {
  DepartmentBalanceResponse,
  DepartmentBudgetRequest,
  DepartmentBudgetResponse,
  DepartmentBudgetsClient,
  EditionResponse,
  ReportingClient,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { downloadFile } from '../../../core/utils/files';
import { BudgetItemsDialogComponent, BudgetListing } from './budget-items-dialog.component';
import { DepartmentEditDialogComponent } from './department-edit-dialog.component';
import { DepartmentRow, departmentRows } from './department-rows';
import { DepartmentsChartsComponent } from './departments-charts.component';
import { DepartmentsSummaryComponent } from './departments-summary.component';
import { DepartmentsTableComponent } from './departments-table.component';

/** « Budget & pôles »: loads the edition's budgets and ties the parts below together. */
@Component({
  selector: 'app-departments-widget',
  imports: [
    LoadStateComponent,
    BudgetItemsDialogComponent,
    DepartmentEditDialogComponent,
    DepartmentsChartsComponent,
    DepartmentsSummaryComponent,
    DepartmentsTableComponent,
  ],
  templateUrl: './departments-widget.component.html',
})
export class DepartmentsWidgetComponent {
  private readonly store = inject(ReferenceDataStore);
  private readonly budgetsClient = inject(DepartmentBudgetsClient);
  private readonly reportingClient = inject(ReportingClient);
  private readonly messages = inject(Messages);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  readonly budgets = signal<DepartmentBudgetResponse[]>([]);
  readonly balances = signal<DepartmentBalanceResponse[]>([]);
  /** Income attached to no pôle (ticket sales, grants…): in the result, in no pôle's budget. */
  readonly generalEarned = signal(0);
  readonly state = new LoadState();

  readonly rows = computed(() =>
    departmentRows(this.store.departments(), this.balances(), this.budgets(), (id) =>
      this.store.userName(id),
    ),
  );
  readonly activeRows = computed(() => this.rows().filter((row) => !row.idle));

  /** Pôle open in the edit dialog. */
  readonly editing = signal<DepartmentRow | null>(null);
  /** Ledger open in the budget lines dialog. */
  readonly listing = signal<BudgetListing | null>(null);
  /** Department whose allocation is being saved. */
  readonly savingAllocatedId = signal<number | null>(null);

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.editionId();
      untracked(() => {
        this.state.reset();
        this.load();
      });
    });
  }

  load(): void {
    const editionId = this.editionId();
    const request = forkJoin({
      budgets: this.budgetsClient.get_department_budgets(editionId),
      budget: this.reportingClient.get_edition_budget(editionId),
    });
    this.state.run(request, ({ budgets, budget }) => {
      this.budgets.set(budgets);
      this.balances.set(budget.departments);
      this.generalEarned.set(budget.general_earned);
    });
  }

  saveAllocated(row: DepartmentRow, allocated: number): void {
    // Shown at once (Reste, totals, charts follow); the reload confirms or reverts it.
    this.balances.update((items) =>
      items.map((item) =>
        item.department_id === row.department.id
          ? new DepartmentBalanceResponse({
              ...item,
              allocated,
              allocated_balance: allocated + item.earned - item.spent,
            })
          : item,
      ),
    );
    this.savingAllocatedId.set(row.department.id);
    this.budgetsClient
      .save_department_budget(
        this.edition().id,
        row.department.id,
        new DepartmentBudgetRequest({
          allocated_budget: allocated,
          chief_user_id: row.budget?.chief_user_id ?? undefined,
          deputy_chief_user_id: row.budget?.deputy_chief_user_id ?? undefined,
          deputy_chief_2_user_id: row.budget?.deputy_chief_2_user_id ?? undefined,
        }),
      )
      .subscribe({
        next: () => {
          this.savingAllocatedId.set(null);
          this.load();
        },
        error: (error) => {
          this.savingAllocatedId.set(null);
          this.messages.error(error);
          this.load();
        },
      });
  }

  onEdited(): void {
    this.editing.set(null);
    this.load();
  }

  exportCsv(): void {
    this.reportingClient.export_edition_budget_csv(this.edition().id).subscribe({
      next: (file) => downloadFile(file, `budget-${this.edition().name}.csv`),
      error: (error) => this.messages.error(error),
    });
  }

  showItems(row: DepartmentRow): void {
    const { id, name, emoji } = row.department;
    this.listing.set({ title: `${name} - Budget`, emoji, departmentId: id });
  }

  showGeneralIncome(): void {
    this.listing.set({ title: 'Recettes générales', departmentId: null });
  }
}
