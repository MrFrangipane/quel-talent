import { Component, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { DialogFooterComponent } from './dialog-footer.component';

/** Buttons of a proof editor: save, delete or restore. */
@Component({
  selector: 'app-proof-editor-actions',
  imports: [DialogFooterComponent, ButtonModule],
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
  readonly discard = output<void>();
  readonly toggleDeleted = output<void>();
}
