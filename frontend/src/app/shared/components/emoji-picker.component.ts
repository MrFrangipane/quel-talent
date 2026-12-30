import { Component, computed, ElementRef, input, model, signal, viewChild } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { Popover, PopoverModule } from 'primeng/popover';

/**
 * Picks one emoji: a few suggestions, then all of them, with a search in French. The library and its data are
 * loaded on the first opening, from this server.
 */
@Component({
  selector: 'app-emoji-picker',
  imports: [ButtonModule, PopoverModule],
  template: `
    <div class="flex align-items-center gap-2">
      <button
        pButton
        type="button"
        severity="secondary"
        [outlined]="true"
        [id]="inputId()"
        [attr.aria-label]="ariaLabel()"
        aria-haspopup="dialog"
        (click)="popover.toggle($event)"
      >
        @if (emoji()) {
          <span class="text-2xl line-height-1">{{ emoji() }}</span>
        }
        <span>{{ emoji() ? 'Changer' : 'Choisir' }}</span>
      </button>
      @if (optional() && emoji()) {
        <p-button
          label="Retirer"
          severity="secondary"
          [text]="true"
          ariaLabel="Retirer l'emoji"
          (onClick)="emoji.set('')"
        />
      }
    </div>
    <p-popover #popover appendTo="body" ariaLabel="Choisir un emoji" (onShow)="load()">
      <div class="panel">
        <div class="suggestions" role="group" aria-label="Suggestions">
          @for (suggestion of suggestions(); track suggestion) {
            <button
              type="button"
              class="suggestion"
              [attr.aria-pressed]="suggestion === emoji()"
              (click)="pick(suggestion)"
            >
              {{ suggestion }}
            </button>
          }
        </div>
        @if (failed()) {
          <p class="empty-message">Impossible de charger les autres emojis.</p>
        }
        <div #host class="all"></div>
      </div>
    </p-popover>
  `,
  styleUrl: './emoji-picker.component.scss',
})
export class EmojiPickerComponent {
  readonly emoji = model.required<string>();
  /** For the `<label>` of the field. */
  readonly inputId = input.required<string>();
  readonly suggestions = input<string[]>([]);
  /** Lets the emoji be taken away. */
  readonly optional = input(false);

  readonly ariaLabel = computed(() => `Emoji : ${this.emoji() || 'aucun'}`);
  readonly failed = signal(false);

  private readonly popover = viewChild.required(Popover);
  private readonly host = viewChild<ElementRef<HTMLElement>>('host');

  /** The popover's content is made again each time it opens. */
  async load(): Promise<void> {
    this.failed.set(false);
    try {
      const [{ Picker }, { default: i18n }] = await Promise.all([
        import('emoji-picker-element'),
        import('emoji-picker-element/i18n/fr'),
      ]);
      const host = this.host()?.nativeElement;
      if (!host || host.childElementCount) return; // closed meanwhile
      const picker = new Picker({ locale: 'fr', dataSource: '/emojis/data.json', i18n });
      picker.classList.add('light');
      picker.addEventListener('emoji-click', ({ detail }) => {
        if (detail.unicode) this.pick(detail.unicode);
      });
      host.append(picker);
    } catch {
      this.failed.set(true);
    }
  }

  pick(emoji: string): void {
    this.emoji.set(emoji);
    this.popover().hide();
  }
}
