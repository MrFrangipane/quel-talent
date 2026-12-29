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
  templateUrl: './proof-full-cells.component.html',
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
