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
  template: `
    <p-floatlabel>
      <input pInputText id="submit-description" class="w-full" [(ngModel)]="draft().description" />
      <label for="submit-description">Description</label>
    </p-floatlabel>
    <div class="grid">
      <div class="col-12 md:col-6 pt-4">
        <p-floatlabel>
          <app-icon-select
            inputId="submit-department"
            [options]="store.departments()"
            [(value)]="draft().departmentId"
            [showClear]="kind() === 'income'"
          />
          <label for="submit-department">
            {{ kind() === 'income' ? 'Pôle (optionnel)' : 'Pôle' }}
          </label>
        </p-floatlabel>
        @if (kind() === 'income') {
          <small class="block mt-1 text-color-secondary">
            Vide : recette générale (billetterie, subvention…). Un pôle seulement s'il peut
            réutiliser cet argent (merch, bar…).
          </small>
        }
      </div>
      <div class="col-12 md:col-6 pt-4">
        <p-floatlabel>
          <app-icon-select inputId="submit-type" [options]="types()" [(value)]="draft().typeId" />
          <label for="submit-type">Type</label>
        </p-floatlabel>
      </div>
      <div class="col-12 md:col-6 pt-4">
        <p-floatlabel>
          <p-input-number
            inputId="submit-amount"
            [(ngModel)]="draft().amount"
            mode="currency"
            currency="EUR"
            locale="fr-FR"
            [fluid]="true"
          />
          <label for="submit-amount">Montant</label>
        </p-floatlabel>
      </div>
      <div class="col-12 md:col-6 pt-4">
        <p-floatlabel>
          <p-date-picker
            inputId="submit-date"
            [(ngModel)]="draft().date"
            [readonlyInput]="true"
            [showButtonBar]="true"
            dateFormat="dd/mm/yy"
            appendTo="body"
            [fluid]="true"
          />
          <label for="submit-date">Date</label>
        </p-floatlabel>
      </div>
    </div>
    @if (kind() === 'expense') {
      <div class="flex align-items-center">
        <p-checkbox inputId="submit-internal" [binary]="true" [(ngModel)]="draft().isInternal" />
        <label for="submit-internal" class="ml-2">
          Dépense interne (faite avec le compte de l'asso)
        </label>
      </div>
    }
  `,
})
export class ProofDraftFieldsComponent {
  readonly store = inject(ReferenceDataStore);

  readonly draft = input.required<ProofDraft>();
  readonly kind = input.required<'expense' | 'income'>();
  readonly types = computed(() =>
    this.kind() === 'expense' ? this.store.expenseTypes() : this.store.incomeTypes(),
  );
}
