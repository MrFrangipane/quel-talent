import { DOCUMENT } from '@angular/common';
import { inject, Injectable, signal } from '@angular/core';
import { palette, updatePreset } from '@primeuix/themes';

import { readableOn } from '../utils/colors';

export const APP_NAME = 'Quel Talent !';

interface Branding {
  name: string;
  /** Empty: the app's own. */
  color: string;
  logo_url: string;
}

/** The name, logo and color of the organization the page is about; the app's own without one. */
@Injectable({ providedIn: 'root' })
export class BrandingService {
  private readonly document = inject(DOCUMENT);

  readonly name = signal(APP_NAME);
  readonly logoUrl = signal('logo.png');

  apply({ name, color, logo_url }: Branding): void {
    this.name.set(name);
    this.logoUrl.set(logo_url);
    this.document.querySelector('link[rel="icon"]')?.setAttribute('href', logo_url);
    if (!color) return;
    updatePreset({
      semantic: {
        primary: palette(color),
        colorScheme: { light: { primary: { contrastColor: readableOn(color) } } },
      },
    });
  }
}
