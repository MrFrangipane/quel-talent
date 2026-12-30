import { Component, computed, input, output } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { TooltipModule } from 'primeng/tooltip';

import { SurveyQuestionOption } from '../../../../core/api/api-client';
import { HelpButtonComponent } from './help-button.component';

/** Answer to a rank question: every option, moved up and down with the arrows. */
@Component({
  selector: 'app-rank-answer',
  imports: [TooltipModule, ButtonModule, HelpButtonComponent],
  host: { class: 'block' },
  template: `
    <div class="flex flex-column gap-1">
      @for (
        option of ranked();
        track option.value;
        let index = $index, first = $first, last = $last
      ) {
        <div class="flex align-items-center gap-2 p-2 border-1 surface-border border-round">
          <span class="font-bold text-primary" style="width: 1.5rem">{{ index + 1 }}</span>
          <span class="flex-grow-1">{{ option.label }}</span>
          @if (option.tooltip) {
            <app-help-button (help)="tooltip.emit(option.tooltip)" />
          }
          <p-button
            type="button"
            icon="pi pi-arrow-up"
            pTooltip="Monter"
            tooltipPosition="top"
            [ariaLabel]="'Monter ' + option.label"
            severity="secondary"
            size="small"
            [text]="true"
            [rounded]="true"
            [disabled]="first || disabled()"
            (onClick)="move(index, -1)"
          />
          <p-button
            type="button"
            icon="pi pi-arrow-down"
            pTooltip="Descendre"
            tooltipPosition="top"
            [ariaLabel]="'Descendre ' + option.label"
            severity="secondary"
            size="small"
            [text]="true"
            [rounded]="true"
            [disabled]="last || disabled()"
            (onClick)="move(index, 1)"
          />
        </div>
      }
    </div>
  `,
})
export class RankAnswerComponent {
  readonly options = input.required<SurveyQuestionOption[]>();
  /** Option values in the respondent's order. */
  readonly order = input.required<string[]>();
  readonly disabled = input(false);
  readonly orderChange = output<string[]>();
  readonly tooltip = output<string>();

  /** Options in the respondent's order; unranked options are appended in definition order. */
  readonly ranked = computed<SurveyQuestionOption[]>(() => {
    const order = this.order();
    const options = this.options();
    const known = order
      .map((value) => options.find((option) => option.value === value))
      .filter((option): option is SurveyQuestionOption => !!option);
    return [...known, ...options.filter((option) => !order.includes(option.value))];
  });

  move(index: number, offset: number): void {
    const values = this.ranked().map((option) => option.value);
    const [item] = values.splice(index, 1);
    values.splice(index + offset, 0, item);
    this.orderChange.emit(values);
  }
}
