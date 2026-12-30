import { Component, input, output } from '@angular/core';
import { TooltipModule } from 'primeng/tooltip';

import { TextSize } from '../../core/api/api-client';
import { COLORS, TEXT_SIZES } from './moodboard-model';

/** Over the canvas: the color of the selected rectangles, the size of the selected texts. */
@Component({
  selector: 'app-moodboard-tools',
  imports: [TooltipModule],
  host: { role: 'group', 'aria-label': 'Modifier la sélection' },
  template: `
    @if (hasRectangles()) {
      @for (choice of colors; track choice.value) {
        <button
          type="button"
          class="tool color"
          [style.--color]="choice.value"
          [class.tool--chosen]="color() === choice.value"
          [attr.aria-label]="'Couleur : ' + choice.label"
          [attr.aria-pressed]="color() === choice.value"
          [pTooltip]="choice.label"
          tooltipPosition="right"
          (click)="colorChosen.emit(choice.value)"
        ></button>
      }
    }
    @if (hasTexts()) {
      @for (choice of textSizes; track choice.value) {
        <button
          type="button"
          class="tool"
          [class.tool--apart]="$first && hasRectangles()"
          [class.tool--chosen]="textSize() === choice.value"
          [style.font-size.rem]="choice.sign"
          [attr.aria-label]="'Taille du texte : ' + choice.label"
          [attr.aria-pressed]="textSize() === choice.value"
          [pTooltip]="choice.label"
          tooltipPosition="right"
          (click)="textSizeChosen.emit(choice.value)"
        >
          A
        </button>
      }
    }
    @if (canEditText()) {
      <button
        type="button"
        class="tool"
        aria-label="Modifier le texte"
        pTooltip="Modifier"
        tooltipPosition="right"
        (click)="editText.emit()"
      >
        <i class="pi pi-pencil"></i>
      </button>
    }
  `,
  styleUrl: './moodboard-tools.component.scss',
})
export class MoodboardToolsComponent {
  readonly hasRectangles = input.required<boolean>();
  /** The one they share; null when they differ. */
  readonly color = input.required<string | null>();
  readonly hasTexts = input.required<boolean>();
  /** The one they share; null when they differ. */
  readonly textSize = input.required<TextSize | null>();
  /** One text at a time. */
  readonly canEditText = input.required<boolean>();

  readonly colorChosen = output<string>();
  readonly textSizeChosen = output<TextSize>();
  readonly editText = output<void>();

  protected readonly colors = COLORS;
  protected readonly textSizes = TEXT_SIZES;
}
