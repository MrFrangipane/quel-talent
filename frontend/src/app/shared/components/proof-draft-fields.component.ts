import { Component, computed, inject, input } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CheckboxModule } from 'primeng/checkbox';
import { DatePickerModule } from 'primeng/datepicker';
import { FloatLabelModule } from 'primeng/floatlabel';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';

import { ReferenceDataStore } from '../../core/reference-data.store';
import { EmojiSelectComponent } from './emoji-select.component';
import { ProofDraft } from './proof-draft';
import { LOCALE } from '../../core/utils/locale';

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
    EmojiSelectComponent,
  ],
  host: { class: 'flex flex-column gap-4' },
  templateUrl: './proof-draft-fields.component.html',
})
export class ProofDraftFieldsComponent {
  protected readonly locale = LOCALE;
  readonly store = inject(ReferenceDataStore);

  readonly draft = input.required<ProofDraft>();
  readonly kind = input.required<'expense' | 'income'>();
  readonly types = computed(() =>
    this.kind() === 'expense' ? this.store.expenseTypes() : this.store.incomeTypes(),
  );
}
