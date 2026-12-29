import { Component, computed, input } from '@angular/core';

import { initials } from './planning-model';

/** The emoji of a volunteer, or their initials. */
@Component({
  selector: 'app-person-badge',
  template: `
    @if (emoji()) {
      <span aria-hidden="true">{{ emoji() }}</span>
    } @else {
      <span class="initials" aria-hidden="true">{{ letters() }}</span>
    }
  `,
  styles: `
    .initials {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 1.35rem;
      height: 1.35rem;
      border-radius: 50%;
      background: var(--p-primary-100);
      color: var(--p-primary-800);
      font-size: 0.65rem;
      font-weight: 600;
    }
  `,
})
export class PersonBadgeComponent {
  readonly name = input.required<string>();
  readonly emoji = input('');
  readonly letters = computed(() => initials(this.name()));
}
