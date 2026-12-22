import { CurrencyPipe } from '@angular/common';
import { Component, inject, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TableModule } from 'primeng/table';
import { TooltipModule } from 'primeng/tooltip';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { StateBadgeComponent } from './state-badge.component';

/** Cells of the full table (event, member, amount, pôle), ending with the details button. */
@Component({
  selector: 'tr[appProofFullCells]',
  imports: [CurrencyPipe, ButtonModule, TableModule, TooltipModule, StateBadgeComponent],
  template: `
    <td>
      <app-state-badge
        [state]="proof().state"
        [comment]="proof().comment"
        [internal]="proof().is_internal"
      />
    </td>
    <td>
      @let occurrence = store.occurrencesById().get(proof().occurrence_id);
      @let event = store.eventsById().get(proof().event_id);
      <div class="font-bold">{{ event?.emoji }} {{ event?.name }}</div>
      <div class="text-xs font-italic">{{ occurrence?.name }}</div>
    </td>
    @if (mode() === 'accountant') {
      <td>{{ store.userName(proof().user_id) }}</td>
    }
    <td>
      <div class="font-bold">{{ proof().amount | currency: 'EUR' }}</div>
      <div class="text-xs font-italic">{{ proof().description }}</div>
    </td>
    @if (mode() === 'accountant') {
      <td>
        @if (proof().report_id) {
          <i
            class="pi pi-lock"
            [pTooltip]="'Note de frais ' + proof().report_id"
            tooltipPosition="left"
          ></i>
        }
      </td>
      <td>
        @let department = store.departmentsById().get(proof().department_id);
        @let type = store.expenseTypesById().get(proof().expense_type_id);
        <div><i class="pi {{ department?.icon }} mr-2"></i>{{ department?.name }}</div>
        <div class="text-xs font-italic">
          <i class="pi {{ type?.icon }} mr-2"></i>{{ type?.name }}
        </div>
      </td>
    }
    <td pFrozenColumn alignFrozen="right">
      <p-button
        icon="pi pi-search"
        severity="secondary"
        size="small"
        [outlined]="true"
        pTooltip="Détails"
        ariaLabel="Détails"
        (onClick)="$event.stopPropagation(); details.emit()"
      />
    </td>
  `,
  styles: `
    :host(.deleted) td {
      text-decoration: line-through;
      opacity: 0.5;
    }
  `,
})
export class ProofFullCellsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly proof = input.required<ExpenseProofResponse>();
  readonly mode = input.required<'user' | 'accountant'>();
  readonly details = output<void>();
}
