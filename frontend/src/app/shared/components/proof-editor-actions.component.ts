import { Component, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';

/** Buttons of a proof editor: save, delete or restore. */
@Component({
  selector: 'app-proof-editor-actions',
  imports: [ButtonModule],
  host: { class: 'block' },
  template: `
    @if (inline()) {
      <!-- Review workspace: the fields are the details; the decision saves pending changes. -->
      @if (dirty()) {
        <div class="flex gap-2">
          <p-button
            label="Annuler les modifications"
            severity="secondary"
            [text]="true"
            size="small"
            class="flex-1"
            [fluid]="true"
            [disabled]="saving()"
            (onClick)="reset.emit()"
          />
          <p-button
            label="Enregistrer"
            icon="pi pi-save"
            severity="secondary"
            [outlined]="true"
            size="small"
            class="flex-1"
            [fluid]="true"
            [loading]="saving()"
            [disabled]="!valid()"
            (onClick)="save.emit()"
          />
        </div>
      } @else {
        <p-button
          [label]="deleted() ? 'Restaurer' : 'Marquer comme supprimé'"
          [icon]="deleted() ? 'pi pi-refresh' : 'pi pi-trash'"
          [severity]="deleted() ? 'secondary' : 'danger'"
          [text]="true"
          size="small"
          [loading]="saving()"
          (onClick)="toggleDeleted.emit()"
        />
      }
    } @else {
      <!-- Stacked full width (the editor is at most 26rem wide), the main action on top. -->
      <div class="flex flex-column-reverse gap-2">
        <p-button
          [label]="deleted() ? 'Restaurer' : 'Marquer comme supprimé'"
          [icon]="deleted() ? 'pi pi-refresh' : 'pi pi-trash'"
          [severity]="deleted() ? 'secondary' : 'danger'"
          [outlined]="true"
          [fluid]="true"
          [loading]="saving()"
          (onClick)="toggleDeleted.emit()"
        />
        <p-button
          label="Sauvegarder les modifications"
          icon="pi pi-save"
          [fluid]="true"
          [loading]="saving()"
          [disabled]="!valid()"
          (onClick)="save.emit()"
        />
      </div>
    }
  `,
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
