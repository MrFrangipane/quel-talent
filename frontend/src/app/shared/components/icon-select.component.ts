import { Component, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Picks a pôle or a type, each shown with its icon. The value is its id. */
@Component({
  selector: 'app-icon-select',
  imports: [NoTouchAutofocusDirective, FormsModule, SelectModule],
  host: { class: 'block' },
  template: `
    <p-select
      [inputId]="inputId()"
      [options]="options()"
      optionLabel="name"
      optionValue="id"
      [ngModel]="value()"
      (ngModelChange)="value.set($event)"
      [showClear]="showClear()"
      [placeholder]="placeholder()"
      [disabled]="disabled()"
      [filter]="filter()"
      [size]="size()"
      [ariaLabel]="ariaLabel()"
      appendTo="body"
      styleClass="w-full"
    >
      <ng-template #selectedItem let-item
        ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
      >
      <ng-template #item let-item
        ><i class="pi {{ item.icon }} mr-2"></i>{{ item.name }}</ng-template
      >
    </p-select>
  `,
})
export class IconSelectComponent {
  readonly inputId = input<string>();
  readonly options = input.required<{ id: number; name: string; icon: string }[]>();
  readonly value = model<number | null>(null);
  readonly showClear = input(false);
  readonly placeholder = input('');
  readonly disabled = input(false);
  /** Search box, for the long lists. */
  readonly filter = input(false);
  readonly size = input<'small' | 'large'>();
  /** When no visible label names the field. */
  readonly ariaLabel = input<string>();
}
