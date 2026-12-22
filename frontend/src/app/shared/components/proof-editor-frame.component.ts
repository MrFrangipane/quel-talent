import { Component, computed, inject, input, signal } from '@angular/core';
import { DialogModule } from 'primeng/dialog';

import { LayoutService } from '../../core/layout.service';
import { ProofImageComponent } from './proof-image.component';
import { ProofOriginalButtonComponent } from './proof-original-button.component';
import { ProofViewerComponent } from './proof-viewer.component';
import { NoTouchAutofocusDirective } from '../directives/no-touch-autofocus.directive';
import { BackClosesDialogDirective } from '../directives/back-closes-dialog.directive';

/**
 * Layout of a proof editor: the form (projected) and its proof.
 * - Wide screens: form on the left, the pan/zoom viewer on the right, to check while typing.
 * - Otherwise: form, then a thumbnail that opens the viewer full screen.
 * Both offer the original file in a new tab. Host dialogs use `phone-fullscreen--proof`.
 */
@Component({
  selector: 'app-proof-editor-frame',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    DialogModule,
    ProofImageComponent,
    ProofOriginalButtonComponent,
    ProofViewerComponent,
  ],
  template: `
    <div class="frame" [class.frame--wide]="layout.isWide()">
      <div class="fields"><ng-content /></div>

      <div class="proof">
        <div class="flex align-items-center justify-content-between gap-2 mb-2">
          <span class="text-sm text-color-secondary">
            Justificatif
            @if (pageCount() > 1) {
              · {{ pageCount() }} pages
            }
          </span>
          <app-proof-original-button [proofId]="proofId()" [kind]="kind()" />
        </div>

        @if (layout.isWide()) {
          <app-proof-viewer
            [proofId]="proofId()"
            [pageCount]="pageCount()"
            [kind]="kind()"
            height="min(40rem, calc(90dvh - 9rem))"
          />
        } @else {
          <button
            type="button"
            class="thumbnail"
            [attr.aria-label]="'Agrandir le justificatif (' + pagesLabel() + ')'"
            (click)="fullscreen.set(true)"
          >
            <app-proof-image
              [proofId]="proofId()"
              [kind]="kind()"
              [thumbnail]="true"
              maxHeight="16rem"
            />
            <span class="thumbnail__hint">
              <i class="pi pi-search-plus"></i> Agrandir
              @if (pageCount() > 1) {
                · 1 / {{ pageCount() }}
              }
            </span>
          </button>
        }
      </div>
    </div>

    <p-dialog
      header="Justificatif"
      [modal]="true"
      [visible]="fullscreen()"
      (visibleChange)="fullscreen.set($event)"
      [maximizable]="false"
      [draggable]="false"
      appBackCloses
      styleClass="phone-fullscreen phone-fullscreen--xxl"
      appendTo="body"
    >
      @if (fullscreen()) {
        <app-proof-viewer
          [proofId]="proofId()"
          [pageCount]="pageCount()"
          [kind]="kind()"
          height="calc(100dvh - 10rem)"
        />
        <div class="flex align-items-center justify-content-between gap-2 mt-2">
          <small class="text-color-secondary">
            Molette ou pincement pour zoomer, glisser pour déplacer
          </small>
          <app-proof-original-button [proofId]="proofId()" [kind]="kind()" />
        </div>
      }
    </p-dialog>
  `,
  styles: `
    .frame {
      display: flex;
      flex-direction: column;
      gap: 1rem;
    }
    .frame--wide {
      display: grid;
      grid-template-columns: 24rem minmax(0, 1fr);
      align-items: start;
      gap: 1.5rem;
    }
    .thumbnail {
      position: relative;
      display: block;
      width: 100%;
      padding: 0.5rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-border-radius-md);
      background: var(--p-content-background);
      cursor: zoom-in;
    }
    .thumbnail:hover,
    .thumbnail:focus-visible {
      border-color: var(--p-primary-color);
    }
    .thumbnail__hint {
      position: absolute;
      right: 0.5rem;
      bottom: 0.5rem;
      padding: 0.25rem 0.5rem;
      border-radius: var(--p-border-radius-sm);
      background: rgb(0 0 0 / 0.65);
      color: #fff;
      font-size: 0.8rem;
    }
  `,
})
export class ProofEditorFrameComponent {
  readonly layout = inject(LayoutService);

  readonly proofId = input.required<number>();
  readonly pageCount = input(1);
  readonly kind = input<'expense' | 'income'>('expense');

  readonly fullscreen = signal(false);
  readonly pagesLabel = computed(() =>
    this.pageCount() > 1 ? `${this.pageCount()} pages` : '1 page',
  );
}
