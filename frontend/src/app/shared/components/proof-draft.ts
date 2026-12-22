/** An expense or an income being submitted (its file aside). */
export class ProofDraft {
  description = '';
  departmentId: number | null = null;
  typeId: number | null = null;
  amount: number | null = null;
  date: Date | null = null;
  isInternal = false;

  /** An income may belong to no pôle. */
  isComplete(kind: 'expense' | 'income'): boolean {
    return (
      !!this.description.trim() &&
      (!!this.departmentId || kind === 'income') &&
      !!this.typeId &&
      !!this.amount &&
      this.amount > 0 &&
      !!this.date
    );
  }
}
