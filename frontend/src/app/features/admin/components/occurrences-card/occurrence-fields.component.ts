import { Component, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DatePickerModule } from 'primeng/datepicker';
import { InputNumberModule } from 'primeng/inputnumber';
import { InputTextModule } from 'primeng/inputtext';

export interface OccurrenceForm {
  name: string;
  date: Date | null;
  attendanceLimit: number;
  ticketPrice: number;
  margin: number;
}

/** Fields of an occurrence; a new one only asks for its name and date. */
@Component({
  selector: 'app-occurrence-fields',
  imports: [FormsModule, DatePickerModule, InputNumberModule, InputTextModule],
  host: { class: 'flex flex-column gap-3' },
  template: `
    <label class="flex flex-column gap-1">
      <span>Nom</span>
      <input pInputText [ngModel]="form().name" (ngModelChange)="update('name', $event)" />
    </label>
    <label class="flex flex-column gap-1">
      <span>Date</span>
      <p-date-picker
        [ngModel]="form().date"
        (ngModelChange)="update('date', $event)"
        dateFormat="dd/mm/yy"
        appendTo="body"
        [fluid]="true"
      />
    </label>
    @if (!isNew()) {
      <label class="flex flex-column gap-1">
        <span>Jauge (places)</span>
        <p-input-number
          [ngModel]="form().attendanceLimit"
          (ngModelChange)="update('attendanceLimit', $event ?? 0)"
          [min]="0"
          [fluid]="true"
        />
      </label>
      <label class="flex flex-column gap-1">
        <span>Prix du billet</span>
        <p-input-number
          [ngModel]="form().ticketPrice"
          (ngModelChange)="update('ticketPrice', $event ?? 0)"
          mode="currency"
          currency="EUR"
          locale="fr-FR"
          [min]="0"
          [fluid]="true"
        />
      </label>
      <label class="flex flex-column gap-1">
        <span>Marge de sécurité du budget (%)</span>
        <p-input-number
          [ngModel]="form().margin"
          (ngModelChange)="update('margin', $event ?? 0)"
          [min]="0"
          [max]="100"
          [fluid]="true"
        />
      </label>
    }
  `,
})
export class OccurrenceFieldsComponent {
  readonly form = model.required<OccurrenceForm>();
  readonly isNew = input(false);

  update<K extends keyof OccurrenceForm>(field: K, value: OccurrenceForm[K]): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }
}
