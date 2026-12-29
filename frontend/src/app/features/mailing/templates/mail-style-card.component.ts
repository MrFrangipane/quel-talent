import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { SelectModule } from 'primeng/select';

import {
  MailFont,
  MailStyleRequest,
  MailStyleResponse,
  MailTemplatesClient,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { ColorFieldComponent } from '../../content/color-field.component';
import {
  contrast,
  isHexColor,
  MIN_TEXT_CONTRAST,
  readableOn,
  withHash,
} from '../../content/content-model';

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
  imports: [FormsModule, ButtonModule, CardModule, ColorFieldComponent, SelectModule],
  template: `
    <p-card header="Apparence des emails">
      <p class="mt-0 mb-3 text-sm text-color-secondary">
        Pour tous les emails à venir. Les couleurs d'une édition (Contenu) et les styles écrits dans
        un modèle passent avant.
      </p>
      @if (style(); as style) {
        <form class="grid" (ngSubmit)="save()">
          <div class="col-12 lg:col-7 flex flex-column gap-3">
            <div class="flex flex-wrap gap-3">
              <div class="flex flex-column gap-1">
                <label for="mail-font" class="text-sm font-semibold">Police</label>
                <p-select
                  inputId="mail-font"
                  name="font"
                  [options]="fonts"
                  [ngModel]="style.font"
                  (ngModelChange)="set({ font: $event })"
                  appendTo="body"
                  [style]="{ width: '14rem' }"
                >
                  <ng-template #item let-font>
                    <span [style.font-family]="font">{{ font }}</span>
                  </ng-template>
                </p-select>
              </div>
              <div class="flex flex-column gap-1">
                <label for="mail-text-size" class="text-sm font-semibold">Taille du texte</label>
                <p-select
                  inputId="mail-text-size"
                  name="text_size"
                  [options]="sizes"
                  optionLabel="label"
                  optionValue="value"
                  [ngModel]="style.text_size"
                  (ngModelChange)="set({ text_size: $event })"
                  appendTo="body"
                />
              </div>
            </div>
            <div class="flex flex-wrap gap-3">
              @for (color of colors; track color.key) {
                <div class="flex flex-column gap-1">
                  <span class="text-sm font-semibold">{{ color.label }}</span>
                  <app-color-field
                    [label]="color.label"
                    [required]="true"
                    placeholder="#rrggbb"
                    [value]="style[color.key]"
                    (valueChange)="setColor(color.key, $event)"
                  />
                </div>
              }
            </div>
            @if (!valid()) {
              <small class="text-red-500">
                Une couleur s'écrit #rrggbb, par exemple #fcda25.
              </small>
            } @else if (hardToRead()) {
              <small class="text-orange-600">
                Ce texte sera difficile à lire sur ce fond : choisissez des couleurs plus
                contrastées.
              </small>
            }
            <div>
              <p-button
                type="submit"
                label="Enregistrer"
                icon="pi pi-save"
                size="small"
                [disabled]="!valid() || !dirty()"
                [loading]="saving()"
              />
            </div>
          </div>
          <div class="col-12 lg:col-5">
            <div
              class="border-1 surface-border border-round p-4"
              aria-label="Exemple"
              [style.font-family]="style.font"
              [style.font-size.px]="style.text_size"
              [style.line-height]="1.5"
              [style.color]="shown().text_color"
              [style.background-color]="shown().background_color"
            >
              Bonjour Alice,<br />La billetterie est ouverte.
              <div class="text-center mt-3">
                <span
                  class="inline-block font-bold sample-button"
                  [style.background-color]="shown().color"
                  [style.color]="buttonText()"
                  >Prendre mon billet</span
                >
              </div>
            </div>
          </div>
        </form>
      }
    </p-card>
  `,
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
  private readonly messageService = inject(MessageService);

  readonly fonts = Object.values(MailFont);
  readonly sizes = [12, 13, 14, 15, 16, 17, 18, 19, 20].map((value) => ({
    value,
    label: `${value} px`,
  }));
  readonly colors = COLORS;

  readonly style = signal<Style | null>(null);
  private readonly saved = signal<Style | null>(null);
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
    this.client.get_mail_style().subscribe({
      next: (style) => this.apply(style),
      error: (error) => this.error(error),
    });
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
    this.saving.set(true);
    this.client.save_mail_style(new MailStyleRequest(style)).subscribe({
      next: (saved) => {
        this.saving.set(false);
        this.apply(saved);
        this.messageService.add({ severity: 'success', summary: 'Apparence enregistrée' });
      },
      error: (error) => {
        this.saving.set(false);
        this.error(error);
      },
    });
  }

  private apply({ font, text_size, color, background_color, text_color }: MailStyleResponse): void {
    const style = { font, text_size, color, background_color, text_color };
    this.style.set(style);
    this.saved.set(style);
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
