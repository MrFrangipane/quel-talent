import { Component, effect, inject, input, model, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { TextareaModule } from 'primeng/textarea';
import { Observable } from 'rxjs';

import {
  CreateSurveyRequest,
  SurveyDefinition,
  SurveyResponse,
  SurveysClient,
  UpdateSurveyRequest,
} from '../../../core/api/api-client';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { DialogDirective } from '../../../shared/directives/dialog.directive';
import { DialogFooterComponent } from '../../../shared/components/dialog-footer.component';
import { FormSnapshot } from '../../../core/utils/form-snapshot';

const DEFAULT_DEFINITION = {
  pages: [
    {
      key: 'main',
      title: 'Main Page',
      questions: [{ key: 'question_1', label: 'Your question', type: 'text', required: true }],
    },
  ],
};

/** Creates a survey, or edits one: its slug, title and definition, written in JSON. */
@Component({
  selector: 'app-survey-editor-dialog',
  imports: [
    DialogFooterComponent,
    DialogDirective,
    FormsModule,
    ButtonModule,
    DialogModule,
    InputTextModule,
    TextareaModule,
  ],
  templateUrl: './survey-editor-dialog.component.html',
})
export class SurveyEditorDialogComponent {
  private readonly client = inject(SurveysClient);

  readonly editionId = input.required<number>();
  /** The survey to edit; null for a new one. */
  readonly survey = input<SurveyResponse | null>(null);
  readonly visible = model(false);
  readonly saved = output<void>();

  readonly saving = signal(false);
  readonly error = signal('');
  slug = '';
  title = '';
  json = '';

  readonly snapshot = new FormSnapshot(() => [this.slug, this.title, this.json]);

  constructor() {
    // Each opening starts from the survey as saved.
    effect(() => {
      if (!this.visible()) return;
      const survey = this.survey();
      this.slug = survey?.slug ?? '';
      this.title = survey?.title ?? '';
      this.json = JSON.stringify(survey?.definition.toJSON() ?? DEFAULT_DEFINITION, null, 2);
      this.snapshot.take();
      this.error.set('');
    });
  }

  formatJson(): void {
    try {
      this.json = JSON.stringify(JSON.parse(this.json), null, 2);
      this.error.set('');
    } catch (error) {
      this.error.set(error instanceof Error ? error.message : 'JSON invalide');
    }
  }

  save(): void {
    let definition: SurveyDefinition;
    try {
      definition = SurveyDefinition.fromJS(JSON.parse(this.json));
    } catch (error) {
      this.error.set(error instanceof Error ? error.message : 'JSON invalide');
      return;
    }
    const slug = this.survey()?.slug;
    const request: Observable<SurveyResponse> = slug
      ? this.client.update_survey(
          slug,
          new UpdateSurveyRequest({
            title: this.title.trim(),
            edition_id: this.editionId(),
            definition,
          }),
        )
      : this.client.create_survey(
          new CreateSurveyRequest({
            slug: this.slug.trim(),
            title: this.title.trim(),
            edition_id: this.editionId(),
            definition,
          }),
        );
    this.saving.set(true);
    this.error.set('');
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.visible.set(false);
        this.saved.emit();
      },
      error: (error) => {
        this.saving.set(false);
        this.error.set(apiErrorMessage(error));
      },
    });
  }
}
