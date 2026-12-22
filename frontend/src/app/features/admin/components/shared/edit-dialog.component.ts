import { Component, input, model, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';

import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

/** Dialog of an admin card: the fields (projected), then « Annuler » and « Enregistrer ». */
@Component({
  selector: 'app-edit-dialog',
  imports: [NoTouchAutofocusDirective, ButtonModule, DialogModule],
  template: `
    <p-dialog
      [header]="header()"
      [modal]="true"
      [visible]="visible()"
      (visibleChange)="visible.set($event)"
      [style]="{ width: width() }"
    >
      <div class="flex flex-column gap-3"><ng-content /></div>
      <ng-template #footer>
        <p-button
          label="Annuler"
          severity="secondary"
          [text]="true"
          (onClick)="visible.set(false)"
        />
        <p-button
          label="Enregistrer"
          [loading]="saving()"
          [disabled]="!valid()"
          (onClick)="save.emit()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class EditDialogComponent {
  readonly header = input.required<string>();
  readonly visible = model.required<boolean>();
  readonly width = input('26rem');
  readonly saving = input(false);
  readonly valid = input(true);
  readonly save = output<void>();
}
