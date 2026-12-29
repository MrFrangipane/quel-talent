import { Component, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';

/** Buttons of a proof editor: save, delete or restore. */
@Component({
  selector: 'app-proof-editor-actions',
  imports: [ButtonModule],
  host: { class: 'block' },
  templateUrl: './proof-editor-actions.component.html',
})
export class ProofEditorActionsComponent {
  readonly deleted = input(false);
  readonly valid = input(true);
  readonly saving = input(false);
  /** Compact actions, shown once something changed (review workspace). */
  readonly inline = input(false);
  readonly dirty = input(false);

  readonly save = output<void>();
  readonly reset = output<void>();
  readonly toggleDeleted = output<void>();
}
