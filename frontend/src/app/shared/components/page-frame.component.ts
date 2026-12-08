import { Component, input } from '@angular/core';

/**
 * Page root: header block + content, centred with a max width (blueprint §5.6).
 * Every page shares the same width so titles and content edges line up across navigation.
 */
@Component({
  selector: 'app-page-frame',
  template: `
    <div class="flex flex-column gap-4 mx-auto" style="max-width: 80rem">
      @if (title()) {
        <div
          class="flex-wrap gap-2 align-items-center justify-content-between"
          [class]="titleOnPhone() ? 'flex' : 'hidden md:flex'"
        >
          <h1 class="text-2xl md:text-3xl font-bold m-0">{{ title() }}</h1>
          <ng-content select="[pageActions]" />
        </div>
      }
      <div><ng-content /></div>
    </div>
  `,
})
export class PageFrameComponent {
  readonly title = input('');
  /** False on pages whose context bar already says where you are (title from tablet up). */
  readonly titleOnPhone = input(true);
}
