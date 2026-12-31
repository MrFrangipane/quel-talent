import { Component } from '@angular/core';

/** On top of every page of a sandbox: nobody must put anything real there, or wait for an email. */
@Component({
  selector: 'app-sandbox-banner',
  template: `
    <i class="pi pi-info-circle mr-2" aria-hidden="true"></i>
    <span
      ><strong>Bac à sable</strong> : les données peuvent être effacées à tout moment, et aucun
      email ne part.</span
    >
  `,
  styles: `
    :host {
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 0.5rem 1rem;
      font-size: 0.875rem;
      color: var(--p-yellow-900);
      background: var(--p-yellow-100);
    }
  `,
})
export class SandboxBannerComponent {}
