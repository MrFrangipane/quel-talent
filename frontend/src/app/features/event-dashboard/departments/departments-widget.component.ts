import { CurrencyPipe, DatePipe, PercentPipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ChartData, ChartOptions } from 'chart.js';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { ChartModule } from 'primeng/chart';
import { DialogModule } from 'primeng/dialog';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';
import { forkJoin, Observable } from 'rxjs';

import {
  BudgetItemResponse,
  DepartmentBalanceResponse,
  DepartmentBudgetRequest,
  DepartmentBudgetResponse,
  DepartmentBudgetsClient,
  DepartmentResponse,
  ExpenseProofsClient,
  IncomeProofsClient,
  OccurrenceResponse,
  ReportingClient,
  Role,
} from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadFile } from '../../../core/utils/files';

interface DepartmentRow {
  department: DepartmentResponse;
  budget: DepartmentBudgetResponse | null;
  // Flattened so p-table can sort on them.
  name: string;
  chief: string;
  deputies: string[];
  allocated: number;
  /** The pôle's own income (merch, bar…), which it may spend again. */
  earned: number;
  spent: number;
  /** What is left of the allocation, counting the pôle's own income as extra budget. */
  remaining: number;
  /** spent / (allocated + earned); null when nothing moved, Infinity when spent without budget. */
  consumption: number | null;
  idle: boolean;
}

function cssColor(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

@Component({
  selector: 'app-departments-widget',
  imports: [
    CurrencyPipe,
    DatePipe,
    PercentPipe,
    FormsModule,
    ButtonModule,
    ChartModule,
    DialogModule,
    FloatLabelModule,
    InputNumberModule,
    ProgressSpinnerModule,
    SelectModule,
    TableModule,
    TagModule,
    TooltipModule,
  ],
  templateUrl: './departments-widget.component.html',
  styleUrl: './departments-widget.component.scss',
})
export class DepartmentsWidgetComponent {
  readonly store = inject(ReferenceDataStore);
  readonly authService = inject(AuthService);
  private readonly budgetsClient = inject(DepartmentBudgetsClient);
  private readonly reportingClient = inject(ReportingClient);
  private readonly expenseClient = inject(ExpenseProofsClient);
  private readonly incomeClient = inject(IncomeProofsClient);
  private readonly messageService = inject(MessageService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly budgets = signal<DepartmentBudgetResponse[]>([]);
  readonly balances = signal<DepartmentBalanceResponse[]>([]);
  /** Income attached to no pôle (ticket sales, grants…): in the result, in no pôle's budget. */
  readonly generalEarned = signal(0);
  readonly loading = signal(false);

  readonly staffMembers = computed(() =>
    this.store
      .users()
      .filter(
        (user) =>
          user.is_active && (user.roles.includes(Role.Staff) || user.roles.includes(Role.Admin)),
      )
      .sort((a, b) => a.display_name.localeCompare(b.display_name)),
  );

  protected readonly Infinity = Infinity;
  private readonly currency = new CurrencyPipe('fr-FR');

  readonly rows = computed<DepartmentRow[]>(() =>
    this.store.departments().map((department) => {
      const balance = this.balances().find((item) => item.department_id === department.id);
      const budget = this.budgets().find((item) => item.department_id === department.id) ?? null;
      const allocated = balance?.allocated ?? 0;
      const earned = balance?.earned ?? 0;
      const spent = balance?.spent ?? 0;
      const available = allocated + earned;
      return {
        department,
        budget,
        name: department.name,
        chief: this.store.userName(budget?.chief_user_id) || '',
        deputies: [budget?.deputy_chief_user_id, budget?.deputy_chief_2_user_id]
          .map((id) => this.store.userName(id))
          .filter((name): name is string => !!name),
        allocated,
        earned,
        spent,
        remaining: balance?.allocated_balance ?? available - spent,
        consumption: available > 0 ? spent / available : spent > 0 ? Infinity : null,
        idle: !allocated && !earned && !spent,
      };
    }),
  );

  /** The "Recettes" column only shows when a pôle has income of its own. */
  readonly hasDepartmentIncome = computed(() => this.rows().some((row) => row.earned !== 0));

  /** Event result: all income (general + pôles) minus all spending. */
  readonly result = computed(
    () => this.generalEarned() + this.totals().earned - this.totals().spent,
  );

  readonly totals = computed(() => {
    const rows = this.rows();
    const sum = (key: 'allocated' | 'earned' | 'spent' | 'remaining') =>
      rows.reduce((total, row) => total + row[key], 0);
    const available = sum('allocated') + sum('earned');
    return {
      allocated: sum('allocated'),
      earned: sum('earned'),
      spent: sum('spent'),
      /** Sum of the overruns (≤ 0): what the pôles over budget spent beyond it. */
      overrun: rows.reduce((total, row) => total + Math.min(row.remaining, 0), 0),
      remaining: sum('remaining'),
      consumption: available > 0 ? sum('spent') / available : null,
    };
  });

  // Overview: remaining budget per pôle, most over budget first, idle pôles left out.
  readonly overviewRows = computed(() =>
    this.rows()
      .filter((row) => !row.idle)
      .sort((a, b) => a.remaining - b.remaining),
  );

  readonly overviewOpen = signal(false);
  readonly overBudgetCount = computed(
    () => this.overviewRows().filter((row) => row.remaining < 0).length,
  );

  readonly overviewData = computed<ChartData>(() => {
    const rows = this.overviewRows();
    const negative = cssColor('--p-red-400');
    const positive = cssColor('--p-green-400');
    return {
      labels: rows.map((row) => row.name),
      datasets: [
        {
          label: 'Reste',
          data: rows.map((row) => row.remaining),
          backgroundColor: rows.map((row) => (row.remaining < 0 ? negative : positive)),
          borderWidth: 0,
          borderRadius: 3,
          barThickness: 14,
        },
      ],
    };
  });

  readonly overviewHeight = computed(
    () => `${Math.max(this.overviewRows().length, 1) * 1.6 + 2}rem`,
  );

  readonly overviewOptions: ChartOptions<'bar'> = {
    indexAxis: 'y',
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (context) => `Reste : ${this.formatEuro(context.parsed.x ?? 0)}`,
        },
      },
    },
    scales: {
      x: {
        grid: {
          color: (context) =>
            context.tick?.value === 0
              ? cssColor('--p-text-muted-color')
              : cssColor('--p-content-border-color'),
        },
        ticks: {
          color: cssColor('--p-text-muted-color'),
          callback: (value) => this.formatEuro(Number(value)),
        },
      },
      y: {
        grid: { display: false },
        ticks: { color: cssColor('--p-text-color') },
      },
    },
  };

  // Share of each pôle in the allocation and in the spending. Both are always positive, so a
  // doughnut reads right; the balance can be negative and stays in the bar chart above.
  readonly shareOpen = signal(false);
  readonly shareCharts = computed(() => {
    const rows = this.overviewRows();
    // Same pôles in the same order in both charts, so a pôle keeps its colour.
    const chart = (title: string, key: 'allocated' | 'spent') => ({
      title,
      data: {
        labels: rows.map((row) => row.name),
        datasets: [{ data: rows.map((row) => row[key]), borderWidth: 0 }],
      } as ChartData<'doughnut'>,
    });
    return [chart('Alloué', 'allocated'), chart('Dépensé', 'spent')];
  });

  readonly shareOptions: ChartOptions<'doughnut'> = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { position: 'bottom', labels: { color: cssColor('--p-text-color'), boxWidth: 12 } },
      tooltip: {
        callbacks: {
          label: (context) => {
            const values = context.dataset.data as number[];
            const total = values.reduce((sum, value) => sum + value, 0);
            const share = total ? Math.round((context.parsed / total) * 100) : 0;
            return `${this.formatEuro(context.parsed)} (${share} %)`;
          },
        },
      },
    },
  };

  private formatEuro(value: number): string {
    return this.currency.transform(value, 'EUR', 'symbol', '1.0-0') ?? '';
  }

  consumptionLevel(consumption: number | null): 'ok' | 'warn' | 'over' {
    if (consumption === null || consumption < 0.8) return 'ok';
    return consumption <= 1 ? 'warn' : 'over';
  }

  // Edit dialog
  readonly editing = signal<DepartmentRow | null>(null);
  readonly saving = signal(false);
  allocatedBudget = 0;
  readonly peopleFields = [
    { label: 'Responsable', key: 'chief' },
    { label: 'Adjoint·e 1', key: 'deputyChief' },
    { label: 'Adjoint·e 2', key: 'deputyChief2' },
  ] as const;
  people: Record<'chief' | 'deputyChief' | 'deputyChief2', string | null> = {
    chief: null,
    deputyChief: null,
    deputyChief2: null,
  };

  // Budget items dialog
  /** Ledger shown in the dialog: a pôle's lines, or the general income (departmentId null). */
  readonly listing = signal<{ title: string; departmentId: number | null } | null>(null);
  readonly items = signal<BudgetItemResponse[]>([]);
  readonly itemsLoading = signal(false);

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

  edit(row: DepartmentRow): void {
    this.allocatedBudget = row.budget?.allocated_budget ?? 0;
    this.people = {
      chief: row.budget?.chief_user_id ?? null,
      deputyChief: row.budget?.deputy_chief_user_id ?? null,
      deputyChief2: row.budget?.deputy_chief_2_user_id ?? null,
    };
    this.editing.set(row);
  }

  save(): void {
    const row = this.editing();
    if (!row) return;
    this.saving.set(true);
    this.budgetsClient
      .save_department_budget(
        this.occurrence().id,
        row.department.id,
        new DepartmentBudgetRequest({
          allocated_budget: this.allocatedBudget ?? 0,
          chief_user_id: this.people.chief ?? undefined,
          deputy_chief_user_id: this.people.deputyChief ?? undefined,
          deputy_chief_2_user_id: this.people.deputyChief2 ?? undefined,
        }),
      )
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.editing.set(null);
          this.load();
        },
        error: (error) => {
          this.saving.set(false);
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        },
      });
  }

  exportCsv(): void {
    this.reportingClient.export_occurrence_budget_csv(this.occurrence().id).subscribe({
      next: (file) => downloadFile(file, `budget-${this.occurrence().name}.csv`),
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }

  showItems(row: DepartmentRow): void {
    this.listing.set({ title: `${row.department.name} - Budget`, departmentId: row.department.id });
    this.loadItems();
  }

  showGeneralIncome(): void {
    this.listing.set({ title: 'Recettes générales', departmentId: null });
    this.loadItems();
  }

  loadItems(): void {
    const listing = this.listing();
    if (!listing) return;
    const occurrenceId = this.occurrence().id;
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
        this.load();
      },
      error: (error) =>
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) }),
    });
  }
}
