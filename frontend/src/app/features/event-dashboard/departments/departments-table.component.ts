import { CurrencyPipe } from '@angular/common';
import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { InputNumberModule } from 'primeng/inputnumber';
import { TableModule } from 'primeng/table';
import { TagModule } from 'primeng/tag';
import { TooltipModule } from 'primeng/tooltip';

import { Permission } from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { LayoutService } from '../../../core/layout.service';
import { ConsumptionBarComponent } from './consumption-bar.component';
import { DepartmentRow } from './department-rows';
import { RowOrder } from './row-order';
import { LOCALE } from '../../../core/utils/locale';

/** The pôles and their budgets; accountants edit the allocation in place (not on phones). */
@Component({
  selector: 'app-departments-table',
  imports: [
    CurrencyPipe,
    FormsModule,
    ButtonModule,
    InputNumberModule,
    TableModule,
    TagModule,
    TooltipModule,
    ConsumptionBarComponent,
  ],
  templateUrl: './departments-table.component.html',
  styleUrl: './departments-table.component.scss',
})
export class DepartmentsTableComponent {
  protected readonly locale = LOCALE;
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly layout = inject(LayoutService);

  readonly rows = input.required<DepartmentRow[]>();
  readonly editionId = input.required<number>();
  /** Department whose allocation is being saved. */
  readonly savingId = input<number | null>(null);

  readonly showItems = output<DepartmentRow>();
  readonly edit = output<DepartmentRow>();
  /** A new allocation, in whole euros. */
  readonly allocate = output<{ row: DepartmentRow; allocated: number }>();

  /** The "Recettes" column only shows when a pôle has income of its own. */
  readonly hasDepartmentIncome = computed(() => this.rows().some((row) => row.earned !== 0));
  /** Whoever sets allocations types them in the table; phones keep the dialog. */
  readonly canEditAllocatedInline = computed(
    () => this.authService.can(Permission.Allocate_budgets) && !this.layout.isMobile(),
  );
  readonly editingId = signal<number | null>(null);
  draftAllocated: number | null = 0;

  protected readonly order = new RowOrder();

  constructor() {
    effect(() => {
      this.editionId();
      this.order.release();
      this.editingId.set(null);
    });
  }

  editAllocated(row: DepartmentRow): void {
    this.order.freeze();
    this.draftAllocated = row.allocated;
    this.editingId.set(row.department.id);
  }

  onAllocatedKey(event: KeyboardEvent, row: DepartmentRow): void {
    if (event.key === 'Enter') this.commitAllocated(row);
    if (event.key === 'Escape') this.editingId.set(null);
  }

  /** Saves on Enter or blur; Escape (or a second call once closed) does nothing. */
  commitAllocated(row: DepartmentRow): void {
    if (this.editingId() !== row.department.id) return;
    this.editingId.set(null);
    const allocated = Math.max(Math.round(this.draftAllocated ?? 0), 0);
    if (allocated !== (row.budget?.allocated_budget ?? 0)) this.allocate.emit({ row, allocated });
  }
}
