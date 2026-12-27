import { Component, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';

import { SuppressionsDialogComponent } from './suppressions-dialog.component';

/** Configuration › Emails: the addresses no email goes to, whatever the edition. */
@Component({
  selector: 'app-suppressions-card',
  imports: [ButtonModule, CardModule, SuppressionsDialogComponent],
  template: `
    <p-card header="Désinscriptions">
      <div class="flex flex-wrap align-items-center justify-content-between gap-2">
        <span class="text-sm text-color-secondary">
          Les adresses qui ne reçoivent plus aucun email, quelle que soit l'édition : désinscrites
          par le lien des emails, ou ajoutées à la main.
        </span>
        <p-button
          label="Voir la liste"
          icon="pi pi-ban"
          severity="secondary"
          [outlined]="true"
          size="small"
          (onClick)="visible.set(true)"
        />
      </div>
    </p-card>
    <app-suppressions-dialog [(visible)]="visible" />
  `,
})
export class SuppressionsCardComponent {
  readonly visible = signal(false);
}
