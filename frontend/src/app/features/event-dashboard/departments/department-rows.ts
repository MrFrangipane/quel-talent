import {
  DepartmentBalanceResponse,
  DepartmentBudgetResponse,
  DepartmentResponse,
} from '../../../core/api/api-client';

/** One line of the pôles table. */
export interface DepartmentRow {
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

export interface DepartmentTotals {
  allocated: number;
  earned: number;
  spent: number;
  /** Sum of the overruns (≤ 0): what the pôles over budget spent beyond it. */
  overrun: number;
  remaining: number;
  consumption: number | null;
}

/** One row per pôle, with zeros for those without a budget or any movement. */
export function departmentRows(
  departments: DepartmentResponse[],
  balances: DepartmentBalanceResponse[],
  budgets: DepartmentBudgetResponse[],
  userName: (id: string | null | undefined) => string,
): DepartmentRow[] {
  return departments.map((department) => {
    const balance = balances.find((item) => item.department_id === department.id);
    const budget = budgets.find((item) => item.department_id === department.id) ?? null;
    const allocated = balance?.allocated ?? 0;
    const earned = balance?.earned ?? 0;
    const spent = balance?.spent ?? 0;
    const available = allocated + earned;
    return {
      department,
      budget,
      name: department.name,
      chief: userName(budget?.chief_user_id) || '',
      deputies: [budget?.deputy_chief_user_id, budget?.deputy_chief_2_user_id]
        .map((id) => userName(id))
        .filter((name): name is string => !!name),
      allocated,
      earned,
      spent,
      remaining: balance?.allocated_balance ?? available - spent,
      consumption: available > 0 ? spent / available : spent > 0 ? Infinity : null,
      idle: !allocated && !earned && !spent,
    };
  });
}

export function departmentTotals(rows: DepartmentRow[]): DepartmentTotals {
  const sum = (key: 'allocated' | 'earned' | 'spent' | 'remaining') =>
    rows.reduce((total, row) => total + row[key], 0);
  const available = sum('allocated') + sum('earned');
  return {
    allocated: sum('allocated'),
    earned: sum('earned'),
    spent: sum('spent'),
    overrun: rows.reduce((total, row) => total + Math.min(row.remaining, 0), 0),
    remaining: sum('remaining'),
    consumption: available > 0 ? sum('spent') / available : null,
  };
}
