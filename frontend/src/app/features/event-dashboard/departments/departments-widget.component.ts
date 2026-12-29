import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { forkJoin } from 'rxjs';

import {
  DepartmentBalanceResponse,
  DepartmentBudgetRequest,
  DepartmentBudgetResponse,
  DepartmentBudgetsClient,
  OccurrenceResponse,
  ReportingClient,
} from '../../../core/api/api-client';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadFile } from '../../../core/utils/files';
import { BudgetItemsDialogComponent, BudgetListing } from './budget-items-dialog.component';
import { DepartmentEditDialogComponent } from './department-edit-dialog.component';
import { DepartmentRow, departmentRows } from './department-rows';
import { DepartmentsChartsComponent } from './departments-charts.component';
import { DepartmentsSummaryComponent } from './departments-summary.component';
import { DepartmentsTableComponent } from './departments-table.component';

/** « Budget & pôles »: loads the occurrence's budgets and ties the parts below together. */
@Component({
  selector: 'app-departments-widget',
  imports: [
    ProgressSpinnerModule,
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
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly budgets = signal<DepartmentBudgetResponse[]>([]);
  readonly balances = signal<DepartmentBalanceResponse[]>([]);
  /** Income attached to no pôle (ticket sales, grants…): in the result, in no pôle's budget. */
  readonly generalEarned = signal(0);
  readonly loading = signal(false);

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
    effect(() => {
      this.occurrence();
      this.load();
    });
  }

  load(): void {
    const occurrenceId = this.occurrence().id;
    this.loading.set(true);
    forkJoin({
      budgets: this.budgetsClient.get_department_budgets(occurrenceId),
      budget: this.reportingClient.get_occurrence_budget(occurrenceId),
    }).subscribe({
      next: ({ budgets, budget }) => {
        this.budgets.set(budgets);
        this.balances.set(budget.departments);
        this.generalEarned.set(budget.general_earned);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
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
        this.occurrence().id,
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
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
          this.load();
        },
      });
  }

  onEdited(): void {
    this.editing.set(null);
    this.load();
  }

  exportCsv(): void {
    this.reportingClient.export_occurrence_budget_csv(this.occurrence().id).subscribe({
      next: (file) => downloadFile(file, `budget-${this.occurrence().name}.csv`),
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }

  showItems(row: DepartmentRow): void {
    const { id, name, icon } = row.department;
    this.listing.set({ title: `${name} - Budget`, icon, departmentId: id });
  }

  showGeneralIncome(): void {
    this.listing.set({ title: 'Recettes générales', departmentId: null });
  }
}
