import { Component, effect, inject, input, model, output, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';

import {
  InviteeResponse,
  InviteesClient,
  InviteeUpdateRequest,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';

/** Name, email and group of one invitee. */
@Component({
  selector: 'app-invitee-edit-dialog',
  imports: [FormsModule, BackClosesDialogDirective, ButtonModule, DialogModule, InputTextModule],
  template: `
    <p-dialog
      header="Modifier l'invité"
      [modal]="true"
      [visible]="!!invitee()"
      (visibleChange)="!$event && invitee.set(null)"
      appBackCloses
      styleClass="phone-fullscreen"
      [focusOnShow]="false"
    >
      <form class="flex flex-column gap-3" (ngSubmit)="save()">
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
        <div class="flex flex-column gap-1">
          <label for="invitee-group" class="text-sm font-semibold">Groupe</label>
          <input
            pInputText
            id="invitee-group"
            name="group"
            list="edit-groups"
            maxlength="64"
            [(ngModel)]="group"
          />
          <datalist id="edit-groups">
            @for (existing of groups(); track existing) {
              <option [value]="existing"></option>
            }
          </datalist>
        </div>
        <div class="flex justify-content-end gap-2">
          <p-button
            label="Annuler"
            severity="secondary"
            [text]="true"
            (onClick)="invitee.set(null)"
          />
          <p-button
            type="submit"
            label="Enregistrer"
            [disabled]="!email().trim()"
            [loading]="saving()"
          />
        </div>
      </form>
    </p-dialog>
  `,
})
export class InviteeEditDialogComponent {
  private readonly client = inject(InviteesClient);
  private readonly messageService = inject(MessageService);

  /** The invitee being edited; null closes the dialog. */
  readonly invitee = model<InviteeResponse | null>(null);
  readonly groups = input<string[]>([]);
  readonly saved = output<void>();

  readonly email = signal('');
  readonly firstName = signal('');
  readonly lastName = signal('');
  readonly group = signal('');
  readonly saving = signal(false);

  constructor() {
    effect(() => {
      const invitee = this.invitee();
      if (!invitee) return;
      untracked(() => {
        this.email.set(invitee.email);
        this.firstName.set(invitee.first_name);
        this.lastName.set(invitee.last_name);
        this.group.set(invitee.group);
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
      group: this.group().trim(),
    });
    this.client.update_invitee(invitee.id, body).subscribe({
      next: () => {
        this.saving.set(false);
        this.invitee.set(null);
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
      },
    });
  }
}
