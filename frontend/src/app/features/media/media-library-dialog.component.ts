import {
  Component,
  computed,
  effect,
  inject,
  input,
  model,
  output,
  signal,
  untracked,
} from '@angular/core';
import { ConfirmationService, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { catchError, concatMap, EMPTY, finalize, from, tap } from 'rxjs';

import { MediaClient, MediaFileResponse } from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { mediaReference } from './media-reference';
import { BackClosesDialogDirective } from '../../shared/directives/back-closes-dialog.directive';

/** Images and PDFs of an edition, for its emails: add, copy the address, delete, or choose one. */
@Component({
  selector: 'app-media-library-dialog',
  imports: [BackClosesDialogDirective, ButtonModule, DialogModule],
  templateUrl: './media-library-dialog.component.html',
  styles: `
    .files {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr));
      gap: 0.75rem;
      min-height: 8rem;
    }
    .file {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      min-width: 0;
      padding: 0.5rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-border-radius-md);
    }
    .thumbnail {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 7rem;
      color: var(--p-text-muted-color);
      background: var(--p-content-hover-background);
      border-radius: var(--p-border-radius-sm);
    }
    .thumbnail img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
    }
    .name {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
  `,
})
export class MediaLibraryDialogComponent {
  private readonly client = inject(MediaClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly IMAGES = '.png,.jpg,.jpeg,.webp,.gif';

  readonly occurrenceId = input.required<number>();
  /** `image` offers to choose an image, `any` a file for a template (PDFs too); `manage` does not. */
  readonly mode = input<'manage' | 'image' | 'any'>('manage');
  readonly visible = model(false);
  readonly picked = output<MediaFileResponse>();

  private readonly files = signal<MediaFileResponse[]>([]);
  readonly shown = computed(() =>
    this.mode() === 'image' ? this.files().filter((file) => file.is_image) : this.files(),
  );
  readonly loading = signal(false);
  readonly uploading = signal(false);

  constructor() {
    effect(() => {
      const occurrenceId = this.occurrenceId();
      if (this.visible()) untracked(() => this.load(occurrenceId));
    });
  }

  describe(file: MediaFileResponse): string {
    const size =
      file.size_bytes < 1024 * 1024
        ? `${Math.max(1, Math.round(file.size_bytes / 1024))} Ko`
        : `${(file.size_bytes / 1024 / 1024).toFixed(1).replace('.', ',')} Mo`;
    return file.is_image ? `${file.width} × ${file.height} · ${size}` : `PDF · ${size}`;
  }

  /** One file after another; a refused file does not stop the next ones. */
  upload(field: HTMLInputElement): void {
    const chosen = [...(field.files ?? [])];
    field.value = ''; // the same file can be chosen again
    if (!chosen.length || this.uploading()) return;
    const occurrenceId = this.occurrenceId();
    this.uploading.set(true);
    from(chosen)
      .pipe(
        concatMap((file) =>
          this.client.upload_media_file(occurrenceId, { data: file, fileName: file.name }).pipe(
            tap((added) => {
              if (this.occurrenceId() === occurrenceId)
                this.files.update((files) => [added, ...files]);
            }),
            catchError((error) => {
              this.error(error, file.name);
              return EMPTY;
            }),
          ),
        ),
        finalize(() => this.uploading.set(false)),
      )
      .subscribe();
  }

  choose(file: MediaFileResponse): void {
    this.visible.set(false);
    this.picked.emit(file);
  }

  /** In a template, the variable: an address would tie it to this server. */
  copy(file: MediaFileResponse): void {
    const forTemplate = this.mode() === 'any';
    navigator.clipboard.writeText(forTemplate ? mediaReference(file) : file.url).then(
      () =>
        this.messageService.add({
          severity: 'success',
          summary: forTemplate ? 'Variable copiée' : 'Adresse copiée',
        }),
      () => this.messageService.add({ severity: 'error', summary: 'Impossible de copier' }),
    );
  }

  remove(file: MediaFileResponse): void {
    this.confirmationService.confirm({
      header: 'Supprimer un fichier',
      message:
        `Supprimer ${file.filename} ? Les emails déjà envoyés ou en attente qui le montrent ` +
        "ne l'afficheront plus. Cette action est définitive.",
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () =>
        this.client.delete_media_file(file.id).subscribe({
          next: () => this.files.update((files) => files.filter(({ id }) => id !== file.id)),
          error: (error) => this.error(error),
        }),
    });
  }

  private load(occurrenceId: number): void {
    this.files.set([]);
    this.loading.set(true);
    this.client.get_media_files(occurrenceId).subscribe({
      next: (files) => {
        if (this.occurrenceId() !== occurrenceId) return;
        this.files.set(files);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  private error(error: unknown, detail?: string): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error), detail });
  }
}
