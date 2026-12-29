import { Component, computed, inject, input } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CheckboxModule } from 'primeng/checkbox';
import { DatePickerModule } from 'primeng/datepicker';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { IconSelectComponent } from './icon-select.component';
import { ProofDraft } from './proof-draft';

/** « Détails » of the submission form: the fields write into the draft they are given. */
@Component({
  selector: 'app-proof-draft-fields',
  imports: [
    FormsModule,
    CheckboxModule,
    DatePickerModule,
    FloatLabelModule,
    InputNumberModule,
    InputTextModule,
    IconSelectComponent,
  ],
  host: { class: 'flex flex-column gap-4' },
  templateUrl: './proof-draft-fields.component.html',
})
export class ProofDraftFieldsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly draft = input.required<ProofDraft>();
  readonly kind = input.required<'expense' | 'income'>();
  readonly types = computed(() =>
    this.kind() === 'expense' ? this.store.expenseTypes() : this.store.incomeTypes(),
  );
}
