import { Component, computed, inject, input } from '@angular/core';

import { AuthService } from '../../core/auth/auth.service';

/** « Vous », next to the name of whoever is logged in; nothing next to the others. */
@Component({
  selector: 'app-you-tag',
  // Otherwise it would still take its gap in a row.
  host: { '[style.display]': "isYou() ? null : 'none'" },
  template: `
    @if (isYou()) {
      <span class="you">Vous</span>
    }
  `,
  styles: `
    .you {
      padding: 0.0625rem 0.4rem;
      border-radius: 1rem;
      background: var(--p-primary-color);
      color: var(--p-primary-contrast-color);
      font-size: 0.7rem;
      font-weight: 600;
      white-space: nowrap;
    }
  `,
})
export class YouTagComponent {
  private readonly auth = inject(AuthService);

  readonly userId = input.required<string>();
  readonly isYou = computed(() => this.userId() === this.auth.currentUser()?.id);
}
