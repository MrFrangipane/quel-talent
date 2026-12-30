import { DecimalPipe } from '@angular/common';
import { HttpClient, HttpErrorResponse, HttpEventType, HttpResponse } from '@angular/common/http';
import { Component, computed, inject, input, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { FileSelectEvent, FileUpload, FileUploadModule } from 'primeng/fileupload';
import { MessageModule } from 'primeng/message';
import { ProgressBarModule } from 'primeng/progressbar';
import { SelectModule } from 'primeng/select';

import { environment } from '../../../../../environments/environment';
import { OrganizationResponse, ILegacyImportResponse } from '../../../../core/api/api-client';
import { Messages } from '../../../../core/messages.service';
import { askConfirmation } from '../../../../core/utils/confirm';
import { currentEditionKey } from '../../../../core/current-edition.store';
import { LegacyImportReportComponent } from './legacy-import-report.component';

/** The endpoint is called with HttpClient rather than the generated `LegacyImportClient`, which
 * cannot report upload progress; the JSON body is the generated response shape. */
type LegacyImportResponse = ILegacyImportResponse;

type Step = 'idle' | 'uploading' | 'processing' | 'done';

@Component({
  selector: 'app-legacy-import-card',
  imports: [
    DecimalPipe,
    FormsModule,
    ButtonModule,
    CardModule,
    SelectModule,
    FileUploadModule,
    MessageModule,
    ProgressBarModule,
    LegacyImportReportComponent,
  ],
  templateUrl: './legacy-import-card.component.html',
  // PrimeNG animates the bar's width over 1s: progress events come faster than that, each one
  // restarting the animation, so the bar lagged far behind its label. It follows them as they come.
  styles: `
    :host ::ng-deep .upload-progress .p-progressbar-value {
      transition: none;
    }
  `,
})
export class LegacyImportCardComponent {
  private readonly http = inject(HttpClient);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly messages = inject(Messages);

  readonly organizations = input.required<OrganizationResponse[]>();
  readonly target = signal<OrganizationResponse | null>(null);

  readonly maxFileSize = 4 * 1024 * 1024 * 1024; // matches nginx's client_max_body_size
  readonly fileUpload = viewChild<FileUpload>('fileUpload');
  readonly file = signal<File | null>(null);
  readonly step = signal<Step>('idle');
  readonly progress = signal(0);
  readonly uploadedMb = signal(0);
  readonly result = signal<LegacyImportResponse | null>(null);
  readonly busy = computed(() => this.step() === 'uploading' || this.step() === 'processing');
  readonly totalMb = computed(() => (this.file()?.size ?? 0) / 1024 / 1024);

  onSelect(event: FileSelectEvent): void {
    this.file.set(event.currentFiles[0] ?? null);
    this.result.set(null);
  }

  confirmImport(): void {
    const file = this.file();
    const target = this.target();
    if (!file || !target) return;
    askConfirmation(this.confirmationService, {
      header: 'Remplacer les données ?',
      message:
        `Toutes les données comptables et évènementielles actuelles de « ${target.name} » seront ` +
        `remplacées par celles de « ${file.name} ». Cette opération est irréversible.`,
      danger: true,
      acceptLabel: 'Remplacer',
      accept: () => this.upload(file, target),
    });
  }

  private upload(file: File, target: OrganizationResponse): void {
    const body = new FormData();
    body.append('file', file, file.name);
    this.result.set(null);
    this.progress.set(0);
    this.uploadedMb.set(0);
    this.step.set('uploading');
    this.http
      .post<LegacyImportResponse>(
        `${environment.apiUrl}/api/v1/admin/organizations/${target.id}/legacy-import`,
        body,
        { reportProgress: true, observe: 'events' },
      )
      .subscribe({
        next: (event) => {
          if (event.type === HttpEventType.UploadProgress) {
            this.uploadedMb.set(event.loaded / 1024 / 1024);
            this.progress.set(event.total ? Math.round((100 * event.loaded) / event.total) : 0);
            if (event.total && event.loaded >= event.total) this.step.set('processing');
          } else if (event instanceof HttpResponse && event.body) {
            this.done(event.body, target);
          }
        },
        error: (error: unknown) => {
          this.step.set('idle');
          this.messages.error('Import impossible', { detail: importErrorMessage(error) });
        },
      });
  }

  private done(report: LegacyImportResponse, target: OrganizationResponse): void {
    this.step.set('done');
    this.result.set(report);
    this.file.set(null);
    this.fileUpload()?.clear();
    // The edition chosen there would now be another one, or none.
    localStorage.removeItem(currentEditionKey(target.slug));
    this.messages.success('Sauvegarde importée');
  }
}

function importErrorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) return 'Une erreur est survenue';
  if (typeof error.error?.detail === 'string') return error.error.detail;
  if (error.status === 403) return 'Réservé aux super-administrateurs';
  if (error.status === 413) return 'Fichier trop volumineux pour le serveur';
  if (error.status === 0) return 'Le serveur ne répond pas (connexion interrompue ?)';
  return `Erreur ${error.status}`;
}
