import { computed, signal } from '@angular/core';

import { ExpenseProofResponse, UpdateExpenseProofRequest } from '../../core/api/api-client';
import { fromApiDate, toApiDate } from '../../core/utils/dates';

/** What is typed in the expense editor, compared with the saved proof. */
export class ExpenseProofForm {
  readonly eventId = signal<number | null>(null);
  readonly occurrenceId = signal<number | null>(null);
  readonly departmentId = signal<number | null>(null);
  readonly expenseTypeId = signal<number | null>(null);
  readonly amount = signal<number | null>(0);
  readonly description = signal('');
  readonly date = signal<Date | null>(null);
  readonly isInternal = signal(false);

  readonly valid = computed(
    () =>
      !!this.occurrenceId() &&
      !!this.departmentId() &&
      !!this.expenseTypeId() &&
      !!this.description().trim() &&
      !!this.date(),
  );

  isDirty(proof: ExpenseProofResponse): boolean {
    const date = this.date();
    return (
      this.eventId() !== proof.event_id ||
      this.occurrenceId() !== proof.occurrence_id ||
      this.departmentId() !== proof.department_id ||
      this.expenseTypeId() !== proof.expense_type_id ||
      (this.amount() ?? 0) !== proof.amount ||
      this.description().trim() !== proof.description ||
      (date ? toApiDate(date) : null) !== proof.date.slice(0, 10) ||
      this.isInternal() !== proof.is_internal
    );
  }

  /** Back to the saved values. */
  reset(proof: ExpenseProofResponse): void {
    this.eventId.set(proof.event_id);
    this.occurrenceId.set(proof.occurrence_id);
    this.departmentId.set(proof.department_id);
    this.expenseTypeId.set(proof.expense_type_id);
    this.amount.set(proof.amount);
    this.description.set(proof.description);
    this.date.set(fromApiDate(proof.date));
    this.isInternal.set(proof.is_internal);
  }

  toRequest(): UpdateExpenseProofRequest {
    return new UpdateExpenseProofRequest({
      event_id: this.eventId()!,
      occurrence_id: this.occurrenceId()!,
      department_id: this.departmentId()!,
      expense_type_id: this.expenseTypeId()!,
      amount: this.amount() ?? 0,
      date: toApiDate(this.date()!),
      description: this.description().trim(),
      is_internal: this.isInternal(),
    });
  }
}
