import { Component, effect, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';

import { AssignmentResponse } from '../../core/api/api-client';

/** The note about someone on a mission. Open while `assignment` is set. */
@Component({
  selector: 'app-assignment-note-dialog',
  imports: [FormsModule, ButtonModule, DialogModule, InputTextModule],
  template: `
    <p-dialog
      [header]="'Note pour ' + (assignment()?.name ?? '')"
      [modal]="true"
      [visible]="!!assignment()"
      (visibleChange)="!$event && closed.emit()"
      [style]="{ width: '24rem' }"
    >
      <form class="flex flex-column gap-3" (ngSubmit)="save.emit(note())">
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
        <div class="flex justify-content-end">
          <p-button type="submit" label="Enregistrer" />
        </div>
      </form>
    </p-dialog>
  `,
})
export class AssignmentNoteDialogComponent {
  readonly assignment = input<AssignmentResponse | null>(null);
  readonly closed = output<void>();
  readonly save = output<string>();
  readonly note = signal('');

  constructor() {
    effect(() => this.note.set(this.assignment()?.note ?? ''));
  }
}
