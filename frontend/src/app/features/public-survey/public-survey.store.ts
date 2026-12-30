import { computed, inject, Injectable, signal } from '@angular/core';

import {
  AttendeeAnswersRequest,
  OrderLookupRequest,
  PublicSurveyResponse,
  PublicSurveysClient,
  SaveAnswersRequest,
  SurveyAttendeeChoice,
  SurveyPage,
} from '../../core/api/api-client';
import { BrandingService } from '../../core/organization/branding.service';
import { Messages } from '../../core/messages.service';
import { LoadState } from '../../core/utils/load-state';
import { SurveySession, SurveyStep } from './survey-session';
import { Answers, isConditionMet, withRankDefaults } from './survey-visibility';

/** State of one respondent's visit, shared by the steps: order → attendee → answers. */
@Injectable()
export class PublicSurveyStore {
  private readonly client = inject(PublicSurveysClient);
  private readonly messages = inject(Messages);
  private readonly branding = inject(BrandingService);
  private slug = '';
  private session = new SurveySession('');

  readonly survey = signal<PublicSurveyResponse | null>(null);
  readonly state = new LoadState();
  /** After a reload, until the respondent is back where they were. */
  readonly resuming = signal(false);
  /** A step's « Continuer » is waiting for the server. */
  readonly busy = signal(false);
  readonly step = signal<SurveyStep>('order');
  readonly attendees = signal<SurveyAttendeeChoice[]>([]);
  readonly answers = signal<Answers>({});
  readonly pageIndex = signal(0);
  readonly saving = signal(false);
  readonly previousAnswersLoaded = signal(false);
  readonly orderId = signal('');
  readonly attendeeId = signal<string | null>(null);

  readonly locked = computed(() => this.survey()?.answers_locked ?? false);
  readonly visiblePages = computed<SurveyPage[]>(() => {
    const survey = this.survey();
    if (!survey) return [];
    return survey.definition.pages.filter((page) =>
      isConditionMet(survey.definition, page.visible_if, this.answers()),
    );
  });

  open(slug: string): void {
    this.slug = slug;
    this.session = new SurveySession(slug);
    this.load();
  }

  load(): void {
    this.state.run(
      this.client.get_public_survey(this.slug),
      (survey) => {
        this.branding.apply(survey.organization);
        this.survey.set(survey);
        this.restore();
      },
      { fallback: 'Questionnaire introuvable' },
    );
  }

  lookupOrder(): void {
    if (this.busy()) return;
    const orderId = Number(this.orderId().replace(/\s+/g, ''));
    if (!orderId) {
      this.messages.warn('Numéro de commande invalide');
      return;
    }
    this.messages.clear();
    this.busy.set(true);
    this.client
      .lookup_survey_order(this.slug, new OrderLookupRequest({ order_id: orderId }))
      .subscribe({
        next: (response) => {
          this.busy.set(false);
          this.attendees.set(response.attendees);
          this.attendeeId.set(
            response.attendees.length === 1 ? response.attendees[0].attendee_id : null,
          );
          this.step.set('attendee');
          this.persist();
        },
        error: (error) => {
          this.busy.set(false);
          this.messages.error(error, { fallback: 'Commande introuvable' });
        },
      });
  }

  /** Loads the chosen attendee's answers. */
  selectAttendee(): void {
    if (!this.attendeeId() || this.busy()) return;
    this.messages.clear();
    this.busy.set(true);
    this.client
      .load_survey_answers(
        this.slug,
        new AttendeeAnswersRequest({
          order_id: Number(this.orderId()),
          attendee_id: this.attendeeId()!,
        }),
      )
      .subscribe({
        next: (response) => {
          this.busy.set(false);
          this.resuming.set(false);
          this.answers.set(
            withRankDefaults(this.survey()!.definition, { ...(response.answers ?? {}) }),
          );
          this.previousAnswersLoaded.set(response.previous_answers_loaded);
          this.step.set('answers');
          this.clampPageIndex();
          this.persist();
        },
        error: (error) => {
          this.busy.set(false);
          this.resuming.set(false);
          this.messages.error(error);
        },
      });
  }

  save(then: () => void): void {
    if (!this.attendeeId()) return;
    this.messages.clear();
    this.saving.set(true);
    this.client
      .save_survey_answers(
        this.slug,
        new SaveAnswersRequest({
          order_id: Number(this.orderId()),
          attendee_id: this.attendeeId()!,
          answers: this.answers(),
        }),
      )
      .subscribe({
        next: (response) => {
          this.saving.set(false);
          this.answers.set(
            withRankDefaults(this.survey()!.definition, { ...(response.answers ?? {}) }),
          );
          then();
        },
        error: (error) => {
          this.saving.set(false);
          this.messages.error(error, { fallback: "Impossible d'enregistrer les réponses" });
        },
      });
  }

  setAnswer(key: string, value: unknown): void {
    this.answers.update((answers) => ({ ...answers, [key]: value }));
  }

  goTo(step: SurveyStep): void {
    this.step.set(step);
    this.persist();
  }

  goToPage(index: number): void {
    this.pageIndex.set(index);
    this.clampPageIndex();
    this.persist();
  }

  private clampPageIndex(): void {
    const last = Math.max(0, this.visiblePages().length - 1);
    if (this.pageIndex() > last) this.pageIndex.set(last);
  }

  private persist(): void {
    this.session.write({
      step: this.step(),
      orderId: this.orderId(),
      attendeeId: this.attendeeId(),
      pageIndex: this.pageIndex(),
    });
  }

  /** After a reload, go back to where the respondent was (answers are reloaded from the server). */
  private restore(): void {
    const state = this.session.read();
    if (!state?.orderId) return;
    this.orderId.set(state.orderId);
    if (state.step === 'order') return;
    const targetStep = state.step;
    const attendeeId = state.attendeeId;
    this.resuming.set(true);
    this.client
      .lookup_survey_order(this.slug, new OrderLookupRequest({ order_id: Number(state.orderId) }))
      .subscribe({
        next: (response) => {
          this.attendees.set(response.attendees);
          this.step.set('attendee');
          if (
            attendeeId &&
            targetStep !== 'attendee' &&
            response.attendees.some((item) => item.attendee_id === attendeeId)
          ) {
            this.attendeeId.set(attendeeId);
            this.pageIndex.set(state.pageIndex ?? 0);
            this.selectAttendee();
          } else {
            this.resuming.set(false);
          }
        },
        error: () => {
          this.resuming.set(false);
          this.session.clear();
        },
      });
  }
}
