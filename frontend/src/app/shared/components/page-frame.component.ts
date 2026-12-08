import { Component, input } from '@angular/core';

/** Page root: header block + content, centred with a max width (blueprint §5.6). */
@Component({
  selector: 'app-page-frame',
  template: `
    <div class="flex flex-column gap-4 mx-auto" [style.max-width]="maxWidth()">
      @if (title()) {
        <div class="flex flex-wrap gap-2 align-items-center justify-content-between">
          <h1 class="text-3xl font-bold m-0">{{ title() }}</h1>
          <ng-content select="[pageActions]" />
        </div>
      }
      <div><ng-content /></div>
    </div>
  `,
})
export class PageFrameComponent {
  readonly title = input('');
  readonly maxWidth = input('56rem');
}
