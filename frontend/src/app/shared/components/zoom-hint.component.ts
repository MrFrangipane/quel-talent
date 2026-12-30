import { Component } from '@angular/core';

/** Under a proof that can be zoomed: how, worded for the device, on one line. */
@Component({
  selector: 'app-zoom-hint',
  template: `
    <small class="mouse">Molette pour zoomer, glisser pour déplacer</small>
    <small class="touch">Pincer pour zoomer</small>
  `,
  styles: `
    :host {
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: var(--p-text-muted-color);
    }
    .touch {
      display: none;
    }
    @media (pointer: coarse) {
      .mouse {
        display: none;
      }
      .touch {
        display: inline;
      }
    }
  `,
})
export class ZoomHintComponent {}
