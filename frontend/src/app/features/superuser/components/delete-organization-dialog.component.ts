import { Component, computed, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';

import {
  DeleteOrganizationRequest,
  OrganizationResponse,
  OrganizationsClient,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { DialogDirective } from '../../../shared/directives/dialog.directive';

/** A real organization: its name must be typed. */
@Component({
  selector: 'app-delete-organization-dialog',
  imports: [ButtonModule, DialogDirective, DialogModule, FormsModule, InputTextModule],
  template: `
    <p-dialog
      appDialog="sm"
      header="Supprimer l'organisation"
      [closable]="!deleting()"
      [visible]="true"
      (visibleChange)="closed.emit()"
    >
      <div class="flex flex-column gap-3">
        <p class="m-0">
          Toutes les données de « {{ organization().name }} » seront effacées définitivement :
          dépenses, justificatifs, notes de frais, évènements, participants, emails…
        </p>
        <p class="m-0">
          Si elle doit en garder une trace, comme ses pièces comptables, téléchargez d'abord une
          sauvegarde. Les comptes de ses membres ne sont pas supprimés.
        </p>
        <label class="flex flex-column gap-1">
          <span>
            Pour confirmer, tapez <strong>{{ organization().name }}</strong>
          </span>
          <input
            pInputText
            autocomplete="off"
            [ngModel]="typed()"
            (ngModelChange)="typed.set($event)"
          />
        </label>
      </div>
      <ng-template #footer>
        <p-button
          label="Annuler"
          severity="secondary"
          [text]="true"
          [disabled]="deleting()"
          (onClick)="closed.emit()"
        />
        <p-button
          label="Supprimer définitivement"
          severity="danger"
          [loading]="deleting()"
          [disabled]="!confirmed()"
          (onClick)="delete()"
        />
      </ng-template>
    </p-dialog>
  `,
})
export class DeleteOrganizationDialogComponent {
  private readonly client = inject(OrganizationsClient);
  private readonly messages = inject(Messages);

  readonly organization = input.required<OrganizationResponse>();
  readonly closed = output<void>();
  readonly deleted = output<void>();

  readonly typed = signal('');
  readonly deleting = signal(false);
  readonly confirmed = computed(() => this.typed().trim() === this.organization().name);

  delete(): void {
    this.messages.clear();
    this.deleting.set(true);
    const { id } = this.organization();
    const body = new DeleteOrganizationRequest({ name: this.typed().trim() });
    this.client.delete_organization(id, body).subscribe({
      next: () => this.deleted.emit(),
      error: (error) => {
        this.deleting.set(false);
        this.messages.error(error, { fallback: "Impossible de supprimer l'organisation" });
      },
    });
  }
}
