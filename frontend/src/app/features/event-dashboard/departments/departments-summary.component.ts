import { CurrencyPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import { Permission } from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { ConsumptionBarComponent } from './consumption-bar.component';
import { DepartmentRow, departmentTotals } from './department-rows';

/** Headline figures of an occurrence: pôle budgets, general income and the event's result. */
@Component({
  selector: 'app-departments-summary',
  imports: [CurrencyPipe, PercentPipe, ButtonModule, TooltipModule, ConsumptionBarComponent],
  templateUrl: './departments-summary.component.html',
  styleUrl: './departments-summary.component.scss',
})
export class DepartmentsSummaryComponent {
  readonly authService = inject(AuthService);
  readonly Permission = Permission;

  readonly rows = input.required<DepartmentRow[]>();
  /** Income attached to no pôle (ticket sales, grants…): in the result, in no pôle's budget. */
  readonly generalEarned = input.required<number>();
  readonly showGeneralIncome = output<void>();
  readonly exportCsv = output<void>();

  readonly totals = computed(() => departmentTotals(this.rows()));
  readonly hasDepartmentIncome = computed(() => this.rows().some((row) => row.earned !== 0));
  readonly overBudgetCount = computed(() => this.rows().filter((row) => row.remaining < 0).length);

  /** All income of the occurrence: general + the pôles' own. */
  readonly income = computed(() => this.generalEarned() + this.totals().earned);

  /** Event result: all income minus all spending. */
  readonly result = computed(() => this.income() - this.totals().spent);

  /** Allocations relative to income (> 1: more handed out than came in); null without income. */
  readonly allocationShare = computed(() =>
    this.income() > 0 ? this.totals().allocated / this.income() : null,
  );
}
