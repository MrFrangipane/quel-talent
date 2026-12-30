import { Component, input, model, output } from '@angular/core';
import { DialogModule } from 'primeng/dialog';

import { DialogDirective } from '../../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../../shared/components/dialog-footer.component';

/** Dialog of an admin card: the fields (projected), then « Annuler » and « Enregistrer ». */
@Component({
  selector: 'app-edit-dialog',
  imports: [DialogFooterComponent, DialogDirective, DialogModule],
  template: `
    <p-dialog
      appDialog="sm"
      [unsavedChanges]="unsavedChanges()"
      [header]="header()"
      [visible]="visible()"
      (visibleChange)="visible.set($event)"
    >
      <div class="flex flex-column gap-3"><ng-content /></div>
      <ng-template #footer>
        <app-dialog-footer [saving]="saving()" [disabled]="!valid()" (save)="save.emit()" />
      </ng-template>
    </p-dialog>
  `,
})
export class EditDialogComponent {
  readonly header = input.required<string>();
  readonly visible = model.required<boolean>();
  readonly unsavedChanges = input(false);
  readonly saving = input(false);
  readonly valid = input(true);
  readonly save = output<void>();
}
