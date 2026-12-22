import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { MultiSelectModule } from 'primeng/multiselect';
import { Table, TableModule } from 'primeng/table';

import { AnswersTableResponse, SurveyResponse, SurveysClient } from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadCsv as saveCsv } from '../../../core/utils/files';
import { BackClosesDialogDirective } from '../../../shared/directives/back-closes-dialog.directive';
import { NoTouchAutofocusDirective } from '../../../shared/directives/no-touch-autofocus.directive';

/** Answers of a survey, and who has not answered yet. Open while `survey` is set. */
@Component({
  selector: 'app-survey-answers-dialog',
  imports: [
    BackClosesDialogDirective,
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    DialogModule,
    InputTextModule,
    MultiSelectModule,
    TableModule,
  ],
  templateUrl: './survey-answers-dialog.component.html',
})
export class SurveyAnswersDialogComponent {
  private readonly client = inject(SurveysClient);

  readonly survey = input<SurveyResponse | null>(null);
  readonly closed = output<void>();

  readonly mode = signal<'answers' | 'missing'>('answers');
  readonly answers = signal<AnswersTableResponse | null>(null);
  readonly loading = signal(false);
  readonly error = signal('');
  readonly rows = computed(() => this.answers()?.rows ?? []);
  /** Pages of the survey being viewed, to pick which question columns to show. */
  readonly pageOptions = computed(() =>
    (this.survey()?.definition.pages ?? []).map((page, index) => ({
      label: page.title || `Page ${index + 1}`,
      value: page.key,
    })),
  );
  readonly selectedPageKeys = signal<string[]>([]);
  /** Identity and timestamp columns always; question columns only for the selected pages. */
  readonly displayedColumns = computed(() => {
    const columns = this.answers()?.columns ?? [];
    const pages = this.survey()?.definition.pages ?? [];
    if (this.mode() !== 'answers' || pages.length < 2) return columns;
    const selected = new Set(this.selectedPageKeys());
    const hidden = new Set(
      pages
        .filter((page) => !selected.has(page.key))
        .flatMap((page) => (page.questions ?? []).map((question) => question.key)),
    );
    return columns.filter((column) => !hidden.has(column));
  });

  constructor() {
    // Opening a survey shows its answers, every page included.
    effect(() => {
      const survey = this.survey();
      if (!survey) return;
      this.mode.set('answers');
      this.selectedPageKeys.set(survey.definition.pages.map((page) => page.key));
    });
    effect(() => {
      const survey = this.survey();
      const mode = this.mode();
      if (survey) this.loadAnswers(survey, mode);
    });
  }

  /** Exports what the answers dialog shows: the selected pages' columns and the rows matching the search. */
  downloadCsv(table: Table): void {
    const survey = this.survey();
    if (!survey) return;
    const rows = (table.filteredValue as Record<string, unknown>[] | null) ?? this.rows();
    const suffix = this.mode() === 'missing' ? '-reponses-manquantes' : '-reponses';
    saveCsv(this.displayedColumns(), rows, `${survey.slug}${suffix}.csv`);
  }

  private loadAnswers(survey: SurveyResponse, mode: 'answers' | 'missing'): void {
    this.loading.set(true);
    this.error.set('');
    const request =
      mode === 'answers'
        ? this.client.get_survey_answers(survey.slug)
        : this.client.get_survey_missing_answers(survey.slug);
    request.subscribe({
      next: (answers) => {
        this.answers.set(answers);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }
}
