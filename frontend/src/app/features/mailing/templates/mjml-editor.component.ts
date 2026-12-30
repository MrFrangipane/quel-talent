import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  input,
  model,
  viewChild,
} from '@angular/core';

import { tokenizeMjml } from './mjml-tokens';

/**
 * Replaces a part of a field as if it was typed: the cursor ends up after it, and Ctrl+Z takes it
 * back. `execCommand` is deprecated, but it is the only way to keep the undo history of a field.
 */
export function replaceText(
  field: HTMLInputElement | HTMLTextAreaElement,
  start: number,
  end: number,
  text: string,
): void {
  field.focus();
  field.setSelectionRange(start, end);
  document.execCommand('insertText', false, text);
}

/**
 * A text field that colors MJML and Jinja. It is a plain textarea, so undo, selection, accents and
 * phone keyboards are the browser's own. Its text is transparent: the colored one is a layer
 * behind it, that follows its scrolling.
 */
@Component({
  selector: 'app-mjml-editor',
  template: `
    <div #colors class="colors" aria-hidden="true">
      @for (token of tokens(); track $index) {
        <span [class]="'token-' + token.kind">{{ token.text }}</span>
      }
      <!-- Gives its height to an empty last line. -->
      <br />
    </div>
    <textarea
      #field
      [value]="value()"
      (input)="value.set(field.value)"
      (scroll)="followScroll()"
      [attr.aria-label]="ariaLabel()"
      spellcheck="false"
      autocapitalize="off"
      autocomplete="off"
    ></textarea>
  `,
  styleUrl: './mjml-editor.component.scss',
})
export class MjmlEditorComponent {
  readonly value = model.required<string>();
  readonly ariaLabel = input.required<string>();

  protected readonly tokens = computed(() => tokenizeMjml(this.value()));

  private readonly colorsRef = viewChild.required<ElementRef<HTMLElement>>('colors');
  private readonly fieldRef = viewChild.required<ElementRef<HTMLTextAreaElement>>('field');

  /** The textarea, to read or move its cursor. */
  get field(): HTMLTextAreaElement {
    return this.fieldRef().nativeElement;
  }

  constructor() {
    // A new last line scrolls the textarea before the layer has it: it could not follow yet.
    afterRenderEffect(() => {
      this.tokens();
      this.followScroll();
    });
  }

  protected followScroll(): void {
    this.colorsRef().nativeElement.scrollTop = this.field.scrollTop;
  }
}
