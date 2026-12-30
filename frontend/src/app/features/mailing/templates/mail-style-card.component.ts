import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { SelectModule } from 'primeng/select';

import {
  MailFont,
  MailStyleRequest,
  MailStyleResponse,
  MailTemplatesClient,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { ColorFieldComponent } from '../../../shared/components/color-field.component';
import {
  contrast,
  isHexColor,
  MIN_TEXT_CONTRAST,
  readableOn,
  withHash,
} from '../../../core/utils/colors';

const COLORS = [
  { key: 'color', label: 'Couleur principale' },
  { key: 'background_color', label: 'Fond' },
  { key: 'text_color', label: 'Texte' },
] as const;

type Style = Pick<
  MailStyleResponse,
  'font' | 'text_size' | 'color' | 'background_color' | 'text_color'
>;

/** Configuration › Emails: the look of every email, where its template or its edition says nothing. */
@Component({
  selector: 'app-mail-style-card',
  imports: [
    FormsModule,
    ButtonModule,
    CardModule,
    ColorFieldComponent,
    LoadStateComponent,
    SelectModule,
  ],
  templateUrl: './mail-style-card.component.html',
  styles: `
    .sample-button {
      padding: 10px 25px;
      border-radius: 6px;
      line-height: 1.2;
    }
  `,
})
export class MailStyleCardComponent implements OnInit {
  private readonly client = inject(MailTemplatesClient);
  private readonly messages = inject(Messages);

  readonly fonts = Object.values(MailFont);
  readonly sizes = [12, 13, 14, 15, 16, 17, 18, 19, 20].map((value) => ({
    value,
    label: `${value} px`,
  }));
  readonly colors = COLORS;

  readonly style = signal<Style | null>(null);
  private readonly saved = signal<Style | null>(null);
  readonly state = new LoadState();
  readonly saving = signal(false);

  readonly valid = computed(() => {
    const style = this.style();
    return !!style && COLORS.every(({ key }) => isHexColor(style[key]));
  });
  readonly dirty = computed(() => JSON.stringify(this.style()) !== JSON.stringify(this.saved()));
  /** The last valid colors: one being typed does not blank the sample. */
  readonly shown = computed(() => {
    const style = this.style()!;
    const color = (key: (typeof COLORS)[number]['key']) =>
      withHash(isHexColor(style[key]) ? style[key] : this.saved()![key]);
    return {
      color: color('color'),
      background_color: color('background_color'),
      text_color: color('text_color'),
    };
  });
  readonly buttonText = computed(() => readableOn(this.shown().color));
  readonly hardToRead = computed(
    () => contrast(this.shown().text_color, this.shown().background_color) < MIN_TEXT_CONTRAST,
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.state.run(this.client.get_mail_style(), (style) => this.apply(style));
  }

  set(change: Partial<Style>): void {
    this.style.update((style) => style && { ...style, ...change });
  }

  setColor(key: (typeof COLORS)[number]['key'], value: string): void {
    this.set({ [key]: value });
  }

  save(): void {
    const style = this.style();
    if (!style || !this.valid() || this.saving()) return;
    this.messages.clear();
    this.saving.set(true);
    this.client.save_mail_style(new MailStyleRequest(style)).subscribe({
      next: (saved) => {
        this.saving.set(false);
        this.apply(saved);
        this.messages.success('Apparence enregistrée');
      },
      error: (error) => {
        this.saving.set(false);
        this.messages.error(error);
      },
    });
  }

  private apply({ font, text_size, color, background_color, text_color }: MailStyleResponse): void {
    const style = { font, text_size, color, background_color, text_color };
    this.style.set(style);
    this.saved.set(style);
  }
}
