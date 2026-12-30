import { Component, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { IconFieldModule } from 'primeng/iconfield';
import { InputIconModule } from 'primeng/inputicon';
import { InputTextModule } from 'primeng/inputtext';

/** The search of a list. `placeholder` says what is searched when that is not obvious. */
@Component({
  selector: 'app-search-field',
  imports: [FormsModule, IconFieldModule, InputIconModule, InputTextModule],
  host: { class: 'block' },
  template: `
    <p-iconfield>
      <p-inputicon styleClass="pi pi-search" />
      <input
        pInputText
        type="search"
        class="w-full p-inputtext-sm"
        [placeholder]="placeholder()"
        [attr.aria-label]="ariaLabel() || placeholder()"
        [disabled]="disabled()"
        [ngModel]="value()"
        (ngModelChange)="value.set($event)"
      />
    </p-iconfield>
  `,
})
export class SearchFieldComponent {
  readonly value = model.required<string>();
  readonly placeholder = input('Rechercher');
  readonly ariaLabel = input('');
  readonly disabled = input(false);
}
