import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { FloatLabelModule } from 'primeng/floatlabel';

import { AuthClient, UpdateMyProfileRequest } from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { AuthService } from '../../core/auth/auth.service';
import { IS_TOUCH_DEVICE } from '../../shared/directives/no-touch-autofocus.directive';

/** Asks new users for their first and last name (used on expense reports). */
@Component({
  selector: 'app-profile-dialog',
  imports: [FormsModule, ButtonModule, DialogModule, InputTextModule, FloatLabelModule],
  template: `
    <p-dialog
      header="Bienvenue !"
      [visible]="visible()"
      [modal]="true"
      [closable]="false"
      [draggable]="false"
      styleClass="app-dialog app-dialog--window"
      [focusOnShow]="focusOnShow"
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
          label="Enregistrer"
          [loading]="saving()"
          [disabled]="!name.trim() || !surname.trim()"
          (onClick)="save()"
        />
      </div>
    </p-dialog>
  `,
})
export class ProfileDialogComponent {
  /** Focusing a field would pop the keyboard up. */
  readonly focusOnShow = !IS_TOUCH_DEVICE;
  private readonly authService = inject(AuthService);
  private readonly authClient = inject(AuthClient);
  private readonly messages = inject(Messages);

  readonly visible = computed(() => this.authService.needsProfile());
  readonly saving = signal(false);
  name = this.authService.currentUser()?.name ?? '';
  surname = this.authService.currentUser()?.surname ?? '';

  save(): void {
    this.messages.clear();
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
          this.messages.error(error);
        },
      });
  }
}
