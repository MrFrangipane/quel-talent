import { Component, computed, inject, input } from '@angular/core';
import { DomSanitizer } from '@angular/platform-browser';

/**
 * An email shown as its recipient will see it. The sandboxed frame keeps the email's styles out of
 * the page and runs none of its scripts. Its origin is kept: without it, browsers refuse to load images
 * from a local server, and the preview would be wrong in development.
 */
@Component({
  selector: 'app-mail-frame',
  template: `
    <iframe
      [srcdoc]="document()"
      sandbox="allow-same-origin"
      referrerpolicy="no-referrer"
      [title]="title()"
      class="w-full border-1 surface-border border-round bg-white"
      [style.height]="height()"
    ></iframe>
  `,
  styles: `
    :host {
      display: block;
    }
    iframe {
      display: block;
    }
  `,
})
export class MailFrameComponent {
  private readonly sanitizer = inject(DomSanitizer);

  readonly html = input.required<string>();
  readonly title = input("Aperçu de l'email");
  readonly height = input('32rem');

  // Trusted on purpose: the frame is sandboxed (no scripts, no navigation of this page).
  readonly document = computed(() => this.sanitizer.bypassSecurityTrustHtml(this.html()));
}
