import { Component, inject } from '@angular/core';

import { BrandingService } from '../../core/organization/branding.service';

/** Logo and name on top of the pages opened without an account. */
@Component({
  selector: 'app-public-brand',
  host: { class: 'flex flex-column align-items-center gap-2 text-center' },
  template: `
    <img [src]="branding.logoUrl()" alt="" style="height: 5rem; max-width: 100%" />
    <h1 class="text-primary text-2xl font-bold m-0">{{ branding.name() }}</h1>
  `,
})
export class PublicBrandComponent {
  readonly branding = inject(BrandingService);
}
