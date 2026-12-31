import { Component, computed, input } from '@angular/core';

import { initials, personColor } from './planning-model';

/** The initials of someone in their colour, next to their name. */
@Component({
  selector: 'app-person-badge',
  template: `
    <span
      class="initials"
      aria-hidden="true"
      [style.background]="'var(--p-' + color() + '-200)'"
      [style.color]="'var(--p-' + color() + '-900)'"
      >{{ letters() }}</span
    >
  `,
  styles: `
    .initials {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 1.35rem;
      height: 1.35rem;
      border-radius: 50%;
      font-size: 0.65rem;
      font-weight: 600;
    }
  `,
})
export class PersonBadgeComponent {
  readonly userId = input.required<string>();
  readonly name = input.required<string>();
  readonly letters = computed(() => initials(this.name()));
  readonly color = computed(() => personColor(this.userId()));
}
