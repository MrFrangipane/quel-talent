import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { ConfirmationService, MenuItem } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { Menu, MenuModule } from 'primeng/menu';
import { TooltipModule } from 'primeng/tooltip';
import { Observable } from 'rxjs';

import {
  FileResponse,
  EditionResponse,
  SurveyAnswersLockRequest,
  SurveyResponse,
  SurveysClient,
  Permission,
} from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { AuthService } from '../../../core/auth/auth.service';
import { confirmDelete } from '../../../core/utils/confirm';
import { downloadFile } from '../../../core/utils/files';
import { LoadState } from '../../../core/utils/load-state';
import { LoadStateComponent } from '../../../shared/components/load-state.component';
import { SurveyAnswersDialogComponent } from './survey-answers-dialog.component';
import { SurveyEditorDialogComponent } from './survey-editor-dialog.component';

@Component({
  selector: 'app-surveys-widget',
  imports: [
    ButtonModule,
    MenuModule,
    TooltipModule,
    LoadStateComponent,
    SurveyAnswersDialogComponent,
    SurveyEditorDialogComponent,
  ],
  templateUrl: './surveys-widget.component.html',
})
export class SurveysWidgetComponent {
  readonly authService = inject(AuthService);
  readonly Permission = Permission;
  private readonly client = inject(SurveysClient);
  private readonly messages = inject(Messages);
  private readonly confirmationService = inject(ConfirmationService);

  readonly edition = input.required<EditionResponse>();
  private readonly editionId = computed(() => this.edition().id);
  readonly surveys = signal<SurveyResponse[]>([]);
  readonly state = new LoadState();
  readonly busySlug = signal<string | null>(null);
  readonly menuItems = signal<MenuItem[]>([]);

  /** The survey open in the editor (null: a new one). */
  readonly editedSurvey = signal<SurveyResponse | null>(null);
  readonly editorVisible = signal(false);
  readonly answersSurvey = signal<SurveyResponse | null>(null);

  constructor() {
    // Keyed on the id: the edition object is replaced when the reference data reloads.
    effect(() => {
      this.editionId();
      untracked(() => {
        this.state.reset();
        this.load();
      });
    });
  }

  /** Opens the card's "⋯" menu with the secondary actions of that survey. */
  openActions(menu: Menu, event: Event, survey: SurveyResponse): void {
    const managesAnswers = this.authService.can(Permission.Manage_survey_answers);
    this.menuItems.set([
      { label: 'Modifier', icon: 'pi pi-pencil', command: () => this.openEdit(survey) },
      { label: 'Copier le lien', icon: 'pi pi-copy', command: () => this.copyLink(survey) },
      {
        label: 'Télécharger (.csv)',
        icon: 'pi pi-download',
        visible: managesAnswers,
        command: () => this.downloadCsv(survey),
      },
      {
        label: survey.answers_locked ? 'Déverrouiller' : 'Verrouiller',
        icon: survey.answers_locked ? 'pi pi-lock-open' : 'pi pi-lock',
        visible: managesAnswers,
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
    this.state.run(this.client.get_surveys(this.editionId(), true), (surveys) =>
      this.surveys.set(surveys),
    );
  }

  openCreate(): void {
    this.editedSurvey.set(null);
    this.editorVisible.set(true);
  }

  openEdit(survey: SurveyResponse): void {
    this.editedSurvey.set(survey);
    this.editorVisible.set(true);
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
    confirmDelete(this.confirmationService, {
      header: 'Supprimer le questionnaire',
      message: `Supprimer le questionnaire ${survey.slug} ? Il pourra être restauré.`,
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
    this.messages.copy(this.publicUrl(survey), 'Lien copié');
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
        this.messages.error(error);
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
        this.messages.error(error);
      },
    });
  }
}
