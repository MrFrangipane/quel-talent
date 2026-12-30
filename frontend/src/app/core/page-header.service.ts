import { effect, inject, Injectable, signal, TemplateRef } from '@angular/core';
import { Title } from '@angular/platform-browser';

import { BrandingService } from './organization/branding.service';

/**
 * What the shell's top bar shows for the current page: its title (set by `app-page-frame`), or a
 * whole replacement bar for a detail screen (back, what is shown, its key figure).
 */
@Injectable({ providedIn: 'root' })
export class PageHeaderService {
  private readonly documentTitle = inject(Title);
  private readonly branding = inject(BrandingService);

  readonly title = signal('');
  /** A detail screen's own top bar: replaces the shell's one (navigation, event) while set. */
  readonly bar = signal<TemplateRef<unknown> | null>(null);

  constructor() {
    effect(() => {
      const title = this.title();
      const name = this.branding.name();
      this.documentTitle.setTitle(title ? `${title} · ${name}` : name);
    });
  }
}
