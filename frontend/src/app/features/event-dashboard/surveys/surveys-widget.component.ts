import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ConfirmationService, MenuItem, MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { InputTextModule } from 'primeng/inputtext';
import { Menu, MenuModule } from 'primeng/menu';
import { ProgressSpinnerModule } from 'primeng/progressspinner';
import { TableModule } from 'primeng/table';
import { TextareaModule } from 'primeng/textarea';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import {
  AnswersTableResponse,
  CreateSurveyRequest,
  FileResponse,
  OccurrenceResponse,
  SurveyAnswersLockRequest,
  SurveyDefinition,
  SurveyResponse,
  SurveysClient,
  UpdateSurveyRequest,
} from '../../../core/api/api-client';
import { AuthService } from '../../../core/auth/auth.service';
import { apiErrorMessage } from '../../../core/utils/api-error';
import { downloadFile } from '../../../core/utils/files';

const DEFAULT_DEFINITION = {
  pages: [
    {
      key: 'main',
      title: 'Main Page',
      questions: [{ key: 'question_1', label: 'Your question', type: 'text', required: true }],
    },
  ],
};

@Component({
  selector: 'app-surveys-widget',
  imports: [
    FormsModule,
    ButtonModule,
    DialogModule,
    InputTextModule,
    MenuModule,
    ProgressSpinnerModule,
    TableModule,
    TextareaModule,
    TooltipModule,
  ],
  templateUrl: './surveys-widget.component.html',
})
export class SurveysWidgetComponent {
  readonly authService = inject(AuthService);
  private readonly client = inject(SurveysClient);
  private readonly messageService = inject(MessageService);
  private readonly confirmationService = inject(ConfirmationService);

  readonly occurrence = input.required<OccurrenceResponse>();
  readonly surveys = signal<SurveyResponse[]>([]);
  readonly loading = signal(false);
  readonly busySlug = signal<string | null>(null);
  readonly menuItems = signal<MenuItem[]>([]);

  // Editor
  readonly editorVisible = signal(false);
  readonly editingSlug = signal<string | null>(null);
  readonly saving = signal(false);
  readonly editorError = signal('');
  slug = '';
  title = '';
  json = '';

  // Answers
  readonly answersSurvey = signal<SurveyResponse | null>(null);
  readonly answersMode = signal<'answers' | 'missing'>('answers');
  readonly answers = signal<AnswersTableResponse | null>(null);
  readonly answersLoading = signal(false);
  readonly answersError = signal('');
  readonly answerRows = computed(() => this.answers()?.rows ?? []);

  constructor() {
    effect(() => {
      this.occurrence();
      this.load();
    });
    effect(() => {
      const survey = this.answersSurvey();
      const mode = this.answersMode();
      if (survey) this.loadAnswers(survey, mode);
    });
  }

  /** Opens the card's "⋯" menu with the secondary actions of that survey. */
  openActions(menu: Menu, event: Event, survey: SurveyResponse): void {
    const accountant = this.authService.isAccountant();
    this.menuItems.set([
      { label: 'Modifier', icon: 'pi pi-pencil', command: () => this.openEdit(survey) },
      { label: 'Copier le lien', icon: 'pi pi-copy', command: () => this.copyLink(survey) },
      {
        label: 'Télécharger CSV',
        icon: 'pi pi-download',
        visible: accountant,
        command: () => this.downloadCsv(survey),
      },
      {
        label: survey.answers_locked ? 'Déverrouiller' : 'Verrouiller',
        icon: survey.answers_locked ? 'pi pi-lock-open' : 'pi pi-lock',
        visible: accountant,
        command: () => this.setLock(survey, !survey.answers_locked),
      },
      { separator: true },
      {
        label: 'Supprimer',
        icon: 'pi pi-trash',
        styleClass: 'menu-item-danger',
        command: () => this.remove(survey),
      },
    ]);
    menu.toggle(event);
  }

  publicUrl(survey: SurveyResponse): string {
    return `${window.location.origin}/expense-report/survey/${survey.slug}`;
  }

  load(): void {
    this.loading.set(true);
    this.client.get_surveys(this.occurrence().id, true).subscribe({
      next: (surveys) => {
        this.surveys.set(surveys);
        this.loading.set(false);
      },
      error: (error) => {
        this.loading.set(false);
        this.error(error);
      },
    });
  }

  openCreate(): void {
    this.editingSlug.set(null);
    this.slug = '';
    this.title = '';
    this.json = JSON.stringify(DEFAULT_DEFINITION, null, 2);
    this.editorError.set('');
    this.editorVisible.set(true);
  }

  openEdit(survey: SurveyResponse): void {
    this.editingSlug.set(survey.slug);
    this.slug = survey.slug;
    this.title = survey.title;
    this.json = JSON.stringify(survey.definition.toJSON(), null, 2);
    this.editorError.set('');
    this.editorVisible.set(true);
  }

  formatJson(): void {
    try {
      this.json = JSON.stringify(JSON.parse(this.json), null, 2);
      this.editorError.set('');
    } catch (error) {
      this.editorError.set(error instanceof Error ? error.message : 'JSON invalide');
    }
  }

  save(): void {
    let definition: SurveyDefinition;
    try {
      definition = SurveyDefinition.fromJS(JSON.parse(this.json));
    } catch (error) {
      this.editorError.set(error instanceof Error ? error.message : 'JSON invalide');
      return;
    }
    const slug = this.editingSlug();
    const request: Observable<SurveyResponse> = slug
      ? this.client.update_survey(
          slug,
          new UpdateSurveyRequest({
            title: this.title.trim(),
            occurrence_id: this.occurrence().id,
            definition,
          }),
        )
      : this.client.create_survey(
          new CreateSurveyRequest({
            slug: this.slug.trim(),
            title: this.title.trim(),
            occurrence_id: this.occurrence().id,
            definition,
          }),
        );
    this.saving.set(true);
    this.editorError.set('');
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.editorVisible.set(false);
        this.load();
      },
      error: (error) => {
        this.saving.set(false);
        this.editorError.set(apiErrorMessage(error));
      },
    });
  }

  setLock(survey: SurveyResponse, locked: boolean): void {
    this.run(
      survey,
      this.client.set_survey_lock(
        survey.slug,
        new SurveyAnswersLockRequest({ answers_locked: locked }),
      ),
    );
  }

  remove(survey: SurveyResponse): void {
    this.confirmationService.confirm({
      header: 'Supprimer le questionnaire',
      message: `Marquer le questionnaire ${survey.slug} comme supprimé ? Il pourra être restauré.`,
      icon: 'pi pi-exclamation-triangle',
      acceptLabel: 'Supprimer',
      rejectLabel: 'Annuler',
      acceptButtonStyleClass: 'p-button-danger',
      accept: () => this.run(survey, this.client.mark_survey_deleted(survey.slug)),
    });
  }

  restore(survey: SurveyResponse): void {
    this.run(survey, this.client.restore_survey(survey.slug));
  }

  open(survey: SurveyResponse): void {
    window.open(this.publicUrl(survey), '_blank', 'noopener,noreferrer');
  }

  copyLink(survey: SurveyResponse): void {
    navigator.clipboard
      .writeText(this.publicUrl(survey))
      .then(() => this.messageService.add({ severity: 'success', summary: 'Lien copié' }));
  }

  showAnswers(survey: SurveyResponse): void {
    this.answersMode.set('answers');
    this.answersSurvey.set(survey);
  }

  downloadCsv(survey: SurveyResponse, missing = false): void {
    const request: Observable<FileResponse> = missing
      ? this.client.export_survey_missing_answers_csv(survey.slug)
      : this.client.export_survey_answers_csv(survey.slug);
    this.busySlug.set(survey.slug);
    request.subscribe({
      next: (file) => {
        this.busySlug.set(null);
        downloadFile(file, `${survey.slug}${missing ? '-manquants' : ''}.csv`);
      },
      error: (error) => {
        this.busySlug.set(null);
        this.error(error);
      },
    });
  }

  private loadAnswers(survey: SurveyResponse, mode: 'answers' | 'missing'): void {
    this.answersLoading.set(true);
    this.answersError.set('');
    const request =
      mode === 'answers'
        ? this.client.get_survey_answers(survey.slug)
        : this.client.get_survey_missing_answers(survey.slug);
    request.subscribe({
      next: (answers) => {
        this.answers.set(answers);
        this.answersLoading.set(false);
      },
      error: (error) => {
        this.answersLoading.set(false);
        this.answersError.set(apiErrorMessage(error));
      },
    });
  }

  private run(survey: SurveyResponse, request: Observable<SurveyResponse>): void {
    this.busySlug.set(survey.slug);
    request.subscribe({
      next: (updated) => {
        this.busySlug.set(null);
        this.surveys.update((items) =>
          items.map((item) => (item.slug === updated.slug ? updated : item)),
        );
      },
      error: (error) => {
        this.busySlug.set(null);
        this.error(error);
      },
    });
  }

  private error(error: unknown): void {
    this.messageService.add({ severity: 'error', summary: apiErrorMessage(error) });
  }
}
