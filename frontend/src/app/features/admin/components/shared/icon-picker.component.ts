import { Component, computed, model } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { SelectModule } from 'primeng/select';

import { STATE_ICONS } from '../../../../shared/icons';

/** Picks the icon of a proof state (`pi pi-check`). */
@Component({
  selector: 'app-icon-picker',
  imports: [FormsModule, SelectModule],
  template: `
    <p-select
      [options]="options()"
      optionLabel="label"
      optionValue="icon"
      [ngModel]="icon()"
      (ngModelChange)="icon.set($event)"
      appendTo="body"
      styleClass="w-full"
    >
      <ng-template #selectedItem let-item
        ><i class="{{ item.icon }} mr-2"></i>{{ item.label }}</ng-template
      >
      <ng-template #item let-item><i class="{{ item.icon }} mr-2"></i>{{ item.label }}</ng-template>
    </p-select>
  `,
})
export class IconPickerComponent {
  readonly icon = model.required<string>();
  /** Any icon could be chosen before: the current one stays in the list. */
  readonly options = computed(() => {
    const icon = this.icon();
    const known = !icon || STATE_ICONS.some((item) => item.icon === icon);
    return known ? STATE_ICONS : [{ icon, label: 'Icône actuelle' }, ...STATE_ICONS];
  });
}
