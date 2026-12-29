import { Component, effect, model, output } from '@angular/core';

import { TaskResponse } from '../../core/api/api-client';

/** How long it stays. */
const UNDO_MS = 8000;

/** « Annuler », offered for a few seconds after ticking a task. Shown while `task` is set. */
@Component({
  selector: 'app-undo-tick',
  template: `
    <div class="undo" role="status">
      @if (task(); as task) {
        <div class="undo__bar">
          <span class="undo__text">« {{ task.title }} » est faite.</span>
          <button type="button" class="undo__button" (click)="undo.emit(task)">Annuler</button>
        </div>
      }
    </div>
  `,
  styleUrl: './undo-tick.component.scss',
})
export class UndoTickComponent<T extends TaskResponse> {
  readonly task = model.required<T | null>();
  readonly undo = output<T>();

  constructor() {
    effect((onCleanup) => {
      if (!this.task()) return;
      const timer = setTimeout(() => this.task.set(null), UNDO_MS);
      onCleanup(() => clearTimeout(timer));
    });
  }
}
