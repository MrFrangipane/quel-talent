import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MessageService } from 'primeng/api';
import { ButtonModule } from 'primeng/button';
import { CardModule } from 'primeng/card';
import { DialogModule } from 'primeng/dialog';
import { DividerModule } from 'primeng/divider';
import { ImageModule } from 'primeng/image';
import { InputTextModule } from 'primeng/inputtext';
import { MessageModule } from 'primeng/message';
import { ProgressBarModule } from 'primeng/progressbar';
import { RadioButtonModule } from 'primeng/radiobutton';
import { ToastModule } from 'primeng/toast';

import {
  AttendeeAnswersRequest,
  OrderLookupRequest,
  PublicSurveyResponse,
  PublicSurveysClient,
  SaveAnswersRequest,
  SurveyAttendeeChoice,
  SurveyPage,
  SurveyQuestion,
  SurveyQuestionType,
} from '../../core/api/api-client';
import { apiErrorMessage } from '../../core/utils/api-error';
import { SurveyQuestionComponent } from './components/survey-question/survey-question.component';
import { allQuestions, Answers, isAnswered, isConditionMet } from './survey-visibility';
import { NoTouchAutofocusDirective } from '../../shared/directives/no-touch-autofocus.directive';

type Step = 'order' | 'attendee' | 'answers' | 'done';

interface SessionState {
  step: Step;
  orderId: string;
  attendeeId: string | null;
  pageIndex: number;
}

/** Anonymous survey page: HelloAsso order number → attendee → answers (multi-page). */
@Component({
  selector: 'app-public-survey',
  imports: [
    NoTouchAutofocusDirective,
    FormsModule,
    ButtonModule,
    CardModule,
    DialogModule,
    DividerModule,
    ImageModule,
    InputTextModule,
    MessageModule,
    ProgressBarModule,
    RadioButtonModule,
    ToastModule,
    SurveyQuestionComponent,
  ],
  providers: [MessageService],
  templateUrl: './public-survey.component.html',
  styles: `
    .public-survey-page {
      display: flex;
      justify-content: center;
      padding: 1rem;
      min-height: 100vh;
      box-sizing: border-box;
    }
  `,
})
export class PublicSurveyComponent implements OnInit {
  private readonly client = inject(PublicSurveysClient);
  private readonly messageService = inject(MessageService);

  /** Route parameter (component input binding). */
  readonly slug = input.required<string>();

  readonly survey = signal<PublicSurveyResponse | null>(null);
  readonly loading = signal(true);
  readonly loadError = signal('');
  readonly step = signal<Step>('order');
  readonly attendees = signal<SurveyAttendeeChoice[]>([]);
  readonly answers = signal<Answers>({});
  readonly pageIndex = signal(0);
  readonly saving = signal(false);
  readonly previousAnswersLoaded = signal(false);
  readonly tooltipText = signal<string | null>(null);
  orderId = '';
  attendeeId: string | null = null;

  readonly locked = computed(() => this.survey()?.answers_locked ?? false);
  readonly visiblePages = computed<SurveyPage[]>(() => {
    const survey = this.survey();
    if (!survey) return [];
    return survey.definition.pages.filter((page) =>
      isConditionMet(survey.definition, page.visible_if, this.answers()),
    );
  });
  readonly currentPage = computed(() => this.visiblePages()[this.pageIndex()] ?? null);
  readonly isFirstPage = computed(() => this.pageIndex() === 0);
  readonly isLastPage = computed(() => this.pageIndex() >= this.visiblePages().length - 1);
  readonly selectedAttendee = computed(() =>
    this.attendees().find((item) => item.attendee_id === this.attendeeId),
  );

  ngOnInit(): void {
    this.client.get_public_survey(this.slug()).subscribe({
      next: (survey) => {
        this.survey.set(survey);
        this.loading.set(false);
        this.restoreSession();
      },
      error: (error) => {
        this.loading.set(false);
        this.loadError.set(apiErrorMessage(error, 'Questionnaire introuvable'));
      },
    });
  }

  // ── Step 1: order ──
  lookupOrder(): void {
    const orderId = Number(this.orderId.replace(/\s+/g, ''));
    if (!orderId) {
      this.error('Numéro de commande invalide');
      return;
    }
    this.loading.set(true);
    this.client
      .lookup_survey_order(this.slug(), new OrderLookupRequest({ order_id: orderId }))
      .subscribe({
        next: (response) => {
          this.loading.set(false);
          this.attendees.set(response.attendees);
          this.attendeeId =
            response.attendees.length === 1 ? response.attendees[0].attendee_id : null;
          this.step.set('attendee');
          this.persistSession();
        },
        error: (error) => {
          this.loading.set(false);
          this.error(apiErrorMessage(error, 'Commande introuvable'));
        },
      });
  }

  backToOrder(): void {
    this.step.set('order');
    this.persistSession();
  }

  // ── Step 2: attendee ──
  selectAttendee(): void {
    if (!this.attendeeId) return;
    this.loading.set(true);
    this.client
      .load_survey_answers(
        this.slug(),
        new AttendeeAnswersRequest({
          order_id: Number(this.orderId),
          attendee_id: this.attendeeId,
        }),
      )
      .subscribe({
        next: (response) => {
          this.loading.set(false);
          this.answers.set(this.withRankDefaults({ ...(response.answers ?? {}) }));
          this.previousAnswersLoaded.set(response.previous_answers_loaded);
          this.step.set('answers');
          this.clampPageIndex();
          this.persistSession();
        },
        error: (error) => {
          this.loading.set(false);
          this.error(apiErrorMessage(error));
        },
      });
  }

  // ── Step 3: answers ──
  isQuestionVisible(question: SurveyQuestion): boolean {
    return isConditionMet(this.survey()!.definition, question.visible_if, this.answers());
  }

  setAnswer(key: string, value: unknown): void {
    this.answers.update((answers) => ({ ...answers, [key]: value }));
  }

  previousPage(): void {
    if (this.isFirstPage()) {
      this.step.set('attendee');
    } else {
      this.pageIndex.update((index) => index - 1);
    }
    this.persistSession();
    window.scrollTo({ top: 0 });
  }

  nextPage(): void {
    if (!this.validatePage(this.currentPage())) return;
    const go = () => {
      this.pageIndex.update((index) => index + 1);
      this.clampPageIndex();
      this.persistSession();
      window.scrollTo({ top: 0 });
    };
    if (this.locked()) go();
    else this.save(go);
  }

  submit(): void {
    for (const page of this.visiblePages()) {
      if (!this.validatePage(page)) return;
    }
    this.save(() => {
      this.step.set('done');
      this.persistSession();
    });
  }

  editAgain(): void {
    this.pageIndex.set(0);
    this.step.set('answers');
    this.persistSession();
  }

  // ── Helpers ──
  private save(then: () => void): void {
    if (!this.attendeeId) return;
    this.saving.set(true);
    this.client
      .save_survey_answers(
        this.slug(),
        new SaveAnswersRequest({
          order_id: Number(this.orderId),
          attendee_id: this.attendeeId,
          answers: this.answers(),
        }),
      )
      .subscribe({
        next: (response) => {
          this.saving.set(false);
          this.answers.set(this.withRankDefaults({ ...(response.answers ?? {}) }));
          then();
        },
        error: (error) => {
          this.saving.set(false);
          this.error(apiErrorMessage(error, "Impossible d'enregistrer les réponses"));
        },
      });
  }

  private validatePage(page: SurveyPage | null): boolean {
    if (!page) return true;
    const missing = (page.questions ?? []).find(
      (question) =>
        question.required &&
        this.isQuestionVisible(question) &&
        !isAnswered(question, this.answers()[question.key]),
    );
    if (missing) {
      this.error(`Veuillez répondre : ${missing.label.split(/\r?\n/)[0]}`);
      return false;
    }
    return true;
  }

  /** Rank questions always hold every option (definition order until the respondent reorders). */
  private withRankDefaults(answers: Answers): Answers {
    for (const question of allQuestions(this.survey()!.definition)) {
      if (question.type !== SurveyQuestionType.Rank) continue;
      const values = (question.options ?? []).map((option) => option.value);
      const current = Array.isArray(answers[question.key])
        ? (answers[question.key] as string[])
        : [];
      const ranked = current.filter((value) => values.includes(value));
      answers[question.key] = [...ranked, ...values.filter((value) => !ranked.includes(value))];
    }
    return answers;
  }

  private clampPageIndex(): void {
    const last = Math.max(0, this.visiblePages().length - 1);
    if (this.pageIndex() > last) this.pageIndex.set(last);
  }

  private get sessionKey(): string {
    return `public-survey:${this.slug()}`;
  }

  private persistSession(): void {
    const state: SessionState = {
      step: this.step(),
      orderId: this.orderId,
      attendeeId: this.attendeeId,
      pageIndex: this.pageIndex(),
    };
    sessionStorage.setItem(this.sessionKey, JSON.stringify(state));
  }

  /** After a reload, go back to where the respondent was (answers are reloaded from the server). */
  private restoreSession(): void {
    try {
      const state = JSON.parse(
        sessionStorage.getItem(this.sessionKey) ?? 'null',
      ) as SessionState | null;
      if (!state?.orderId) return;
      this.orderId = state.orderId;
      if (state.step === 'order') return;
      const targetStep = state.step;
      const attendeeId = state.attendeeId;
      this.loading.set(true);
      this.client
        .lookup_survey_order(
          this.slug(),
          new OrderLookupRequest({ order_id: Number(state.orderId) }),
        )
        .subscribe({
          next: (response) => {
            this.loading.set(false);
            this.attendees.set(response.attendees);
            this.step.set('attendee');
            if (
              attendeeId &&
              targetStep !== 'attendee' &&
              response.attendees.some((item) => item.attendee_id === attendeeId)
            ) {
              this.attendeeId = attendeeId;
              this.pageIndex.set(state.pageIndex ?? 0);
              this.selectAttendee();
            }
          },
          error: () => {
            this.loading.set(false);
            sessionStorage.removeItem(this.sessionKey);
          },
        });
    } catch {
      sessionStorage.removeItem(this.sessionKey);
    }
  }

  private error(summary: string): void {
    this.messageService.add({ severity: 'error', summary, life: 5000 });
  }
}
