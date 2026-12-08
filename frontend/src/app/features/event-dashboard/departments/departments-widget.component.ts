import { CurrencyPipe, DatePipe } from '@angular/common';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ChartData, ChartOptions } from 'chart.js';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { ChartModule } from 'primeng/chart';
import { DialogModule } from 'primeng/dialog';
import { DividerModule } from 'primeng/divider';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { SelectModule } from 'primeng/select';
import { TableModule } from 'primeng/table';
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

interface DepartmentCard {
  department: DepartmentResponse;
  budget: DepartmentBudgetResponse | null;
  balance: DepartmentBalanceResponse | null;
  chart: ChartData;
}

@Component({
  selector: 'app-departments-widget',
  imports: [
    CurrencyPipe,
    DatePipe,
    FormsModule,
    ButtonModule,
    CardModule,
    ChartModule,
    DialogModule,
    DividerModule,
    FloatLabelModule,
    InputNumberModule,
    ProgressSpinnerModule,
    SelectModule,
    TableModule,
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

  readonly cards = computed<DepartmentCard[]>(() => {
    const style = getComputedStyle(document.documentElement);
    return this.store.departments().map((department) => {
      const balance = this.balances().find((item) => item.department_id === department.id) ?? null;
      return {
        department,
        budget: this.budgets().find((item) => item.department_id === department.id) ?? null,
        balance,
        chart: {
          labels: [''],
          datasets: [
            ['Alloué', balance?.allocated ?? 0, '--p-stone-400'],
            ['Récolté', balance?.earned ?? 0, '--p-lime-400'],
            ['Dépensé', balance?.spent ?? 0, '--p-rose-400'],
            ['Balance', balance?.balance ?? 0, '--p-sky-400'],
          ].map(([label, value, color]) => ({
            label: label as string,
            data: [value as number],
            backgroundColor: style.getPropertyValue(color as string),
            borderWidth: 0,
          })),
        },
      };
    });
  });

  readonly chartOptions: ChartOptions = { plugins: { legend: { display: true } } };

  // Edit dialog
  readonly editing = signal<DepartmentCard | null>(null);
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
  readonly listing = signal<DepartmentCard | null>(null);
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
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }

  edit(card: DepartmentCard): void {
    this.allocatedBudget = card.budget?.allocated_budget ?? 0;
    this.people = {
      chief: card.budget?.chief_user_id ?? null,
      deputyChief: card.budget?.deputy_chief_user_id ?? null,
      deputyChief2: card.budget?.deputy_chief_2_user_id ?? null,
    };
    this.editing.set(card);
  }

  save(): void {
    const card = this.editing();
    if (!card) return;
    this.saving.set(true);
    this.budgetsClient
      .save_department_budget(
        this.occurrence().id,
        card.department.id,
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

  showItems(card: DepartmentCard): void {
    this.listing.set(card);
    this.loadItems();
  }

  loadItems(): void {
    const card = this.listing();
    if (!card) return;
    this.itemsLoading.set(true);
    this.reportingClient.get_budget_items(this.occurrence().id, card.department.id).subscribe({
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
