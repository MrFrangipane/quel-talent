import { Component, computed, inject } from '@angular/core';

import { MoodboardLive } from './moodboard-live';
import { cursorColor } from './moodboard-live-model';

/** On the canvas: where the others point. Apart from the widget, as they never stop moving. */
@Component({
  selector: 'app-moodboard-cursors',
  host: { 'aria-hidden': 'true' },
  template: `
    @for (cursor of cursors(); track cursor.id) {
      <div
        class="cursor"
        [style.--color]="cursor.color"
        [style.translate]="cursor.at.x + 'px ' + cursor.at.y + 'px'"
      >
        <div class="mark">
          <svg width="18" height="18" viewBox="0 0 18 18">
            <path d="M1 1 L16 7 L9.5 9.5 L7 16 Z" />
          </svg>
          <span>{{ cursor.name }}</span>
        </div>
      </div>
    }
  `,
  styles: `
    :host {
      position: absolute;
      top: 0;
      left: 0;
      pointer-events: none;
    }

    .cursor {
      position: absolute;
      transition: translate 100ms linear;
    }

    // The same on screen at any zoom.
    .mark {
      position: absolute;
      transform-origin: 0 0;
      transform: scale(calc(1 / var(--scale)));
    }

    svg {
      display: block;
      fill: var(--color);
      stroke: #fff;
      stroke-width: 1.5;
    }

    span {
      position: absolute;
      top: 1rem;
      left: 0.75rem;
      padding: 0.125rem 0.375rem;
      border-radius: 0.25rem;
      background: var(--color);
      color: #fff;
      font-size: 0.75rem;
      white-space: nowrap;
    }
  `,
})
export class MoodboardCursorsComponent {
  private readonly live = inject(MoodboardLive);

  readonly cursors = computed(() =>
    this.live.others().flatMap((other) => {
      const at = this.live.cursors().get(other.id);
      return at ? [{ id: other.id, name: other.name, color: cursorColor(other), at }] : [];
    }),
  );
}
