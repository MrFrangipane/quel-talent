import { Component, inject, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { MessageModule } from 'primeng/message';

import { environment } from '../../../../../environments/environment';
import { MaintenanceClient } from '../../../../core/api/api-client';
import { apiErrorMessage } from '../../../../core/utils/api-error';

/** Asks for a short-lived download link and lets the browser follow it: the backup (possibly
 * several GB) goes straight to the downloads folder, with the browser's own progress. */
@Component({
  selector: 'app-backup-export-card',
  imports: [ButtonModule, CardModule, MessageModule],
  template: `
    <p-card header="Exporter une sauvegarde">
      <div class="flex flex-column gap-3">
        <p class="m-0 line-height-3">
          Téléchargez un <code>.zip</code> contenant la base de données (<code>database.sql</code>,
          restaurable avec <code>psql</code>) et tous les fichiers envoyés (justificatifs et notes
          de frais, dans <code>uploads/</code>).
        </p>
        <div class="flex flex-wrap align-items-center gap-3">
          <p-button
            label="Télécharger la sauvegarde"
            icon="pi pi-download"
            severity="secondary"
            [loading]="requesting()"
            (onClick)="download()"
          />
        </div>
        @if (started()) {
          <p-message severity="info" icon="pi pi-info-circle">
            Le téléchargement démarre dans le navigateur&nbsp;: suivez sa progression dans vos
            téléchargements.
          </p-message>
        }
      </div>
    </p-card>
  `,
})
export class BackupExportCardComponent {
  private readonly client = inject(MaintenanceClient);
  private readonly messageService = inject(MessageService);

  readonly requesting = signal(false);
  readonly started = signal(false);

  download(): void {
    this.requesting.set(true);
    this.started.set(false);
    this.client.create_backup_link().subscribe({
      next: (link) => {
        this.requesting.set(false);
        this.started.set(true);
        // `download` keeps the page in place even if the server answers with an error (same
        // origin in production; the response is an attachment anyway).
        const anchor = document.createElement('a');
        anchor.href = `${environment.apiUrl}${link.url}`;
        anchor.download = '';
        anchor.click();
      },
      error: (error: unknown) => {
        this.requesting.set(false);
        this.messageService.add({
          severity: 'error',
          summary: 'Export impossible',
          detail: apiErrorMessage(error),
          sticky: true,
        });
      },
    });
  }
}
