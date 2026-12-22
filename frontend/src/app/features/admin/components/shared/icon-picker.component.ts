import { Component, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { ICON_NAMES } from '../../../../shared/icons';

/** Picks a PrimeIcons icon by name (`pi-tag`). */
@Component({
  selector: 'app-icon-picker',
  imports: [NoTouchAutofocusDirective, FormsModule, SelectModule],
  template: `
    <p-select
      [options]="icons"
      [ngModel]="icon()"
      (ngModelChange)="icon.set($event)"
      [filter]="true"
      appendTo="body"
      styleClass="w-full"
    >
      <ng-template #selectedItem let-icon><i class="pi {{ icon }} mr-2"></i>{{ icon }}</ng-template>
      <ng-template #item let-icon><i class="pi {{ icon }} mr-2"></i>{{ icon }}</ng-template>
    </p-select>
  `,
})
export class IconPickerComponent {
  readonly icon = model.required<string>();
  readonly icons = ICON_NAMES;
}
