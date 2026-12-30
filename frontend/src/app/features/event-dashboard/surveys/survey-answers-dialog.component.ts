import {
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { MultiSelectModule } from 'primeng/multiselect';
import { Table, TableModule } from 'primeng/table';

import { AnswersTableResponse, SurveyResponse, SurveysClient } from '../../../core/api/api-client';
import { downloadCsv as saveCsv } from '../../../core/utils/files';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { SearchFieldComponent } from '../../../shared/components/search-field.component';

/** Answers of a survey, and who has not answered yet. Open while `survey` is set. */
@Component({
  selector: 'app-survey-answers-dialog',
  imports: [
    SearchFieldComponent,
    DialogDirective,
    FormsModule,
    ButtonModule,
    DialogModule,
    MultiSelectModule,
    TableModule,
    LoadStateComponent,
  ],
  templateUrl: './survey-answers-dialog.component.html',
})
export class SurveyAnswersDialogComponent {
  private readonly client = inject(SurveysClient);

  readonly survey = input<SurveyResponse | null>(null);
  readonly closed = output<void>();

  readonly mode = signal<'answers' | 'missing'>('answers');
  readonly answers = signal<AnswersTableResponse | null>(null);
  readonly state = new LoadState();
  readonly table = viewChild(Table);
  readonly search = signal('');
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
      this.mode();
      if (!survey) return;
      untracked(() => {
        this.state.reset();
        this.search.set('');
        this.load();
      });
    });
  }

  /** Exports what the answers dialog shows: the selected pages' columns and the rows matching the search. */
  downloadCsv(): void {
    const survey = this.survey();
    const table = this.table();
    if (!survey || !table) return;
    const rows = (table.filteredValue as Record<string, unknown>[] | null) ?? this.rows();
    const suffix = this.mode() === 'missing' ? '-reponses-manquantes' : '-reponses';
    saveCsv(this.displayedColumns(), rows, `${survey.slug}${suffix}.csv`);
  }

  filter(search: string): void {
    this.search.set(search);
    this.table()?.filterGlobal(search, 'contains');
  }

  load(): void {
    const survey = this.survey();
    if (!survey) return;
    const request =
      this.mode() === 'answers'
        ? this.client.get_survey_answers(survey.slug)
        : this.client.get_survey_missing_answers(survey.slug);
    this.state.run(request, (answers) => this.answers.set(answers));
  }
}
