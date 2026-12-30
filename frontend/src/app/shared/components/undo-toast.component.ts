import { Component, inject } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { ToastModule } from 'primeng/toast';

import { Messages, UNDO_TOAST } from '../../core/messages.service';

/** What was just done, with « Annuler » when it can be undone (see `Messages.undoable`). */
@Component({
  selector: 'app-undo-toast',
  imports: [ButtonModule, ToastModule],
  template: `
    <p-toast [key]="key" position="bottom-center">
      <ng-template #message let-message>
        <div class="flex align-items-center gap-3 w-full">
          <i class="pi pi-check-circle text-xl"></i>
          <div class="flex-1 min-w-0">
            <div class="font-semibold">{{ message.summary }}</div>
            @if (message.detail) {
              <div class="text-sm white-space-nowrap overflow-hidden text-overflow-ellipsis">
                {{ message.detail }}
              </div>
            }
          </div>
          @if (message.data) {
            <p-button
              label="Annuler"
              icon="pi pi-undo"
              size="small"
              severity="secondary"
              [ariaLabel]="'Annuler : ' + message.summary"
              (onClick)="undo(message.data)"
            />
          }
        </div>
      </ng-template>
    </p-toast>
  `,
})
export class UndoToastComponent {
  private readonly messages = inject(Messages);
  readonly key = UNDO_TOAST;

  undo(action: () => void): void {
    this.messages.clearUndo();
    action();
  }
}
