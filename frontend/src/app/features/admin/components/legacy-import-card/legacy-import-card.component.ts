import { DecimalPipe } from '@angular/common';
import { HttpClient, HttpErrorResponse, HttpEventType, HttpResponse } from '@angular/common/http';
import { Component, computed, inject, output, signal, viewChild } from '@angular/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { FileSelectEvent, FileUpload, FileUploadModule } from 'primeng/fileupload';
import { MessageModule } from 'primeng/message';
import { ProgressBarModule } from 'primeng/progressbar';
import { TableModule } from 'primeng/table';

import { environment } from '../../../../../environments/environment';
import { ILegacyImportResponse } from '../../../../core/api/api-client';
import { CurrentOccurrenceStore } from '../../../../core/current-occurrence.store';
import { ReferenceDataStore } from '../../../../core/reference-data.store';

/** The endpoint is called with HttpClient rather than the generated `LegacyImportClient`, which
 * cannot report upload progress; the JSON body is the generated response shape. */
type LegacyImportResponse = ILegacyImportResponse;

const TABLE_LABELS: Record<string, string> = {
  events: 'Évènements',
  event_occurrences: 'Occurrences',
  departments: 'Pôles',
  department_budgets: 'Budgets de pôle',
  expense_types: 'Types de dépense',
  income_types: 'Types de recette',
  expense_proofs: 'Justificatifs de dépense',
  income_proofs: 'Justificatifs de recette',
  expense_reports: 'Notes de frais',
  attendee_teams: 'Équipes',
  attendees: 'Participants (staff, équipes)',
  surveys: 'Questionnaires',
  survey_responses: 'Réponses aux questionnaires',
};

type Step = 'idle' | 'uploading' | 'processing' | 'done';

@Component({
  selector: 'app-legacy-import-card',
  imports: [
    DecimalPipe,
    ButtonModule,
    CardModule,
    FileUploadModule,
    MessageModule,
    ProgressBarModule,
    TableModule,
  ],
  template: `
    <p-card header="Importer une sauvegarde de l'ancienne application">
      <div class="flex flex-column gap-3">
        <p class="m-0 line-height-3">
          Choisissez le fichier <code>backup-JJ-MM-AAAA.zip</code> produit par l'ancienne
          application (il contient <code>database.sql</code> et <code>uploads.zip</code>).
        </p>
        <p-message severity="warn" icon="pi pi-exclamation-triangle">
          <div class="line-height-3">
            Les évènements, occurrences, pôles, budgets, types de dépense et de recette,
            justificatifs, notes de frais, équipes, participants et questionnaires actuels seront
            <strong>remplacés</strong> par ceux de la sauvegarde.<br />
            Les utilisateurs et les états de justificatif sont conservés&nbsp;; les membres de
            l'ancienne application qui ne se sont pas encore connectés sont créés avec leurs rôles.
          </div>
        </p-message>

        <div class="flex flex-wrap align-items-center gap-3">
          <p-fileupload
            #fileUpload
            mode="basic"
            [auto]="false"
            chooseLabel="Choisir une sauvegarde..."
            chooseIcon="pi pi-folder-open"
            accept=".zip,application/zip,application/x-zip-compressed"
            [maxFileSize]="maxFileSize"
            [disabled]="busy()"
            (onSelect)="onSelect($event)"
            (onClear)="file.set(null)"
          />
          <p-button
            label="Importer"
            icon="pi pi-upload"
            severity="danger"
            [disabled]="!file() || busy()"
            [loading]="busy()"
            (onClick)="confirmImport()"
          />
        </div>

        @if (step() === 'uploading') {
          <div class="flex flex-column gap-1">
            <small
              >Envoi du fichier… {{ uploadedMb() | number: '1.0-0' }} /
              {{ totalMb() | number: '1.0-0' }} Mo</small
            >
            <p-progressbar [value]="progress()" styleClass="upload-progress" />
          </div>
        }
        @if (step() === 'processing') {
          <div class="flex flex-column gap-1">
            <small
              >Import en cours (base de données et justificatifs), ne fermez pas la page…</small
            >
            <p-progressbar mode="indeterminate" [style]="{ height: '6px' }" />
          </div>
        }

        @if (result(); as report) {
          <p-message severity="success" icon="pi pi-check">
            Sauvegarde importée : {{ report.files_restored }} fichiers restaurés,
            {{ report.users_created }} utilisateur(s) créé(s).
          </p-message>
          @for (warning of report.warnings; track warning) {
            <p-message severity="warn" icon="pi pi-info-circle">{{ warning }}</p-message>
          }
          <p-table [value]="rows()" size="small" [stripedRows]="true">
            <ng-template #header>
              <tr>
                <th>Données</th>
                <th class="text-right">Lignes importées</th>
              </tr>
            </ng-template>
            <ng-template #body let-row>
              <tr>
                <td>{{ row.label }}</td>
                <td class="text-right">{{ row.count }}</td>
              </tr>
            </ng-template>
          </p-table>
          <small class="text-color-secondary">
            Version de l'ancienne application : {{ report.legacy_commit || 'inconnue' }} (révision
            de base {{ report.legacy_revision || 'inconnue' }})
          </small>
        }
      </div>
    </p-card>
  `,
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
  private readonly store = inject(ReferenceDataStore);
  private readonly currentOccurrence = inject(CurrentOccurrenceStore);
  private readonly confirmationService = inject(ConfirmationService);
  private readonly messageService = inject(MessageService);

  /** Emitted once the backup replaced the data, for the other cards to reload it. */
  readonly imported = output<void>();

  readonly maxFileSize = 4 * 1024 * 1024 * 1024; // matches nginx's client_max_body_size
  readonly fileUpload = viewChild<FileUpload>('fileUpload');
  readonly file = signal<File | null>(null);
  readonly step = signal<Step>('idle');
  readonly progress = signal(0);
  readonly uploadedMb = signal(0);
  readonly result = signal<LegacyImportResponse | null>(null);
  readonly busy = computed(() => this.step() === 'uploading' || this.step() === 'processing');
  readonly totalMb = computed(() => (this.file()?.size ?? 0) / 1024 / 1024);
  readonly rows = computed(() =>
    Object.entries(this.result()?.rows ?? {}).map(([table, count]) => ({
      label: TABLE_LABELS[table] ?? table,
      count,
    })),
  );

  onSelect(event: FileSelectEvent): void {
    this.file.set(event.currentFiles[0] ?? null);
    this.result.set(null);
  }

  confirmImport(): void {
    const file = this.file();
    if (!file) return;
    this.confirmationService.confirm({
      header: 'Remplacer les données ?',
      message:
        `Toutes les données comptables et évènementielles actuelles seront remplacées par celles de ` +
        `« ${file.name} ». Cette opération est irréversible.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Remplacer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.upload(file),
    });
  }

  private upload(file: File): void {
    const body = new FormData();
    body.append('file', file, file.name);
    this.result.set(null);
    this.progress.set(0);
    this.uploadedMb.set(0);
    this.step.set('uploading');
    this.http
      .post<LegacyImportResponse>(`${environment.apiUrl}/api/v1/admin/legacy-import`, body, {
        reportProgress: true,
        observe: 'events',
      })
      .subscribe({
        next: (event) => {
          if (event.type === HttpEventType.UploadProgress) {
            this.uploadedMb.set(event.loaded / 1024 / 1024);
            this.progress.set(event.total ? Math.round((100 * event.loaded) / event.total) : 0);
            if (event.total && event.loaded >= event.total) this.step.set('processing');
          } else if (event instanceof HttpResponse && event.body) {
            this.done(event.body);
          }
        },
        error: (error: unknown) => {
          this.step.set('idle');
          this.messageService.add({
            severity: 'error',
            summary: 'Import impossible',
            detail: importErrorMessage(error),
            sticky: true,
          });
        },
      });
  }

  private done(report: LegacyImportResponse): void {
    this.step.set('done');
    this.result.set(report);
    this.file.set(null);
    this.fileUpload()?.clear();
    // Legacy ids are kept: the stored selection would now point to another (or no) occurrence.
    this.currentOccurrence.clear();
    this.store.refresh().subscribe();
    this.imported.emit();
    this.messageService.add({ severity: 'success', summary: 'Sauvegarde importée', life: 4000 });
  }
}

function importErrorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) return 'Une erreur est survenue';
  if (typeof error.error?.detail === 'string') return error.error.detail;
  if (error.status === 403) return 'Réservé aux administrateurs';
  if (error.status === 413) return 'Fichier trop volumineux pour le serveur';
  if (error.status === 0) return 'Le serveur ne répond pas (connexion interrompue ?)';
  return `Erreur ${error.status}`;
}
