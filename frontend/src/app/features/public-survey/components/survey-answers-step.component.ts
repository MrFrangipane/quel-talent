import { Component, computed, inject, signal } from '@angular/core';
import { ButtonModule } from 'primeng/button';
import { DialogModule } from 'primeng/dialog';
import { DividerModule } from 'primeng/divider';
import { MessageModule } from 'primeng/message';

import { SurveyPage, SurveyQuestion } from '../../../core/api/api-client';
import { Messages } from '../../../core/messages.service';
import { PublicSurveyStore } from '../public-survey.store';
import { isAnswered, isConditionMet } from '../survey-visibility';
import { SurveyQuestionComponent } from './survey-question/survey-question.component';
import { DialogDirective } from '../../../shared/directives/dialog.directive';

/** Step 3: the questions, page by page; each page is saved before the next one. */
@Component({
  selector: 'app-survey-answers-step',
  imports: [
    DialogDirective,
    ButtonModule,
    DialogModule,
    DividerModule,
    MessageModule,
    SurveyQuestionComponent,
  ],
  host: { class: 'flex flex-column gap-4' },
  templateUrl: './survey-answers-step.component.html',
})
export class SurveyAnswersStepComponent {
  readonly store = inject(PublicSurveyStore);
  private readonly messages = inject(Messages);

  readonly tooltipText = signal<string | null>(null);
  readonly currentPage = computed(() => this.store.visiblePages()[this.store.pageIndex()] ?? null);
  readonly isFirstPage = computed(() => this.store.pageIndex() === 0);
  readonly isLastPage = computed(
    () => this.store.pageIndex() >= this.store.visiblePages().length - 1,
  );
  readonly selectedAttendee = computed(() =>
    this.store.attendees().find((item) => item.attendee_id === this.store.attendeeId()),
  );

  isQuestionVisible(question: SurveyQuestion): boolean {
    const { survey, answers } = this.store;
    return isConditionMet(survey()!.definition, question.visible_if, answers());
  }

  previousPage(): void {
    if (this.isFirstPage()) this.store.goTo('attendee');
    else this.store.goToPage(this.store.pageIndex() - 1);
    window.scrollTo({ top: 0 });
  }

  nextPage(): void {
    if (!this.validatePage(this.currentPage())) return;
    const go = () => {
      this.store.goToPage(this.store.pageIndex() + 1);
      window.scrollTo({ top: 0 });
    };
    if (this.store.locked()) go();
    else this.store.save(go);
  }

  submit(): void {
    for (const page of this.store.visiblePages()) {
      if (!this.validatePage(page)) return;
    }
    this.store.save(() => this.store.goTo('done'));
  }

  private validatePage(page: SurveyPage | null): boolean {
    if (!page) return true;
    const missing = (page.questions ?? []).find(
      (question) =>
        question.required &&
        this.isQuestionVisible(question) &&
        !isAnswered(question, this.store.answers()[question.key]),
    );
    if (missing) {
      this.messages.warn(`Veuillez répondre : ${missing.label.split(/\r?\n/)[0]}`);
      return false;
    }
    return true;
  }
}
