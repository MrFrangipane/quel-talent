import { Component, effect, inject, model, output, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';

import {
  InviteeResponse,
  InviteesClient,
  InviteeUpdateRequest,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../../core/utils/form-snapshot';

/** Name and email of one invitee (the group is changed on its own, for one or several people). */
@Component({
  selector: 'app-invitee-edit-dialog',
  imports: [DialogFooterComponent, FormsModule, DialogDirective, DialogModule, InputTextModule],
  template: `
    <p-dialog
      appDialog="sm"
      [unsavedChanges]="snapshot.changed()"
      header="Modifier nom et email"
      [visible]="!!invitee()"
      (visibleChange)="!$event && invitee.set(null)"
      [focusOnShow]="false"
    >
      <form id="invitee-form" class="flex flex-column gap-3" (ngSubmit)="save()">
        <div class="flex flex-column gap-1">
          <label for="invitee-email" class="text-sm font-semibold">Email</label>
          <input
            pInputText
            id="invitee-email"
            name="email"
            type="email"
            required
            [(ngModel)]="email"
          />
        </div>
        <div class="flex flex-wrap gap-3">
          <div class="flex flex-column gap-1 flex-1" style="min-width: 10rem">
            <label for="invitee-first" class="text-sm font-semibold">Prénom</label>
            <input pInputText id="invitee-first" name="first" [(ngModel)]="firstName" />
          </div>
          <div class="flex flex-column gap-1 flex-1" style="min-width: 10rem">
            <label for="invitee-last" class="text-sm font-semibold">Nom</label>
            <input pInputText id="invitee-last" name="last" [(ngModel)]="lastName" />
          </div>
        </div>
      </form>
      <ng-template #footer>
        <app-dialog-footer form="invitee-form" [saving]="saving()" [disabled]="!email().trim()" />
      </ng-template>
    </p-dialog>
  `,
})
export class InviteeEditDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messages = inject(Messages);

  /** The invitee being edited; null closes the dialog. */
  readonly invitee = model<InviteeResponse | null>(null);
  readonly saved = output<void>();

  readonly email = signal('');
  readonly firstName = signal('');
  readonly lastName = signal('');
  readonly saving = signal(false);

  readonly snapshot = new FormSnapshot(() => [this.email(), this.firstName(), this.lastName()]);

  constructor() {
    effect(() => {
      const invitee = this.invitee();
      if (!invitee) return;
      untracked(() => {
        this.email.set(invitee.email);
        this.firstName.set(invitee.first_name);
        this.lastName.set(invitee.last_name);
        this.snapshot.take();
      });
    });
  }

  save(): void {
    const invitee = this.invitee();
    if (!invitee || this.saving()) return;
    this.saving.set(true);
    const body = new InviteeUpdateRequest({
      email: this.email().trim(),
      first_name: this.firstName().trim(),
      last_name: this.lastName().trim(),
    });
    this.client.update_invitee(invitee.id, body).subscribe({
      next: () => {
        this.saving.set(false);
        this.invitee.set(null);
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }
}
