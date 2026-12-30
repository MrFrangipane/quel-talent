import { Component, inject, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { PeopleEmails } from './people-emails';

/** The template an email is written with. Beside each « Écrire », which uses it. */
@Component({
  selector: 'app-template-picker',
  imports: [FormsModule, SelectModule],
  template: `
    @if (emails.templates(); as templates) {
      @if (templates.length) {
        <p-select
          [options]="templates"
          optionLabel="name"
          optionValue="id"
          [ngModel]="emails.chosenTemplate()?.id ?? null"
          (ngModelChange)="chosen.emit($event)"
          [showClear]="true"
          [filter]="templates.length > 8"
          filterBy="name"
          placeholder="Modèle : à choisir ensuite"
          ariaLabel="Modèle de l'email"
          size="small"
          appendTo="body"
          [style]="{ width: '16rem' }"
        >
          <ng-template #selectedItem let-template>Modèle : {{ template.name }}</ng-template>
        </p-select>
      }
    }
  `,
})
export class TemplatePickerComponent {
  readonly emails = inject(PeopleEmails);
  readonly chosen = output<number | null>();
}
