import { ExpenseProofResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';

export interface ProofRow {
  proof: ExpenseProofResponse;
  search: string;
}

/** Everything the search box looks into, in lower case. */
export function proofSearchText(proof: ExpenseProofResponse, store: ReferenceDataStore): string {
  // Amount as typed in French or English: "12,5", "12,50", "12.5", "12.50".
  const amount = String(proof.amount);
  const fixed = proof.amount.toFixed(2);
  return [
    amount,
    amount.replace('.', ','),
    fixed,
    fixed.replace('.', ','),
    store.occurrenceLabel(proof.occurrence_id),
    proof.description,
    proof.comment,
    proof.state.name,
    store.userName(proof.user_id),
    store.departmentsById().get(proof.department_id)?.name,
    store.expenseTypesById().get(proof.expense_type_id)?.name,
  ]
    .join(' ')
    .toLowerCase();
}

/** Still owed to the member(s): non-internal proofs ready for a report and not yet paid. */
export function balanceDue(proofs: ExpenseProofResponse[]): number {
  return proofs
    .filter(
      (proof) =>
        !proof.is_deleted &&
        !proof.is_internal &&
        proof.state.valid_for_budget &&
        !proof.state.mark_as_paid,
    )
    .reduce((total, proof) => total + proof.amount, 0);
}
