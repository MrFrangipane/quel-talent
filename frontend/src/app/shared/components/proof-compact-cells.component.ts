import { CurrencyPipe } from '@angular/common';
import { Component, inject, input } from '@angular/core';

import { ExpenseProofResponse } from '../../core/api/api-client';
import { ReferenceDataStore } from '../../core/reference-data.store';
import { StateBadgeComponent } from './state-badge.component';

/** Cells of the narrow list. The member's name leads in accountant mode, the description in user mode. */
@Component({
  selector: 'tr[appProofCompactCells]',
  imports: [CurrencyPipe, StateBadgeComponent],
  template: `
    <td>
      <app-state-badge
        [state]="proof().state"
        [comment]="proof().comment"
        [internal]="proof().is_internal"
      />
    </td>
    <td style="max-width: 0">
      @let event = store.eventsById().get(proof().event_id);
      @let occurrence = store.occurrencesById().get(proof().occurrence_id);
      @if (mode() === 'accountant') {
        <div class="font-semibold white-space-nowrap overflow-hidden text-overflow-ellipsis">
          {{ store.userName(proof().user_id) }}
        </div>
        <div class="text-xs white-space-nowrap overflow-hidden text-overflow-ellipsis">
          {{ proof().description }}
        </div>
      } @else {
        <div class="font-semibold white-space-nowrap overflow-hidden text-overflow-ellipsis">
          {{ proof().description }}
        </div>
      }
      <div
        class="text-xs font-italic text-color-secondary white-space-nowrap overflow-hidden text-overflow-ellipsis"
      >
        @if (proof().report_id) {
          <i class="pi pi-lock text-xs mr-1"></i>
        }
        {{ event?.emoji }} {{ occurrence?.name }}
      </div>
    </td>
    <td class="text-right font-bold white-space-nowrap">
      {{ proof().amount | currency: 'EUR' }}
    </td>
  `,
  styles: `
    :host(.deleted) td {
      text-decoration: line-through;
      opacity: 0.5;
    }
  `,
})
export class ProofCompactCellsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly proof = input.required<ExpenseProofResponse>();
  readonly mode = input.required<'user' | 'accountant'>();
}
