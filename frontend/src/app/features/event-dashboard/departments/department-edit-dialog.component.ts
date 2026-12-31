import { CurrencyPipe } from '@angular/common';
import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DialogModule } from 'primeng/dialog';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { SelectModule } from 'primeng/select';
import { TooltipModule } from 'primeng/tooltip';

import {
  DepartmentBudgetRequest,
  DepartmentBudgetsClient,
  Permission,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { AuthService } from '../../../core/auth/auth.service';
import { ReferenceDataStore } from '../../../core/reference-data.store';
import { NoTouchAutofocusDirective } from '../../../shared/directives/no-touch-autofocus.directive';
import { DepartmentRow } from './department-rows';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../../core/utils/form-snapshot';
import { LOCALE } from '../../../core/utils/locale';
import { YouTagComponent } from '../../../shared/components/you-tag.component';

type Person = 'chief' | 'deputyChief' | 'deputyChief2';

/** Allocation and team of one pôle for the edition. Open while `row` is set. */
@Component({
  selector: 'app-department-edit-dialog',
  imports: [
    YouTagComponent,
    DialogFooterComponent,
    DialogDirective,
    NoTouchAutofocusDirective,
    CurrencyPipe,
    FormsModule,
    DialogModule,
    FloatLabelModule,
    InputNumberModule,
    SelectModule,
    TooltipModule,
  ],
  templateUrl: './department-edit-dialog.component.html',
  styles: `
    .num {
      font-variant-numeric: tabular-nums;
    }
  `,
})
export class DepartmentEditDialogComponent {
  protected readonly locale = LOCALE;
  /** Only accountants (and admins) set allocations; the API refuses it to staff. */
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly store = inject(ReferenceDataStore);
  private readonly client = inject(DepartmentBudgetsClient);
  private readonly messages = inject(Messages);

  readonly editionId = input.required<number>();
  readonly row = input<DepartmentRow | null>(null);
  readonly closed = output<void>();
  readonly saved = output<void>();

  readonly saving = signal(false);
  allocatedBudget = 0;
  readonly peopleFields: { label: string; key: Person }[] = [
    { label: 'Responsable', key: 'chief' },
    { label: 'Adjoint·e 1', key: 'deputyChief' },
    { label: 'Adjoint·e 2', key: 'deputyChief2' },
  ];
  people: Record<Person, string | null> = { chief: null, deputyChief: null, deputyChief2: null };

  /** Active members of the organization: those who may submit expenses. */
  readonly staffMembers = computed(() =>
    this.store
      .users()
      .filter((user) => user.is_active && user.permissions.includes(Permission.Submit_expenses))
      .sort((a, b) => a.display_name.localeCompare(b.display_name, LOCALE)),
  );

  readonly snapshot = new FormSnapshot(() => [this.allocatedBudget, this.people]);

  constructor() {
    effect(() => {
      const row = this.row();
      if (!row) return;
      this.allocatedBudget = row.budget?.allocated_budget ?? 0;
      this.people = {
        chief: row.budget?.chief_user_id ?? null,
        deputyChief: row.budget?.deputy_chief_user_id ?? null,
        deputyChief2: row.budget?.deputy_chief_2_user_id ?? null,
      };
      this.snapshot.take();
    });
  }

  save(): void {
    const row = this.row();
    if (!row) return;
    this.saving.set(true);
    this.client
      .save_department_budget(
        this.editionId(),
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
          this.saved.emit();
        },
        error: (error) => {
          this.saving.set(false);
          this.messages.error(error);
        },
      });
  }
}
