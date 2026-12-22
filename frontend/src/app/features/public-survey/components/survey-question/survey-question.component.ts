import { Component, computed, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { CheckboxModule } from 'primeng/checkbox';
import { InputTextModule } from 'primeng/inputtext';
import { RadioButtonModule } from 'primeng/radiobutton';
import { SelectModule } from 'primeng/select';
import { TextareaModule } from 'primeng/textarea';

import { SurveyQuestion, SurveyQuestionOption } from '../../../../core/api/api-client';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';

/** One survey question; emits the new answer and tooltip requests. */
@Component({
  selector: 'app-survey-question',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    CheckboxModule,
    InputTextModule,
    RadioButtonModule,
    SelectModule,
    TextareaModule,
  ],
  template: `
    @let q = question();
    <div class="flex flex-column gap-2">
      <label [for]="q.key" class="flex align-items-start gap-2">
        <span>
          <strong
            >{{ firstLine() }}
            @if (q.required) {
              <span class="text-red-500"> *</span>
            }
          </strong>
          @if (otherLines()) {
            <br /><span class="white-space-pre-line">{{ otherLines() }}</span>
          }
        </span>
        @if (q.tooltip) {
          <p-button
            type="button"
            icon="pi pi-question"
            severity="info"
            size="small"
            [rounded]="true"
            [outlined]="true"
            ariaLabel="Afficher l'information"
            (onClick)="tooltip.emit(q.tooltip)"
          />
        }
      </label>

      @switch (q.type) {
        @case ('text') {
          <input
            pInputText
            [id]="q.key"
            class="w-full"
            [placeholder]="q.placeholder ?? ''"
            [disabled]="disabled()"
            [ngModel]="answer()"
            (ngModelChange)="answerChange.emit($event)"
          />
        }
        @case ('textarea') {
          <textarea
            pTextarea
            [id]="q.key"
            rows="4"
            class="w-full"
            [placeholder]="q.placeholder ?? ''"
            [disabled]="disabled()"
            [ngModel]="answer()"
            (ngModelChange)="answerChange.emit($event)"
          ></textarea>
        }
        @case ('select') {
          <p-select
            [inputId]="q.key"
            [options]="options()"
            optionLabel="label"
            optionValue="value"
            [placeholder]="q.placeholder ?? 'Choisir une réponse'"
            [disabled]="disabled()"
            appendTo="body"
            [fluid]="true"
            [ngModel]="answer()"
            (ngModelChange)="answerChange.emit($event)"
          />
        }
        @case ('radio') {
          @for (option of options(); track option.value) {
            <div class="flex align-items-center gap-2">
              <p-radiobutton
                [name]="q.key"
                [inputId]="q.key + '-' + option.value"
                [value]="option.value"
                [disabled]="disabled()"
                [ngModel]="answer()"
                (ngModelChange)="answerChange.emit($event)"
              />
              <label [for]="q.key + '-' + option.value" class="cursor-pointer">{{
                option.label
              }}</label>
              @if (option.tooltip) {
                <p-button
                  type="button"
                  icon="pi pi-question"
                  severity="info"
                  size="small"
                  [rounded]="true"
                  [outlined]="true"
                  (onClick)="tooltip.emit(option.tooltip)"
                />
              }
            </div>
          }
        }
        @case ('checkboxes') {
          @for (option of options(); track option.value) {
            <div class="flex align-items-center gap-2">
              <p-checkbox
                [inputId]="q.key + '-' + option.value"
                [binary]="true"
                [disabled]="disabled()"
                [ngModel]="selected().includes(option.value)"
                (ngModelChange)="toggle(option.value, $event)"
              />
              <label [for]="q.key + '-' + option.value" class="cursor-pointer">{{
                option.label
              }}</label>
              @if (option.tooltip) {
                <p-button
                  type="button"
                  icon="pi pi-question"
                  severity="info"
                  size="small"
                  [rounded]="true"
                  [outlined]="true"
                  (onClick)="tooltip.emit(option.tooltip)"
                />
              }
            </div>
          }
        }
        @case ('boolean') {
          <div class="flex align-items-center gap-2">
            <p-checkbox
              [inputId]="q.key"
              [binary]="true"
              [disabled]="disabled()"
              [ngModel]="answer() === true"
              (ngModelChange)="answerChange.emit($event)"
            />
            <label [for]="q.key" class="cursor-pointer">Oui</label>
          </div>
        }
        @case ('rank') {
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
                  <p-button
                    type="button"
                    icon="pi pi-question"
                    severity="info"
                    size="small"
                    [rounded]="true"
                    [outlined]="true"
                    (onClick)="tooltip.emit(option.tooltip)"
                  />
                }
                <p-button
                  type="button"
                  icon="pi pi-arrow-up"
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
        }
      }
    </div>
  `,
})
export class SurveyQuestionComponent {
  readonly question = input.required<SurveyQuestion>();
  readonly answer = input<unknown>();
  readonly disabled = input(false);
  readonly answerChange = output<unknown>();
  readonly tooltip = output<string>();

  readonly options = computed<SurveyQuestionOption[]>(() => this.question().options ?? []);
  readonly firstLine = computed(() => this.question().label.split(/\r?\n/)[0] ?? '');
  readonly otherLines = computed(() => this.question().label.split(/\r?\n/).slice(1).join('\n'));
  readonly selected = computed<string[]>(() =>
    Array.isArray(this.answer()) ? (this.answer() as string[]) : [],
  );

  /** Options in the respondent's order; unranked options are appended in definition order. */
  readonly ranked = computed<SurveyQuestionOption[]>(() => {
    const order = this.selected();
    const options = this.options();
    const known = order
      .map((value) => options.find((option) => option.value === value))
      .filter((option): option is SurveyQuestionOption => !!option);
    return [...known, ...options.filter((option) => !order.includes(option.value))];
  });

  toggle(value: string, checked: boolean): void {
    const current = this.selected().filter((item) => item !== value);
    this.answerChange.emit(checked ? [...current, value] : current);
  }

  move(index: number, offset: number): void {
    const values = this.ranked().map((option) => option.value);
    const [item] = values.splice(index, 1);
    values.splice(index + offset, 0, item);
    this.answerChange.emit(values);
  }
}
