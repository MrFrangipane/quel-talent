import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { FloatLabelModule } from 'primeng/floatlabel';

import { AuthClient, UpdateMyProfileRequest } from '../../core/api/api-client';
import { AuthService } from '../../core/auth/auth.service';
import { apiErrorMessage } from '../../core/utils/api-error';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

/** Asks new users for their first and last name (used on expense reports). */
@Component({
  selector: 'app-profile-dialog',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    DialogModule,
    InputTextModule,
    FloatLabelModule,
  ],
  template: `
    <p-dialog
      header="Bienvenue !"
      [visible]="visible()"
      [modal]="true"
      [closable]="false"
      [draggable]="false"
      [style]="{ width: '24rem' }"
    >
      <p class="mt-0">Merci de renseigner votre prénom et votre nom.</p>
      <div class="flex flex-column gap-4 mt-4">
        <p-floatlabel>
          <input pInputText id="profile-name" class="w-full" [(ngModel)]="name" />
          <label for="profile-name">Prénom</label>
        </p-floatlabel>
        <p-floatlabel>
          <input pInputText id="profile-surname" class="w-full" [(ngModel)]="surname" />
          <label for="profile-surname">Nom</label>
        </p-floatlabel>
        <p-button
          label="Valider"
          icon="pi pi-check"
          [loading]="saving()"
          [disabled]="!name.trim() || !surname.trim()"
          (onClick)="save()"
        />
      </div>
    </p-dialog>
  `,
})
export class ProfileDialogComponent {
  private readonly authService = inject(AuthService);
  private readonly authClient = inject(AuthClient);
  private readonly messageService = inject(MessageService);

  readonly visible = computed(() => this.authService.needsProfile());
  readonly saving = signal(false);
  name = this.authService.currentUser()?.name ?? '';
  surname = this.authService.currentUser()?.surname ?? '';

  save(): void {
    this.saving.set(true);
    this.authClient
      .update_me(
        new UpdateMyProfileRequest({ name: this.name.trim(), surname: this.surname.trim() }),
      )
      .subscribe({
        next: (user) => {
          this.authService.currentUser.set(user);
          this.saving.set(false);
        },
        error: (error) => {
          this.saving.set(false);
          this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
        },
      });
  }
}
