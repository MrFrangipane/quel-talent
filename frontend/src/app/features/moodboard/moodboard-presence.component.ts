import { Component, computed, inject } from '@angular/core';
import { TooltipModule } from 'primeng/tooltip';

import { MoodboardLive } from './moodboard-live';
import { cursorColor } from './moodboard-live-model';

const SHOWN = 5;

function initials(name: string): string {
  const words = name.split(/\s+/).filter(Boolean);
  return [words[0], words.length > 1 ? words[words.length - 1] : '']
    .map((word) => [...(word ?? '')][0] ?? '')
    .join('')
    .toUpperCase();
}

/** Over the canvas: who else has the moodboard open. */
@Component({
  selector: 'app-moodboard-presence',
  imports: [TooltipModule],
  template: `
    @if (live.lost()) {
      <span class="lost" role="status">
        <i class="pi pi-exclamation-circle" aria-hidden="true"></i>
        Les changements des autres ne s'affichent plus
      </span>
    }
    @if (people().length) {
      <ul aria-label="Aussi sur ce moodboard">
        @for (person of people(); track person.id) {
          <li
            [style.background]="person.color"
            [attr.aria-label]="person.name"
            [pTooltip]="person.name"
            tooltipPosition="top"
          >
            {{ person.initials }}
          </li>
        }
        @if (more()) {
          <li class="more" [attr.aria-label]="more() + ' de plus'">+{{ more() }}</li>
        }
      </ul>
    }
  `,
  styles: `
    // On phones at the top, as the zoom is at the bottom.
    :host {
      position: absolute;
      top: 0.75rem;
      left: 0.75rem;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.5rem;
    }

    @media (min-width: 768px) {
      :host {
        top: auto;
        bottom: 0.75rem;
      }
    }

    ul {
      display: flex;
      gap: 0.25rem;
      margin: 0;
      padding: 0;
      list-style: none;
    }

    li {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 2rem;
      height: 2rem;
      border: 2px solid var(--p-content-background);
      border-radius: 50%;
      color: #fff;
      font-size: 0.75rem;
      font-weight: 600;
      cursor: default;
    }

    .more {
      background: var(--p-text-muted-color);
    }

    .lost {
      padding: 0.25rem 0.5rem;
      border: 1px solid var(--p-content-border-color);
      border-radius: var(--p-content-border-radius);
      background: var(--p-content-background);
      font-size: 0.875rem;
    }
  `,
})
export class MoodboardPresenceComponent {
  readonly live = inject(MoodboardLive);

  readonly people = computed(() =>
    this.live
      .others()
      .slice(0, SHOWN)
      .map((other) => ({
        id: other.id,
        name: other.name,
        initials: initials(other.name),
        color: cursorColor(other),
      })),
  );
  readonly more = computed(() => this.live.others().length - this.people().length);
}
