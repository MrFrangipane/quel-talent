import { Component, effect, ElementRef, input, model, viewChild } from '@angular/core';
import { ButtonModule } from 'primeng/button';

import { elementToMarks, marksToHtml } from './rich-text';

/** A text with bold and italic, shown as it will look: whoever writes it never sees the marks. */
@Component({
  selector: 'app-rich-text-field',
  imports: [ButtonModule],
  template: `
    <div class="flex gap-1 mb-1">
      <!-- mousedown would take the focus, and the selection with it -->
      <p-button
        label="G"
        ariaLabel="Gras"
        size="small"
        severity="secondary"
        [outlined]="true"
        styleClass="font-bold py-1 px-3"
        (mousedown)="$event.preventDefault()"
        (onClick)="format('bold')"
      />
      <p-button
        label="I"
        ariaLabel="Italique"
        size="small"
        severity="secondary"
        [outlined]="true"
        styleClass="font-italic py-1 px-3"
        (mousedown)="$event.preventDefault()"
        (onClick)="format('italic')"
      />
    </div>
    <div
      #editor
      class="editor"
      contenteditable="true"
      role="textbox"
      aria-multiline="true"
      [attr.aria-label]="label()"
      (input)="changed()"
      (paste)="paste($event)"
      (drop)="$event.preventDefault()"
    ></div>
  `,
  styles: `
    :host {
      display: block;
    }
    .editor {
      min-height: 6rem;
      max-height: 20rem;
      padding: 0.5rem 0.75rem;
      overflow-y: auto;
      line-height: 1.5;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: var(--p-inputtext-background);
      border: 1px solid var(--p-inputtext-border-color);
      border-radius: var(--p-inputtext-border-radius);
    }
    .editor:focus {
      border-color: var(--p-inputtext-focus-border-color);
      outline: none;
    }
  `,
})
export class RichTextFieldComponent {
  readonly label = input.required<string>();
  /** The text with its marks. */
  readonly value = model.required<string>();

  private readonly editor = viewChild.required<ElementRef<HTMLElement>>('editor');
  /** What the editor shows: writing it again would move the cursor. */
  private shown: string | null = null;

  constructor() {
    effect(() => {
      const value = this.value();
      if (value === this.shown) return;
      this.shown = value;
      this.editor().nativeElement.innerHTML = marksToHtml(value);
    });
  }

  // execCommand is deprecated but has no replacement, and every browser keeps it for this use.
  format(command: 'bold' | 'italic'): void {
    this.editor().nativeElement.focus();
    document.execCommand(command);
    this.changed();
  }

  changed(): void {
    this.shown = elementToMarks(this.editor().nativeElement);
    this.value.set(this.shown);
  }

  /** Without the colors and fonts of where it was copied from. */
  paste(event: ClipboardEvent): void {
    event.preventDefault();
    document.execCommand('insertText', false, event.clipboardData?.getData('text/plain') ?? '');
  }
}
