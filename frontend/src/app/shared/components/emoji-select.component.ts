import { Component, input, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';

/** Picks a pôle or a type, each shown with its emoji. The value is its id. */
@Component({
  selector: 'app-emoji-select',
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
        ><span class="mr-2" aria-hidden="true">{{ item.emoji }}</span
        >{{ item.name }}</ng-template
      >
      <ng-template #item let-item
        ><span class="mr-2" aria-hidden="true">{{ item.emoji }}</span
        >{{ item.name }}</ng-template
      >
    </p-select>
  `,
})
export class EmojiSelectComponent {
  readonly inputId = input<string>();
  readonly options = input.required<{ id: number; name: string; emoji: string }[]>();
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
