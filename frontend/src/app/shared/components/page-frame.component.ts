import { Component, DestroyRef, effect, inject, input } from '@angular/core';

import { PageHeaderService } from '../../core/page-header.service';

/**
 * Page root: content centred with a max width (blueprint §5.6). The title is shown by the shell's
 * top bar (and the browser tab); the page keeps it as its heading for screen readers.
 * Every page shares the same width so content edges line up across navigation.
 */
@Component({
  selector: 'app-page-frame',
  // `title="…"` also lands on the element, where the browser shows it as a tooltip on the whole page.
  host: { '[attr.title]': 'null' },
  template: `
    <div class="mx-auto" [style.max-width]="wide() ? '110rem' : '80rem'">
      @if (title()) {
        <h1 class="sr-only">{{ title() }}</h1>
      }
      <ng-content />
    </div>
  `,
  styles: `
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      margin: -1px;
      padding: 0;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
      border: 0;
    }
  `,
})
export class PageFrameComponent {
  private readonly header = inject(PageHeaderService);

  readonly title = input('');
  /** Workspace pages (list beside a review panel) that need more than the common width. */
  readonly wide = input(false);

  constructor() {
    effect(() => this.header.title.set(this.title()));
    // Only clears its own title: the next page's frame may already have set its own.
    inject(DestroyRef).onDestroy(() => {
      if (this.header.title() === this.title()) this.header.title.set('');
    });
  }
}
