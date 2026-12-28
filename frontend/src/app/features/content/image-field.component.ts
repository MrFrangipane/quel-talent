import { Component, inject, input, model, signal } from '@angular/core';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';

import { MediaClient } from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { MediaLibraryDialogComponent } from '../media/media-library-dialog.component';

/** An image dropped, uploaded or picked in the edition's library. Its address is never shown. */
@Component({
  selector: 'app-image-field',
  imports: [ButtonModule, MediaLibraryDialogComponent],
  template: `
    <div
      class="zone"
      [class.over]="over()"
      (dragover)="$event.preventDefault(); over.set(true)"
      (dragleave)="over.set(false)"
      (drop)="drop($event)"
    >
      @if (value()) {
        <img [src]="value()" [alt]="label()" />
      } @else {
        <span class="text-sm text-color-secondary">Déposez une image ici</span>
      }
      <div class="flex flex-wrap justify-content-center gap-1">
        <p-button
          [label]="value() ? 'Remplacer' : 'Choisir un fichier'"
          [ariaLabel]="(value() ? 'Remplacer : ' : 'Choisir un fichier : ') + label()"
          icon="pi pi-upload"
          size="small"
          severity="secondary"
          [outlined]="true"
          [loading]="uploading()"
          (onClick)="fileInput.click()"
        />
        <p-button
          label="Médiathèque"
          [ariaLabel]="'Choisir dans la médiathèque : ' + label()"
          icon="pi pi-images"
          size="small"
          severity="secondary"
          [text]="true"
          (onClick)="libraryVisible.set(true)"
        />
        @if (value()) {
          <p-button
            label="Retirer"
            [ariaLabel]="'Retirer : ' + label()"
            icon="pi pi-times"
            size="small"
            severity="secondary"
            [text]="true"
            (onClick)="value.set('')"
          />
        }
      </div>
      <input
        #fileInput
        type="file"
        hidden
        accept=".png,.jpg,.jpeg,.webp,.gif"
        [attr.aria-label]="'Fichier : ' + label()"
        (change)="upload(fileInput.files?.[0]); fileInput.value = ''"
      />
    </div>
    <app-media-library-dialog
      mode="image"
      [occurrenceId]="occurrenceId()"
      [(visible)]="libraryVisible"
      (picked)="value.set($event.url)"
    />
  `,
  styles: `
    :host {
      display: block;
    }
    .zone {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      align-items: center;
      justify-content: center;
      min-height: 7rem;
      padding: 0.75rem;
      border: 1px dashed var(--p-inputtext-border-color);
      border-radius: var(--p-border-radius-md);
    }
    .zone.over {
      background: var(--p-highlight-background);
      border-color: var(--p-primary-color);
    }
    img {
      max-width: 100%;
      max-height: 8rem;
      object-fit: contain;
    }
  `,
})
export class ImageFieldComponent {
  private readonly client = inject(MediaClient);
  private readonly messageService = inject(MessageService);

  readonly label = input.required<string>();
  readonly occurrenceId = input.required<number>();
  readonly value = model.required<string>();
  /** Two-way, so that the form waits for the upload before saving. */
  readonly uploading = model(false);

  readonly over = signal(false);
  readonly libraryVisible = signal(false);

  drop(event: DragEvent): void {
    event.preventDefault();
    this.over.set(false);
    this.upload(event.dataTransfer?.files[0]);
  }

  upload(file: File | undefined): void {
    if (!file || this.uploading()) return;
    this.uploading.set(true);
    this.client
      .upload_media_file(this.occurrenceId(), { data: file, fileName: file.name })
      .subscribe({
        next: (added) => {
          this.uploading.set(false);
          if (added.is_image) this.value.set(added.url);
          else
            this.messageService.add({
              severity: 'error',
              summary: "Ce fichier n'est pas une image",
            });
        },
        error: (error) => {
          this.uploading.set(false);
          this.messageService.add({
            severity: 'error',
            summary: apiErrorMessage(error),
            detail: file.name,
          });
        },
      });
  }
}
