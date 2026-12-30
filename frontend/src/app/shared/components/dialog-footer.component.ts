import { Component, effect, inject, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { Dialog } from 'primeng/dialog';

import { Messages } from '../../core/messages.service';
import { LayoutService } from '../../core/layout.service';
import { DialogDirective } from '../directives/dialog.directive';

/**
 * The buttons of a dialog that saves something, in its `#footer`: delete on the left (with any
 * projected button), then « Annuler » and the main action on the right.
 */
@Component({
  selector: 'app-dialog-footer',
  imports: [ButtonModule],
  template: `
    <div class="flex flex-wrap gap-2 mr-auto">
      @if (deleteLabel(); as label) {
        <p-button
          [label]="label"
          [icon]="layout.isMobile() ? '' : 'pi pi-trash'"
          severity="danger"
          [text]="true"
          [disabled]="saving()"
          (onClick)="delete.emit()"
        />
      }
      <ng-content />
    </div>
    <p-button
      label="Annuler"
      severity="secondary"
      [text]="true"
      [disabled]="saving()"
      (onClick)="cancel($event)"
    />
    <button
      pButton
      [type]="form() ? 'submit' : 'button'"
      [attr.form]="form() || null"
      [label]="saveLabel()"
      [icon]="saveIcon()"
      [loading]="saving()"
      [disabled]="disabled() || saving()"
      (click)="submit()"
    ></button>
  `,
  styles: `
    :host {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: 0.5rem;
      width: 100%;
    }
  `,
})
export class DialogFooterComponent {
  /** Phones: the three buttons stay on one line. */
  readonly layout = inject(LayoutService);
  private readonly dialog = inject(Dialog);
  private readonly directive = inject(DialogDirective);
  private readonly messages = inject(Messages);

  readonly saveLabel = input('Enregistrer');
  readonly saveIcon = input('');
  readonly saving = input(false);
  readonly disabled = input(false);
  /** Id of the form the main action submits; without one, `(save)` is emitted. */
  readonly form = input('');
  /** Shows the delete button. */
  readonly deleteLabel = input('');
  /** What « Annuler » does instead of closing the dialog (a form opened inside it). */
  readonly back = input<(() => void) | null>(null);
  readonly save = output<void>();
  readonly delete = output<void>();

  constructor() {
    effect(() => {
      if (this.saving()) this.messages.clear();
    });
  }

  /** With a form, the click submits it. */
  submit(): void {
    if (!this.form()) this.save.emit();
  }

  /** Asks first when there are unsaved changes, like the X. */
  cancel(event: Event): void {
    const back = this.back();
    if (back) this.directive.discard(back);
    else this.dialog.close(event);
  }
}
