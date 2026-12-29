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
  templateUrl: './proof-editor-frame.component.html',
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
