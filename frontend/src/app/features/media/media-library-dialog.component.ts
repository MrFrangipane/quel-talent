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
import { ConfirmationService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { TooltipModule } from 'primeng/tooltip';
import { catchError, concatMap, EMPTY, finalize, from, tap } from 'rxjs';

import { MediaClient, MediaFileResponse } from '../../core/api/api-client';
import { Messages } from '../../core/messages.service';
import { confirmDelete } from '../../core/utils/confirm';
import { LoadState } from '../../core/utils/load-state';
import { LoadStateComponent } from '../../shared/components/load-state.component';
import { mediaReference } from './media-reference';
import { DialogDirective } from '../../shared/directives/dialog.directive';

/** Images and PDFs of an edition, for its emails: add, copy the address, delete, or choose one. */
@Component({
  selector: 'app-media-library-dialog',
  imports: [TooltipModule, DialogDirective, ButtonModule, DialogModule, LoadStateComponent],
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
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly IMAGES = '.png,.jpg,.jpeg,.webp,.gif';

  readonly editionId = input.required<number>();
  /** `image` offers to choose an image, `any` a file for a template (PDFs too); `manage` does not. */
  readonly mode = input<'manage' | 'image' | 'any'>('manage');
  readonly visible = model(false);
  readonly picked = output<MediaFileResponse>();

  private readonly files = signal<MediaFileResponse[]>([]);
  readonly shown = computed(() =>
    this.mode() === 'image' ? this.files().filter((file) => file.is_image) : this.files(),
  );
  readonly state = new LoadState();
  readonly uploading = signal(false);

  constructor() {
    effect(() => {
      this.editionId();
      if (!this.visible()) return;
      untracked(() => {
        this.state.reset();
        this.load();
      });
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
    const editionId = this.editionId();
    this.uploading.set(true);
    from(chosen)
      .pipe(
        concatMap((file) =>
          this.client.upload_media_file(editionId, { data: file, fileName: file.name }).pipe(
            tap((added) => {
              if (this.editionId() === editionId) this.files.update((files) => [added, ...files]);
            }),
            catchError((error) => {
              this.messages.error(error, { detail: file.name });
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
    this.messages.copy(
      forTemplate ? mediaReference(file) : file.url,
      forTemplate ? 'Variable copiée' : 'Adresse copiée',
    );
  }

  remove(file: MediaFileResponse): void {
    confirmDelete(this.confirmationService, {
      header: 'Supprimer le fichier',
      message:
        `Supprimer ${file.filename} ? Les emails déjà envoyés ou en attente qui le montrent ` +
        "ne l'afficheront plus. Cette action est définitive.",
      accept: () =>
        this.client.delete_media_file(file.id).subscribe({
          next: () => this.files.update((files) => files.filter(({ id }) => id !== file.id)),
          error: (error) => this.messages.error(error),
        }),
    });
  }

  load(): void {
    this.state.run(this.client.get_media_files(this.editionId()), (files) => this.files.set(files));
  }
}
