import { Component, computed, input, linkedSignal } from '@angular/core';

import { ProofImageComponent } from './proof-image.component';

/** Thumbnail strip + large page view with zoom (legacy panzoom viewer). */
@Component({
  selector: 'app-proof-viewer',
  imports: [ProofImageComponent],
  template: `
    <div class="flex gap-2">
      @if (pages().length > 1) {
        <div class="thumbnails">
          @for (page of pages(); track page) {
            <div
              class="thumbnail"
              [class.selected]="page === selected()"
              (click)="selected.set(page)"
            >
              <app-proof-image
                [proofId]="proofId()"
                [page]="page"
                [thumbnail]="true"
                [kind]="kind()"
              />
            </div>
          }
        </div>
      }
      <div class="viewer" [style.height]="height()" (wheel)="onWheel($event)">
        <div class="zoom" [style.transform]="'scale(' + zoom() + ')'">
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
    .thumbnails {
      width: 6rem;
      flex-shrink: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .thumbnail {
      cursor: pointer;
      border: 3px solid transparent;
    }
    .thumbnail.selected {
      border-color: var(--p-primary-color);
    }
    .viewer {
      flex: 1;
      overflow: auto;
      background: var(--p-gray-200);
    }
    .zoom {
      transform-origin: top left;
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
  readonly zoom = linkedSignal({ source: this.proofId, computation: () => 1 });

  onWheel(event: WheelEvent): void {
    if (!event.ctrlKey && !event.altKey) return;
    event.preventDefault();
    const next = this.zoom() * (event.deltaY < 0 ? 1.1 : 0.9);
    this.zoom.set(Math.min(5, Math.max(1, next)));
  }
}
