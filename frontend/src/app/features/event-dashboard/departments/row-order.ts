import { SortEvent } from 'primeng/api';

import { DepartmentRow } from './department-rows';
import { LOCALE } from '../../../core/utils/locale';

/** Table sort order: empty values first, then numbers or text (French collation). */
function compareValues(a: unknown, b: unknown): number {
  if (a === b) return 0;
  if (a === null || a === undefined) return -1;
  if (b === null || b === undefined) return 1;
  if (typeof a === 'string' && typeof b === 'string') return a.localeCompare(b, LOCALE);
  return a < b ? -1 : 1;
}

/**
 * Custom sort of the pôles table. `freeze()` pins the rows where they are when an allocation is
 * edited inline, so they don't jump as their "Reste" changes; sorting again releases them.
 */
export class RowOrder {
  /** Department ids as last displayed. */
  private displayed: number[] = [];
  private lastSort = { field: 'remaining', sortOrder: 1 };
  private frozen: { order: number[]; field: string; sortOrder: number } | null = null;

  freeze(): void {
    this.frozen = { order: [...this.displayed], ...this.lastSort };
  }

  release(): void {
    this.frozen = null;
  }

  sort(event: SortEvent): void {
    const data = event.data as DepartmentRow[];
    const field = (event.field ?? 'remaining') as keyof DepartmentRow;
    const order = event.order ?? 1;
    // A new sort (another column or direction) releases the frozen order.
    if (this.frozen && (this.frozen.field !== field || this.frozen.sortOrder !== order)) {
      this.frozen = null;
    }
    if (this.frozen) {
      const position = new Map(this.frozen.order.map((id, index) => [id, index]));
      data.sort(
        (a, b) =>
          (position.get(a.department.id) ?? Infinity) - (position.get(b.department.id) ?? Infinity),
      );
    } else {
      data.sort((a, b) => order * compareValues(a[field], b[field]));
    }
    this.displayed = data.map((row) => row.department.id);
    this.lastSort = { field, sortOrder: order };
  }
}
