import { Component, computed, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CheckboxModule } from 'primeng/checkbox';
import { InputTextModule } from 'primeng/inputtext';
import { RadioButtonModule } from 'primeng/radiobutton';
import { SelectModule } from 'primeng/select';
import { TextareaModule } from 'primeng/textarea';

import { SurveyQuestion, SurveyQuestionOption } from '../../../../core/api/api-client';
import { NoTouchAutofocusDirective } from '../../../../shared/directives/no-touch-autofocus.directive';
import { HelpButtonComponent } from './help-button.component';
import { RankAnswerComponent } from './rank-answer.component';

/** One survey question; emits the new answer and tooltip requests. */
@Component({
  selector: 'app-survey-question',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    CheckboxModule,
    InputTextModule,
    RadioButtonModule,
    SelectModule,
    TextareaModule,
    HelpButtonComponent,
    RankAnswerComponent,
  ],
  templateUrl: './survey-question.component.html',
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

  toggle(value: string, checked: boolean): void {
    const current = this.selected().filter((item) => item !== value);
    this.answerChange.emit(checked ? [...current, value] : current);
  }
}
