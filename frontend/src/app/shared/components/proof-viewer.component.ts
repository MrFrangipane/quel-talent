import {
  Component,
  computed,
  effect,
  input,
  linkedSignal,
  untracked,
  viewChild,
} from '@angular/core';

import { PanZoomDirective } from '../directives/pan-zoom.directive';
import { ProofImageComponent } from './proof-image.component';

/**
 * Thumbnail strip + large page view on a pan/zoom canvas (as in the legacy viewer):
 * drag to pan, mouse wheel or pinch to zoom. Only the thumbnail strip scrolls.
 */
@Component({
  selector: 'app-proof-viewer',
  imports: [PanZoomDirective, ProofImageComponent],
  template: `
    <div class="viewer" [style.height]="height()">
      @if (pages().length > 1) {
        <div class="thumbnails">
          @for (page of pages(); track page) {
            <button
              type="button"
              class="thumbnail"
              [class.selected]="page === selected()"
              [attr.aria-label]="'Afficher la page ' + (page + 1)"
              [attr.aria-pressed]="page === selected()"
              (click)="selected.set(page)"
            >
              <app-proof-image
                [proofId]="proofId()"
                [page]="page"
                [thumbnail]="true"
                [kind]="kind()"
              />
            </button>
          }
        </div>
      }
      <!-- Without the last one, the browser would drag the image itself. -->
      <div
        appPanZoom
        class="canvas"
        [minScale]="0.5"
        [maxScale]="8"
        (dragstart)="$event.preventDefault()"
      >
        <div class="page">
          <app-proof-image
            [proofId]="proofId()"
            [page]="selected()"
            [kind]="kind()"
            [maxHeight]="height()"
          />
        </div>
      </div>
    </div>
  `,
  styles: `
    /* Phones: page on top, thumbnails in a horizontal strip below it. */
    .viewer {
      display: flex;
      flex-direction: column-reverse;
      gap: 0.5rem;
    }
    .thumbnails {
      height: 5rem;
      flex-shrink: 0;
      overflow-x: auto;
      display: flex;
      gap: 0.5rem;
      padding-bottom: 0.25rem;
    }
    .thumbnail {
      flex-shrink: 0;
      width: 4rem;
      padding: 0;
      background: none;
      cursor: pointer;
      border: 3px solid transparent;
    }
    /* Tablet and up: thumbnails in a column on the left. */
    @media (min-width: 768px) {
      .viewer {
        flex-direction: row;
      }
      .thumbnails {
        width: 6.5rem;
        height: 100%;
        overflow-x: visible;
        overflow-y: auto;
        flex-direction: column;
        padding-bottom: 0;
        padding-right: 0.25rem;
      }
      .thumbnail {
        width: auto;
      }
    }
    .thumbnail:focus-visible {
      outline: 2px solid var(--p-primary-color);
      outline-offset: -2px;
    }
    .thumbnail.selected {
      border-color: var(--p-primary-color);
    }
    .canvas {
      position: relative;
      flex: 1;
      min-width: 0;
      min-height: 0;
      overflow: hidden;
      user-select: none;
      touch-action: none;
      cursor: grab;
      background: var(--p-gray-200);
    }
    .canvas:active {
      cursor: grabbing;
    }
    .page {
      position: absolute;
      inset: 0;
      transform-origin: 0 0;
      transform: translate(var(--x), var(--y)) scale(var(--scale));
    }
  `,
})
export class ProofViewerComponent {
  readonly proofId = input.required<number>();
  readonly pageCount = input(1);
  readonly kind = input<'expense' | 'income'>('expense');
  readonly height = input('30rem');

  readonly pages = computed(() => Array.from({ length: this.pageCount() }, (_, index) => index));
  readonly selected = linkedSignal({ source: this.proofId, computation: () => 0 });

  private readonly panZoom = viewChild(PanZoomDirective);

  constructor() {
    // A new proof or page starts back at the original size and position.
    effect(() => {
      this.proofId();
      this.selected();
      untracked(() => this.panZoom()?.reset());
    });
  }
}
