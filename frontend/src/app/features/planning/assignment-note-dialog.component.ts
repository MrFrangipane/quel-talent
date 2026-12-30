import { Component, effect, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';

import { AssignmentResponse } from '../../core/api/api-client';
import { DialogDirective } from '../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../core/utils/form-snapshot';

/** The note about someone on a mission. Open while `assignment` is set. */
@Component({
  selector: 'app-assignment-note-dialog',
  imports: [DialogFooterComponent, DialogDirective, FormsModule, DialogModule, InputTextModule],
  template: `
    <p-dialog
      appDialog="window"
      [unsavedChanges]="snapshot.changed()"
      [header]="'Note pour ' + (assignment()?.name ?? '')"
      [visible]="!!assignment()"
      (visibleChange)="!$event && closed.emit()"
    >
      <form id="assignment-note-form" class="flex flex-column gap-3" (ngSubmit)="save.emit(note())">
        <input
          pInputText
          name="note"
          aria-label="Note"
          maxlength="255"
          autocomplete="off"
          placeholder="Arrive à 16h, filme sans monter…"
          [ngModel]="note()"
          (ngModelChange)="note.set($event)"
        />
      </form>
      <ng-template #footer>
        <app-dialog-footer form="assignment-note-form" />
      </ng-template>
    </p-dialog>
  `,
})
export class AssignmentNoteDialogComponent {
  readonly assignment = input<AssignmentResponse | null>(null);
  readonly closed = output<void>();
  readonly save = output<string>();
  readonly note = signal('');

  readonly snapshot = new FormSnapshot(() => this.note());

  constructor() {
    effect(() => {
      this.note.set(this.assignment()?.note ?? '');
      this.snapshot.take();
    });
  }
}
